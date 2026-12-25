import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from threading import Lock
from time import monotonic
import subprocess
import sys

import joblib
from sqlalchemy import func, select, text, update

from datasets.catalog import sample
from ml_engine.data import clean, decode, encode, load_frame, numeric_columns, profile
from ml_engine.estimators import ALGORITHMS
from ml_engine.training import Cancelled, TrainingBudgetExceeded, train

from .auth import DEMO_ID
from .config import settings
from .db import SessionLocal
from .models import (
    Activity, Dataset, DatasetVersion, Experiment, ExperimentMetric, Job, Model, ModelVersion, Workspace, utcnow,
)
from .schemas import TrainingConfig

log = logging.getLogger(__name__)
queue = ThreadPoolExecutor(max_workers=1, thread_name_prefix="training")
submission_lock = Lock()


def enqueue(job_id):
    if settings().broker_url:
        from mlops.worker import execute

        execute.apply_async(args=[job_id], retry=False)
    else:
        queue.submit(run_isolated if settings().isolate_training else run_job, job_id)


def run_isolated(job_id):
    with SessionLocal() as db:
        job = db.get(Job, job_id)
        if job is None or job.status != "queued":
            return
        budget = min(210, int(job.config.get("time_budget", 60)) + 30)
    try:
        child = subprocess.Popen([sys.executable, "-m", "backend.app.training_process", job_id],
                                 stdin=subprocess.DEVNULL,
                                 creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
    except OSError:
        with SessionLocal.begin() as db:
            job = db.get(Job, job_id)
            if job is not None and job.status == "queued":
                job.status, job.error, job.finished_at = "failed", "The isolated training process could not start.", utcnow()
        return
    deadline = monotonic() + budget
    message, status = "The training process exited before saving a result.", "failed"
    while child.poll() is None:
        if cancelled(job_id):
            status, message = "cancelled", "Training cancelled and its isolated process stopped."
            break
        if monotonic() >= deadline:
            message = "The isolated training process exceeded its hard wall-clock limit."
            break
        try:
            child.wait(timeout=1)
        except subprocess.TimeoutExpired:
            continue
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=5)
    with SessionLocal.begin() as db:
        job = db.get(Job, job_id)
        if job is not None and job.status in {"queued", "running"}:
            job.status, job.error, job.finished_at = status, message, utcnow()
            job.log = [*job.log, message]


def check_total_storage(db, added):
    data = db.scalar(select(func.coalesce(func.sum(func.length(DatasetVersion.data)), 0)))
    artifacts = db.scalar(select(func.coalesce(func.sum(func.length(Experiment.artifact)), 0)))
    if data + artifacts + added > settings().max_total_storage_mb * 1024 * 1024:
        raise ValueError("The service has reached its total storage budget. Retire unused data or contact the operator.")


def activity(db, workspace_id, action, subject):
    db.add(Activity(workspace_id=workspace_id, action=action, subject=subject[:160]))


def dataset_from_bytes(db, owner_id, filename, data, source=None, dataset=None):
    config = settings()
    if db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(7730161)"))
    frame = load_frame(filename, data, config.max_rows, config.max_columns)
    encoded = encode(frame)
    check_total_storage(db, len(encoded))
    if len(encoded) > config.max_upload_mb * 5 * 1024 * 1024:
        raise ValueError("The normalized dataset exceeds the storage budget.")
    stored_bytes = db.scalar(select(func.coalesce(func.sum(func.length(DatasetVersion.data)), 0))
                             .join(Dataset).where(Dataset.workspace_id == owner_id))
    if stored_bytes + len(encoded) > config.max_dataset_storage_mb * 1024 * 1024:
        raise ValueError("The workspace has reached its dataset storage budget.")
    if dataset is None:
        dataset = Dataset(workspace_id=owner_id, name=filename.rsplit(".", 1)[0][:160] or "Dataset",
                          target="target" if source else None, source=source)
        db.add(dataset)
        db.flush()
    last = db.scalar(select(DatasetVersion.version).where(DatasetVersion.dataset_id == dataset.id)
                     .order_by(DatasetVersion.version.desc()).limit(1)) or 0
    version = DatasetVersion(dataset_id=dataset.id, version=last + 1, data=encoded, profile=profile(frame))
    db.add(version)
    db.flush()
    activity(db, owner_id, "dataset.added", dataset.name)
    return dataset, version


def stage(job_id, percent, message):
    with SessionLocal.begin() as db:
        job = db.get(Job, job_id)
        job.progress, job.log = percent, [*job.log, message]


def cancelled(job_id):
    with SessionLocal() as db:
        return bool(db.scalar(select(Job.cancel_requested).where(Job.id == job_id)))


def expire_interrupted_jobs(db):
    if not settings().broker_url:
        return
    now = utcnow()
    updated = db.execute(update(Job).where(
        ((Job.status == "running") & (func.coalesce(Job.started_at, Job.created_at) < now - timedelta(minutes=5)))
        | ((Job.status == "queued") & (Job.created_at < now - timedelta(hours=1)))
    ).values(status="failed", finished_at=now, error="The worker stopped reporting. Retry the job to continue.")
        .execution_options(synchronize_session=False))
    if updated.rowcount:
        db.commit()


def run_job(job_id, mirror_tracking=True):
    started = monotonic()
    try:
        with SessionLocal.begin() as db:
            claimed = db.execute(update(Job).where(Job.id == job_id, Job.status == "queued")
                                 .values(status="running", started_at=utcnow()))
            if not claimed.rowcount:
                return
            job = db.get(Job, job_id)
            if job.cancel_requested:
                raise Cancelled()
            config = TrainingConfig.model_validate(job.config)
            version = db.get(DatasetVersion, job.dataset_version_id)
            frame = decode(version.data)
            owner = job.workspace_id
            del version
        fitted, result = train(frame, config, lambda p, m: stage(job_id, p, m), lambda: cancelled(job_id))
        result.setdefault("all_schema", {name: "number" if name in numeric_columns(frame) else "category"
                                         for name in frame if name != config.target})
        artifact = BytesIO()
        joblib.dump(fitted, artifact, compress=3)
        if artifact.tell() > 24 * 1024 * 1024:
            raise ValueError("The model exceeds the 24 MiB artifact budget.")
        with SessionLocal.begin() as db:
            if db.bind.dialect.name == "postgresql":
                db.execute(text("SELECT pg_advisory_xact_lock(7730161)"))
            stored = db.scalar(select(func.coalesce(func.sum(func.length(Experiment.artifact)), 0)).where(
                Experiment.workspace_id == owner))
            if stored + artifact.tell() > settings().max_artifact_storage_mb * 1024 * 1024:
                raise ValueError("The workspace has reached its model artifact storage budget.")
            check_total_storage(db, artifact.tell())
            completed = db.execute(update(Job).where(Job.id == job_id, Job.status == "running",
                                   Job.cancel_requested.is_(False)).values(status="completed", finished_at=utcnow()))
            if not completed.rowcount:
                raise Cancelled()
            job = db.get(Job, job_id)
            exp = Experiment(workspace_id=owner, job_id=job_id, dataset_version_id=job.dataset_version_id,
                             algorithm=result["algorithm"], task=config.task, duration=monotonic() - started,
                             result=clean(result), artifact=artifact.getvalue())
            db.add(exp)
            db.flush()
            db.add_all([ExperimentMetric(experiment_id=exp.id, name=name, value=value)
                        for name, value in result["metrics"].items() if value is not None])
            job.progress = 100
            job.log = [*job.log, "Model artifact and evaluation saved."]
            activity(db, owner, "training.completed", ALGORITHMS[config.task][exp.algorithm][0])
        if mirror_tracking and settings().mlflow_uri:
            from mlops.tracking import log_experiment
            try:
                log_experiment(settings().mlflow_uri, exp, config, artifact.getvalue(), job.log)
            except Exception:
                log.exception("Optional MLflow tracking failed for experiment %s", exp.id)
                stage(job_id, 100, "The workspace saved the experiment. MLflow synchronization failed.")
    except Exception as exc:
        if isinstance(exc, Cancelled):
            status, message = "cancelled", "Training cancelled."
        elif isinstance(exc, (ValueError, TrainingBudgetExceeded)):
            status, message = "failed", str(exc)[:500]
        else:
            log.exception("Training failed for job %s", job_id)
            status, message = "failed", "Unexpected training error. Review server logs for details."
        with SessionLocal.begin() as db:
            job = db.get(Job, job_id)
            if job.status in {"queued", "running"}:
                job.status, job.error, job.log = status, message, [*job.log, message]
                job.finished_at = utcnow()
                activity(db, job.workspace_id, f"training.{status}", "Training job")


def load_model(exp):
    if exp.algorithm == "lightgbm":
        raise ValueError("LightGBM serving is disabled pending an upstream security fix. Retrain with a supported estimator.")
    return joblib.load(BytesIO(exp.artifact))


def seed_demo():
    with SessionLocal.begin() as db:
        demo = db.get(Workspace, DEMO_ID)
        if demo is None:
            db.add(Workspace(id=DEMO_ID, name="ModelForge examples", is_demo=True))
            db.flush()
        versions = {}
        for key in ("iris", "wine", "breast-cancer", "diabetes"):
            dataset = db.scalar(select(Dataset).where(Dataset.workspace_id == DEMO_ID, Dataset.source == key))
            if dataset is None:
                name, _, _, raw = sample(key)
                _, version = dataset_from_bytes(db, DEMO_ID, f"{name}.csv", raw, source=key)
            else:
                version = db.scalar(select(DatasetVersion).where(DatasetVersion.dataset_id == dataset.id))
            versions[key] = version.id
        jobs = []
        for key, task, algorithm in [
            ("iris", "classification", "logistic"), ("wine", "classification", "random_forest"),
            ("breast-cancer", "classification", "tree"), ("iris", "classification", "svm"),
            ("diabetes", "regression", "ridge"),
        ]:
            params = TrainingConfig(dataset_version_id=versions[key], task=task, algorithm=algorithm, target="target")
            match = next((job for job in db.scalars(select(Job).where(
                Job.workspace_id == DEMO_ID, Job.dataset_version_id == versions[key]
            )) if job.config.get("algorithm") == algorithm and job.status == "completed"), None)
            if match is None:
                job = Job(workspace_id=DEMO_ID, dataset_version_id=versions[key], config=params.model_dump())
                db.add(job)
                db.flush()
                jobs.append(job.id)
    for job_id in jobs:
        run_job(job_id, mirror_tracking=False)
    with SessionLocal.begin() as db:
        if not db.scalar(select(Model.id).where(Model.workspace_id == DEMO_ID).limit(1)):
            experiment = db.scalar(select(Experiment).where(Experiment.workspace_id == DEMO_ID,
                                                            Experiment.algorithm == "logistic"))
            if experiment:
                model = Model(workspace_id=DEMO_ID, name="Iris Species Classifier",
                              intended_use="Identify iris species from four botanical measurements for education.")
                db.add(model)
                db.flush()
                db.add(ModelVersion(model_id=model.id, experiment_id=experiment.id, version=1, alias="champion"))
