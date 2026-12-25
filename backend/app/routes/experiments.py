import logging
from datetime import UTC

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from ml_engine.estimators import ALGORITHMS, METRICS, candidates, catalog
from ml_engine.data import decode
from ml_engine.explain import explain_shap

from ..auth import DEMO_ID, rate_limit, workspace
from ..config import settings
from ..db import get_db
from ..models import Activity, DatasetVersion, Deployment, Experiment, Job, Model, Prediction, Workspace, utcnow
from ..schemas import TrainingConfig
from ..services import activity, enqueue, expire_interrupted_jobs, load_model, submission_lock
from .data import get_version, latest

router = APIRouter(tags=["Experiments"])
logger = logging.getLogger(__name__)


def get_experiment(db, exp_id, owner):
    exp = db.scalar(select(Experiment).where(Experiment.id == exp_id, Experiment.workspace_id.in_([owner, DEMO_ID])))
    if exp is None:
        raise HTTPException(404, "Experiment not found.")
    return exp


def pack_experiment(exp, job=None):
    return {"id": exp.id, "job_id": exp.job_id, "dataset_version_id": exp.dataset_version_id,
            "name": ALGORITHMS[exp.task].get(exp.algorithm, (exp.algorithm.replace('_', ' ').title(),))[0],
            "algorithm": exp.algorithm, "task": exp.task,
            "duration": exp.duration, "created_at": exp.created_at, "demo": exp.workspace_id == DEMO_ID,
            **exp.result, **({"config": job.config, "logs": job.log} if job else {})}


def get_job(db, job_id, owner):
    job = db.scalar(select(Job).where(Job.id == job_id, Job.workspace_id == owner))
    if job is None:
        raise HTTPException(404, "Training job not found.")
    return job


def pack_job(db, job):
    exp = db.scalar(select(Experiment.id).where(Experiment.job_id == job.id)) if job.status == "completed" else None
    def iso(value):
        return (value if value.tzinfo else value.replace(tzinfo=UTC)).isoformat() if value else None

    return {"id": job.id, "status": job.status, "progress": job.progress, "logs": job.log, "error": job.error,
            "config": job.config, "created_at": iso(job.created_at), "experiment_id": exp,
            "started_at": iso(job.started_at), "finished_at": iso(job.finished_at)}


@router.get("/algorithms")
def algorithms():
    return {"tasks": catalog(), "metrics": METRICS}


@router.get("/activity")
def audit_activity(limit: int = Query(50, ge=1, le=100), space: Workspace = Depends(workspace),
                   db: Session = Depends(get_db)):
    rows = db.scalars(select(Activity).where(Activity.workspace_id == space.id)
                      .order_by(Activity.created_at.desc(), Activity.id.desc()).limit(limit))
    return [{"id": row.id, "action": row.action, "subject": row.subject, "time": row.created_at} for row in rows]


def submit(db, space, config):
    rate_limit(("training", space.id), 10)
    version, dataset = get_version(db, config.dataset_version_id, space.id)
    names = {column["name"] for column in version.profile["columns"]}
    if config.target is None and dataset.target in names and config.task in {"classification", "regression"}:
        config = config.model_copy(update={"target": dataset.target})
    if config.task in {"classification", "regression"} and config.target not in names:
        raise HTTPException(422, "Select a target column for supervised training.")
    environment = settings()
    if environment.profile == "demo" or space.user_id is None:
        if config.mode in {"balanced", "advanced"} or config.search != "none":
            if space.user_id is None:
                raise HTTPException(403, "Sign in to run balanced, advanced or tuned training.")
        row_limit = min(environment.max_rows, 3000 if space.user_id is None else 10000)
        if version.profile["rows"] > row_limit:
            raise HTTPException(422, f"This profile allows training on up to {row_limit:,} rows.")
    if config.task not in {"classification", "regression"} and config.search != "none":
        raise HTTPException(422, "Tuning is available for supervised estimators.")
    try:
        candidates(config)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    with submission_lock:
        expire_interrupted_jobs(db)
        if db.bind.dialect.name == "postgresql":
            # Serialize admission across API processes until this transaction commits.
            db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": 7730161})
        active = select(Job).where(Job.status.in_(["queued", "running"]))
        if db.scalar(select(func.count()).select_from(active.subquery())) >= environment.max_jobs:
            raise HTTPException(429, "The training queue is full.")
        if db.scalar(active.where(Job.workspace_id == space.id).limit(1)):
            raise HTTPException(409, "A training job is already active in this workspace.")
        if space.user_id is None and db.scalar(select(func.count()).select_from(Job).where(
            Job.workspace_id == space.id
        )) >= 8:
            raise HTTPException(403, "This guest workspace has used its eight training jobs.")
        job = Job(workspace_id=space.id, dataset_version_id=version.id, config=config.model_dump())
        db.add(job)
        activity(db, space.id, "training.queued", dataset.name)
        db.commit()
        result = pack_job(db, job)
        try:
            enqueue(job.id)
        except Exception:
            logger.exception("Could not dispatch job %s", job.id)
            job.status = "failed"
            job.error = "The training worker could not accept the job. Retry when the service is available."
            job.finished_at = utcnow()
            db.commit()
            result = pack_job(db, job)
        return result


@router.post("/jobs", status_code=202)
def start(body: TrainingConfig, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    return submit(db, space, body)


@router.get("/jobs")
def jobs(space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    expire_interrupted_jobs(db)
    return [pack_job(db, job) for job in db.scalars(select(Job).where(Job.workspace_id == space.id)
                                                   .order_by(Job.created_at.desc()).limit(25))]


@router.get("/jobs/{job_id}")
def job_detail(job_id: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    expire_interrupted_jobs(db)
    return pack_job(db, get_job(db, job_id, space.id))


@router.post("/jobs/{job_id}/cancel")
def cancel(job_id: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    job = get_job(db, job_id, space.id)
    result = db.execute(update(Job).where(Job.id == job.id, Job.status.in_(["queued", "running"]))
                        .values(cancel_requested=True))
    if not result.rowcount:
        raise HTTPException(409, "This job has already finished.")
    db.commit()
    return {"cancel_requested": True}


@router.post("/jobs/{job_id}/retry", status_code=202)
def retry(job_id: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    job = get_job(db, job_id, space.id)
    if job.status not in {"failed", "cancelled"}:
        raise HTTPException(409, "Retry is available for failed or cancelled jobs.")
    return submit(db, space, TrainingConfig.model_validate(job.config))


@router.get("/experiments")
def experiments(space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    return [pack_experiment(exp) for exp in db.scalars(select(Experiment).where(
        Experiment.workspace_id.in_([space.id, DEMO_ID])).order_by(Experiment.created_at.desc()).limit(100))]


@router.get("/experiments/{exp_id}")
def experiment(exp_id: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    exp = get_experiment(db, exp_id, space.id)
    return pack_experiment(exp, db.get(Job, exp.job_id))


@router.get("/explain/capabilities")
def explain_capabilities():
    from importlib.util import find_spec

    return {"shap": settings().profile == "full" and find_spec("shap") is not None}


@router.get("/experiments/{exp_id}/shap")
def explain(exp_id: str, feature: str, label: str | None = None,
            space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    if not explain_capabilities()["shap"] or space.user_id is None:
        raise HTTPException(403, "Sign in to a Full MLOps workspace to compute SHAP explanations.")
    rate_limit(("shap", space.id), 4, 60)
    exp = get_experiment(db, exp_id, space.id)
    try:
        reference = decode(db.get(DatasetVersion, exp.dataset_version_id).data)
        return explain_shap(load_model(exp), exp.result, exp.task, reference, feature, label)
    except ValueError as exc:
        raise HTTPException(422, str(exc)[:300]) from exc


@router.post("/experiments/{exp_id}/reproduce", status_code=202)
def reproduce(exp_id: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    exp = get_experiment(db, exp_id, space.id)
    return submit(db, space, TrainingConfig.model_validate(db.get(Job, exp.job_id).config))


@router.get("/overview")
def overview(space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    owners = [space.id, DEMO_ID]

    def count(model, *where):
        return db.scalar(select(func.count()).select_from(model).where(*where))

    newest = list(db.scalars(select(Experiment).where(Experiment.workspace_id.in_(owners))
                             .order_by(Experiment.created_at.desc()).limit(30)))
    counts = {
        "datasets": sum(1 for _ in latest(db, space.id)),
        "experiments": count(Experiment, Experiment.workspace_id.in_(owners)),
        "models": count(Model, Model.workspace_id.in_(owners), Model.deleted.is_(False)),
        "predictions": count(Prediction, Prediction.workspace_id == space.id, Prediction.status == "success"),
        "jobs": count(Job, Job.workspace_id == space.id),
        "deployed": count(Deployment, Deployment.workspace_id == space.id, Deployment.active.is_(True)),
    }
    events = db.scalars(select(Activity).where(Activity.workspace_id.in_(owners))
                        .order_by(Activity.created_at.desc()).limit(8))
    history = [{"id": exp.id, "name": ALGORITHMS[exp.task].get(
                    exp.algorithm, (exp.algorithm.replace("_", " ").title(),))[0], "task": exp.task,
                "metrics": exp.result["metrics"], "created_at": exp.created_at, "demo": exp.workspace_id == DEMO_ID}
               for exp in reversed(newest)]
    return {"counts": counts, "history": history, "duration": db.scalar(select(func.sum(Experiment.duration)).where(
        Experiment.workspace_id.in_(owners))) or 0,
        "activity": [{"id": item.id, "action": item.action, "subject": item.subject, "time": item.created_at,
                      "demo": item.workspace_id == DEMO_ID} for item in events]}
