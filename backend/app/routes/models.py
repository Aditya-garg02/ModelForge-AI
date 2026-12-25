import csv
from collections import Counter
from datetime import UTC, timedelta

import pandas as pd
from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile
from fastapi.responses import Response
from scipy.stats import ks_2samp
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ml_engine.data import clean, decode, load_frame

from ..auth import DEMO_ID, digest, rate_limit, session_token, workspace
from ..db import get_db
from ..inference import predict
from ..config import settings
from ..models import (
    ApiKey, Dataset, DatasetVersion, Deployment, Experiment, Job, Model, ModelVersion, MonitoringEvent, Prediction,
    PromotionReview, SessionToken, Workspace, utcnow,
)
from ..schemas import AliasUpdate, ApiKeyInput, BatchFeatures, DeploymentOptions, Features, LabelInput, RegisterModel
from ..services import activity
from .experiments import get_experiment

router = APIRouter(tags=["Registry and inference"])


def registry_item(db, model):
    versions = db.execute(select(ModelVersion, Experiment, DatasetVersion, Dataset)
                          .select_from(ModelVersion)
                          .join(Experiment, ModelVersion.experiment_id == Experiment.id)
                          .join(DatasetVersion, Experiment.dataset_version_id == DatasetVersion.id)
                          .join(Dataset, DatasetVersion.dataset_id == Dataset.id)
                          .where(ModelVersion.model_id == model.id).order_by(ModelVersion.version.desc()))
    return {"id": model.id, "name": model.name, "intended_use": model.intended_use, "demo": model.workspace_id == DEMO_ID,
            "versions": [{"id": version.id, "version": version.version, "experiment_id": exp.id, "alias": version.alias,
                          "metrics": exp.result["metrics"], "schema": exp.result["schema"], "task": exp.task,
                          "dataset": dataset.name, "dataset_version": ds_version.version, "created_at": version.created_at,
                          "deployable": exp.result["supports_prediction"] and exp.algorithm != "lightgbm",
                          "limitation": "Check predictions on data representative of your intended use."}
                         for version, exp, ds_version, dataset in versions]}


@router.get("/models")
def models(space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    return [registry_item(db, model) for model in db.scalars(select(Model).where(
        Model.workspace_id.in_([space.id, DEMO_ID]), Model.deleted.is_(False)).order_by(Model.created_at.desc()))]


@router.get("/models/{identifier}/card")
def model_card(identifier: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    import json
    import platform
    from importlib.metadata import version as package_version

    model = db.scalar(select(Model).where(Model.id == identifier, Model.workspace_id.in_([space.id, DEMO_ID]),
                                          Model.deleted.is_(False)))
    if model is None:
        raise HTTPException(404, "Model not found.")
    rows = db.execute(select(ModelVersion, Experiment, Job).join(Experiment, ModelVersion.experiment_id == Experiment.id)
                      .join(Job, Experiment.job_id == Job.id).where(ModelVersion.model_id == model.id)
                      .order_by(ModelVersion.version.desc()).limit(25)).all()
    body = {"name": model.name, "intended_use": model.intended_use, "python": platform.python_version(),
            "dependencies": {name: package_version(name) for name in ("scikit-learn", "numpy", "pandas", "joblib")},
            "versions": [{"version": row.version, "experiment_id": exp.id, "configuration": job.config,
                          "selected_parameters": exp.result.get("parameters"), "metrics": exp.result["metrics"],
                          "evaluation_basis": exp.result.get("basis"), "schema": exp.result.get("schema"),
                          "calibration": exp.result.get("calibration", "none"), "alias": row.alias,
                          "confidence_interval": exp.result.get("detail", {}).get("confidence_interval")}
                         for row, exp, job in rows],
            "limitations": "Validate on representative data. Bootstrap intervals describe the observed split only. "
                           "Threshold approval does not establish probability calibration or suitability for high-impact use."}
    return Response(json.dumps(body, indent=2), media_type="application/json",
                    headers={"Content-Disposition": "attachment; filename=model-card.json"})


def get_model(db, identifier, owner):
    model = db.scalar(select(Model).where(Model.id == identifier, Model.workspace_id == owner, Model.deleted.is_(False)))
    if model is None:
        raise HTTPException(404, "Model not found.")
    return model


@router.post("/models", status_code=201)
def register(body: RegisterModel, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    exp = get_experiment(db, body.experiment_id, space.id)
    model = get_model(db, body.model_id, space.id) if body.model_id else Model(
        workspace_id=space.id, name=body.name.strip(), intended_use=body.intended_use)
    if not model.name:
        raise HTTPException(422, "Enter a model name.")
    if body.model_id and model_version_task(db, model.id) not in {None, exp.task}:
        raise HTTPException(422, "A model version must use the same task as the registered model.")
    db.add(model)
    db.flush()
    number = db.scalar(select(func.max(ModelVersion.version)).where(ModelVersion.model_id == model.id)) or 0
    db.add(ModelVersion(model_id=model.id, experiment_id=exp.id, version=number + 1))
    activity(db, space.id, "model.registered", model.name)
    try:
        db.commit()
    except IntegrityError as exc:
        raise HTTPException(409, "Another model version was saved. Retry this operation.") from exc
    return registry_item(db, model)


def model_version_task(db, model_id):
    return db.scalar(select(Experiment.task).join(ModelVersion, ModelVersion.experiment_id == Experiment.id)
                     .where(ModelVersion.model_id == model_id).limit(1))


def get_model_version(db, version_id, owner):
    result = db.execute(select(ModelVersion, Model).join(Model).where(ModelVersion.id == version_id,
                        Model.workspace_id == owner, Model.deleted.is_(False))).first()
    if result is None:
        raise HTTPException(404, "Model version not found.")
    return result


@router.patch("/models/versions/{version_id}")
def set_alias(version_id: str, body: AliasUpdate, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    version, model = get_model_version(db, version_id, space.id)
    if body.alias == "champion":
        approved_promotion(db, space, version.id)
    if body.alias:
        db.execute(update(ModelVersion).where(ModelVersion.model_id == model.id, ModelVersion.alias == body.alias)
                   .values(alias=None))
    version.alias = body.alias
    activity(db, space.id, "model.alias_changed", model.name + " · " + (body.alias or "unassigned"))
    db.commit()
    return registry_item(db, model)


@router.delete("/models/{model_id}", status_code=204)
def delete_model(model_id: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    model = get_model(db, model_id, space.id)
    db.execute(update(Deployment).where(Deployment.model_version_id.in_(
        select(ModelVersion.id).where(ModelVersion.model_id == model.id))).values(active=False))
    model.deleted = True
    activity(db, space.id, "model.retired", model.name)
    db.commit()


@router.get("/experiments/{exp_id}/artifact")
def artifact(exp_id: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    exp = get_experiment(db, exp_id, space.id)
    return Response(exp.artifact, media_type="application/octet-stream",
                    headers={"Content-Disposition": f"attachment; filename=modelforge-{exp.id}.joblib"})


def infer(db, space_id, exp, rows, explain=False, deployment=None, threshold=None):
    rate_limit(("prediction", space_id), 90)
    rate_limit(("service-prediction-rows",), 10000, weight=len(rows))
    rate_limit(("prediction-rows", space_id), settings().max_prediction_rows_per_minute, weight=len(rows))
    try:
        result = predict(db, space_id, exp, rows, explain, deployment, threshold)
    except (ValueError, OverflowError) as exc:
        db.add(Prediction(workspace_id=space_id, experiment_id=exp.id, deployment_id=deployment,
                          latency_ms=0, status="error"))
        db.commit()
        raise HTTPException(422, str(exc)[:350]) from exc
    db.commit()
    stale = select(Prediction.id).where(Prediction.workspace_id == space_id).order_by(
        Prediction.created_at.desc(), Prediction.id.desc()).offset(2000)
    db.execute(delete(Prediction).where(Prediction.id.in_(stale)).execution_options(synchronize_session=False))
    db.commit()
    return result


@router.post("/experiments/{exp_id}/predict")
def single(exp_id: str, body: Features, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    return infer(db, space.id, get_experiment(db, exp_id, space.id), [body.features], body.explain)


@router.post("/experiments/{exp_id}/batch")
def batch(exp_id: str, body: BatchFeatures, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    return infer(db, space.id, get_experiment(db, exp_id, space.id), body.rows)


@router.post("/experiments/{exp_id}/batch-csv")
def batch_csv(exp_id: str, file: UploadFile = File(...),
              space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    raw = file.file.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise HTTPException(413, "Batch CSVs must be at most 1 MiB.")
    exp = get_experiment(db, exp_id, space.id)
    try:
        frame = load_frame("batch.csv", raw, 1000, 300)
        for name, kind in exp.result["schema"].items():
            if name in frame and kind == "category":
                frame[name] = frame[name].map(lambda value: str(value) if pd.notna(value) else None)
        rows = clean(frame.to_dict("records"))
    except (ValueError, UnicodeError, pd.errors.ParserError, csv.Error) as exc:
        raise HTTPException(422, str(exc)[:300]) from exc
    return infer(db, space.id, exp, rows)


@router.get("/deployments")
def deployments(space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    result = db.execute(select(Deployment, Model, ModelVersion).select_from(Deployment)
                        .join(ModelVersion, Deployment.model_version_id == ModelVersion.id)
                        .join(Model, ModelVersion.model_id == Model.id)
                        .where(Deployment.workspace_id == space.id, Model.deleted.is_(False))
                        .order_by(Deployment.created_at.desc()))
    return [{"id": row.id, "name": model.name, "version": version.version, "active": row.active, "threshold": row.threshold,
             "experiment_id": version.experiment_id} for row, model, version in result]


def validate_threshold(db, version, threshold):
    exp = db.get(Experiment, version.experiment_id)
    if exp.algorithm == "lightgbm":
        raise HTTPException(422, "LightGBM serving is disabled. Retrain with a supported estimator.")
    if threshold is not None and (exp.task != "classification" or len(exp.result.get("classes", [])) != 2):
        raise HTTPException(422, "A serving threshold requires a binary probability classifier.")


def approved_promotion(db, space, version_id, threshold=None):
    if not space.require_approval:
        return
    row = db.scalar(select(PromotionReview).where(
        PromotionReview.workspace_id == space.id, PromotionReview.version_id == version_id,
        PromotionReview.decision.in_(["approved", "deployed"]),
        PromotionReview.threshold.is_(None) if threshold is None else PromotionReview.threshold == threshold,
    ).order_by(PromotionReview.created_at.desc()).with_for_update())
    if row is None:
        raise HTTPException(409, "Request independent approval for this model version and serving threshold first.")
    row.decision = "deployed"


@router.put("/deployments/{version_id}")
def activate(version_id: str, body: DeploymentOptions | None = None,
             space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    version, model = get_model_version(db, version_id, space.id)
    threshold = body.threshold if body else None
    validate_threshold(db, version, threshold)
    approved_promotion(db, space, version.id, threshold)
    if not db.get(Experiment, version.experiment_id).result["supports_prediction"]:
        raise HTTPException(422, "This estimator does not support inference.")
    record = db.scalar(select(Deployment).where(Deployment.model_version_id == version.id))
    if record is None:
        record = Deployment(workspace_id=space.id, model_version_id=version.id)
        db.add(record)
    record.active = True
    record.threshold = threshold
    activity(db, space.id, "deployment.activated", model.name)
    db.commit()
    return {"id": record.id, "active": True}


@router.delete("/deployments/{identifier}", status_code=204)
def deactivate(identifier: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    record = db.scalar(select(Deployment).where(Deployment.id == identifier, Deployment.workspace_id == space.id))
    if record is None:
        raise HTTPException(404, "Deployment not found.")
    record.active = False
    activity(db, space.id, "deployment.deactivated", record.id)
    db.commit()


@router.get("/keys")
def keys(space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    return [{"id": key.id, "name": key.name, "created_at": key.created_at, "expires_at": key.expires_at}
            for key in db.scalars(select(ApiKey).where(ApiKey.workspace_id == space.id))]


@router.post("/keys", status_code=201)
def create_key(body: ApiKeyInput, space: Workspace = Depends(workspace),
               token: SessionToken = Depends(session_token), db: Session = Depends(get_db)):
    from secrets import token_urlsafe

    rate_limit(("api-keys", space.id), 10)
    if db.scalar(select(func.count()).select_from(ApiKey).where(ApiKey.workspace_id == space.id)) >= 10:
        raise HTTPException(409, "Revoke an existing key before creating another.")
    secret = f"mf_{token_urlsafe(32)}"
    key = ApiKey(workspace_id=space.id, actor_id=token.actor_id, name=body.name, digest=digest(secret),
                 expires_at=utcnow() + timedelta(days=body.expires_days))
    db.add(key)
    activity(db, space.id, "key.created", body.name)
    db.commit()
    return {"id": key.id, "key": secret, "expires_at": key.expires_at}


@router.delete("/keys/{key_id}", status_code=204)
def delete_key(key_id: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    key = db.scalar(select(ApiKey).where(ApiKey.id == key_id, ApiKey.workspace_id == space.id))
    if key is None:
        raise HTTPException(404, "API key not found.")
    db.delete(key)
    activity(db, space.id, "key.revoked", key.name)
    db.commit()


def deployed(identifier, key, db):
    api_key = db.scalar(select(ApiKey).where(ApiKey.digest == digest(key))) if key and len(key) <= 128 else None
    if api_key is None or api_key.expires_at is not None and (
        api_key.expires_at.replace(tzinfo=UTC) if api_key.expires_at.tzinfo is None else api_key.expires_at
    ) <= utcnow():
        raise HTTPException(401, "A valid X-API-Key is required.")
    owner = db.get(Workspace, api_key.workspace_id)
    if owner.user_id is None and not db.scalar(select(SessionToken.id).where(
        SessionToken.workspace_id == owner.id, SessionToken.expires_at > utcnow()
    ).limit(1)):
        raise HTTPException(401, "The guest workspace session has expired.")
    rate_limit(("deployment", api_key.id), 60)
    record = db.scalar(select(Deployment).where(Deployment.id == identifier,
                       Deployment.workspace_id == api_key.workspace_id, Deployment.active.is_(True)))
    if record is None:
        raise HTTPException(404, "Active deployment not found.")
    version = db.get(ModelVersion, record.model_version_id)
    return record, version, db.get(Experiment, version.experiment_id)


@router.get("/inference/{identifier}/{view}")
def describe(identifier: str, view: str, x_api_key: str | None = Header(None), db: Session = Depends(get_db)):
    record, version, exp = deployed(identifier, x_api_key, db)
    if view == "schema":
        return exp.result["schema"]
    if view == "health":
        return {"status": "active", "artifact_available": bool(exp.artifact)}
    if view == "info":
        return {"id": record.id, "name": db.get(Model, version.model_id).name, "version": version.version,
                "task": exp.task, "algorithm": exp.algorithm, "threshold": record.threshold}
    raise HTTPException(404, "Unknown endpoint.")


@router.post("/inference/{identifier}/predict")
def deployed_single(identifier: str, body: Features, x_api_key: str | None = Header(None), db: Session = Depends(get_db)):
    record, _, exp = deployed(identifier, x_api_key, db)
    return infer(db, record.workspace_id, exp, [body.features], body.explain, record.id, record.threshold)


@router.post("/inference/{identifier}/batch")
def deployed_batch(identifier: str, body: BatchFeatures,
                   x_api_key: str | None = Header(None), db: Session = Depends(get_db)):
    record, _, exp = deployed(identifier, x_api_key, db)
    return infer(db, record.workspace_id, exp, body.rows, deployment=record.id, threshold=record.threshold)


@router.put("/monitoring/predictions/{prediction_id}/label")
def label(prediction_id: str, body: LabelInput, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    row = db.scalar(select(Prediction).where(Prediction.id == prediction_id, Prediction.workspace_id == space.id,
                                            Prediction.status == "success"))
    if row is None:
        raise HTTPException(404, "Prediction not found.")
    exp = db.get(Experiment, row.experiment_id)
    if exp.task not in {"classification", "regression"}:
        raise HTTPException(422, "Ground truth is supported for classification and regression.")
    if exp.task == "classification" and str(body.label) not in exp.result["classes"]:
        raise HTTPException(422, "The label is outside the model's class set.")
    if exp.task == "regression" and not isinstance(body.label, (int, float)):
        raise HTTPException(422, "The label must be numeric for regression.")
    row.ground_truth = str(body.label)
    db.commit()
    return {"id": row.id, "label": row.ground_truth}


@router.get("/monitoring/{exp_id}")
def monitor(exp_id: str, threshold: float = 0.2, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    import numpy as np

    if not 0 < threshold <= 1:
        raise HTTPException(422, "Choose a drift threshold between 0 and 1.")
    exp = get_experiment(db, exp_id, space.id)
    filters = (Prediction.workspace_id == space.id, Prediction.experiment_id == exp.id)
    total = db.scalar(select(func.count()).select_from(Prediction).where(*filters))
    errors = db.scalar(select(func.count()).select_from(Prediction).where(*filters, Prediction.status == "error"))
    events = list(db.scalars(select(Prediction).where(*filters, Prediction.status == "success")
                             .order_by(Prediction.created_at.desc()).limit(500)))
    drift = []
    if len(events) >= 10:
        reference = decode(db.get(DatasetVersion, exp.dataset_version_id).data)
        for name, kind in exp.result["schema"].items():
            live = [item.features.get(name) for item in events if item.features.get(name) is not None]
            train = reference[name].dropna()
            item = {"feature": name, "missing_rate": 1 - len(live) / len(events)}
            if len(live) >= 10 and kind == "number" and train.nunique() > 1:
                cuts = np.unique(np.quantile(train, np.linspace(0, 1, 11)))[1:-1]
                bins = np.r_[-np.inf, cuts, np.inf]
                before = np.histogram(train, bins)[0] / len(train)
                after = np.histogram(live, bins)[0] / len(live)
                before, after = np.maximum(before, 1e-4), np.maximum(after, 1e-4)
                value = float(np.sum((after - before) * np.log(after / before)))
                item.update(method="PSI", score=value, ks_pvalue=float(ks_2samp(train, live).pvalue), alert=value >= threshold)
            elif len(live) >= 10 and kind == "category" and len(train):
                left, right = Counter(train.astype(str)), Counter(map(str, live))
                value = 0.5 * sum(abs(left[key] / len(train) - right[key] / len(live)) for key in left.keys() | right.keys())
                item.update(method="Total variation", score=value, alert=value >= threshold)
            drift.append(item)
    labelled = [row for row in events if row.ground_truth is not None]
    score = None
    if labelled and exp.task == "classification":
        score = {"accuracy": sum(str(row.result["prediction"]) == row.ground_truth for row in labelled) / len(labelled)}
    elif labelled and exp.task == "regression":
        score = {"mae": sum(abs(row.result["prediction"] - float(row.ground_truth)) for row in labelled) / len(labelled)}
    return {"requests": total, "predictions": total - errors, "error_rate": errors / total if total else 0,
            "latency_ms": sum(row.latency_ms for row in events) / len(events) if events else 0, "sample": len(events),
            "labelled": len(labelled), "performance": score, "drift": drift,
            "distribution": dict(Counter(str(row.result["prediction"]) for row in events).most_common(20)),
            "recent": [{"id": row.id, **row.result, "label": row.ground_truth} for row in events[:20]]}


@router.get("/monitoring/{exp_id}/export")
def monitoring_report(exp_id: str, threshold: float = 0.2, space: Workspace = Depends(workspace),
                      db: Session = Depends(get_db)):
    import json

    return Response(json.dumps(monitor(exp_id, threshold, space, db), indent=2), media_type="application/json",
                    headers={"Content-Disposition": "attachment; filename=monitoring.json"})


@router.get("/monitoring/{exp_id}/snapshots")
def monitoring_history(exp_id: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    exp = get_experiment(db, exp_id, space.id)
    rows = db.scalars(select(MonitoringEvent).where(MonitoringEvent.workspace_id == space.id,
                      MonitoringEvent.experiment_id == exp.id).order_by(MonitoringEvent.created_at.desc()).limit(12))
    return [{"id": row.id, "created_at": row.created_at, **row.details} for row in rows]


@router.post("/monitoring/{exp_id}/snapshots", status_code=201)
def record_monitoring(exp_id: str, threshold: float = 0.2, space: Workspace = Depends(workspace),
                      db: Session = Depends(get_db)):
    rate_limit(("monitoring-snapshot", space.id), 10)
    status = monitor(exp_id, threshold, space, db)
    details = {key: status[key] for key in ("predictions", "sample", "error_rate", "latency_ms", "labelled", "performance")}
    details["threshold"] = threshold
    details["alerts"] = [item["feature"] for item in status["drift"] if item.get("alert")]
    row = MonitoringEvent(workspace_id=space.id, experiment_id=exp_id, details=details)
    db.add(row)
    db.commit()
    return {"id": row.id, **details}


@router.get("/experiments/{exp_id}/report/{format}")
def report(exp_id: str, format: str, include_shap: bool = False,
           space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    from .reports import export_report

    rate_limit(("report-export", space.id), 15)
    return export_report(db, get_experiment(db, exp_id, space.id), format, include_shap=include_shap)
