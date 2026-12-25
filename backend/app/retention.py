"""Preview or remove expired data in bounded transactions."""

import argparse
import json
import logging
from datetime import timedelta
from threading import Event
from time import time

from sqlalchemy import delete, exists, func, select

from .auth import DEMO_ID
from .db import SessionLocal
from .models import (
    Activity, ApiKey, Dataset, DatasetVersion, Deployment, Experiment, ExperimentMetric,
    Job, Model, ModelVersion, MonitoringEvent, Notification, Prediction, RateBucket, SessionToken, Workspace, utcnow,
)


def retain(db, *, apply=False, guest_hours=48, telemetry_days=30, limit=100, now=None):
    now = now or utcnow()
    guests = list(db.scalars(select(Workspace.id).where(
        Workspace.id != DEMO_ID, Workspace.user_id.is_(None), Workspace.is_demo.is_(False),
        Workspace.created_at < now - timedelta(hours=guest_hours),
        ~exists(select(SessionToken.id).where(SessionToken.workspace_id == Workspace.id, SessionToken.expires_at > now)),
        ~exists(select(Job.id).where(Job.workspace_id == Workspace.id, Job.status.in_(["queued", "running"]))),
    ).order_by(Workspace.created_at).limit(limit)))
    counts = {"expired_guest_workspaces": len(guests)}
    expired_buckets = select(RateBucket.digest, RateBucket.window).where(RateBucket.expires < int(time())).limit(limit)
    if apply:
        for key, window in db.execute(expired_buckets).all():
            db.execute(delete(RateBucket).where(RateBucket.digest == key, RateBucket.window == window))
    for model in (Prediction, MonitoringEvent, Activity, Notification):
        expired = select(model.id).where(model.created_at < now - timedelta(days=telemetry_days),
                                         model.workspace_id != DEMO_ID).order_by(model.created_at).limit(limit)
        counts[model.__tablename__] = db.scalar(select(func.count()).select_from(expired.subquery()))
        if apply:
            db.execute(delete(model).where(model.id.in_(expired)).execution_options(synchronize_session=False))
    expired_sessions = select(SessionToken.id).where(SessionToken.expires_at <= now).limit(limit)
    counts["expired_sessions"] = db.scalar(select(func.count()).select_from(expired_sessions.subquery()))
    if apply:
        db.execute(delete(SessionToken).where(SessionToken.id.in_(expired_sessions))
                   .execution_options(synchronize_session=False))
    if not apply or not guests:
        return counts

    erase_workspaces(db, guests)
    return counts


def erase_workspaces(db, owners):
    """Erase a bounded set of eligible owners in one caller-owned transaction."""
    if not owners or DEMO_ID in owners:
        raise ValueError("The public reference workspace cannot be erased.")
    experiments = select(Experiment.id).where(Experiment.workspace_id.in_(owners))
    models = select(Model.id).where(Model.workspace_id.in_(owners))
    datasets = select(Dataset.id).where(Dataset.workspace_id.in_(owners))
    owned = (Prediction, MonitoringEvent, Deployment)
    for model in owned:
        db.execute(delete(model).where(model.workspace_id.in_(owners)))
    db.execute(delete(ModelVersion).where(ModelVersion.model_id.in_(models)))
    db.execute(delete(ExperimentMetric).where(ExperimentMetric.experiment_id.in_(experiments)))
    for model in (Model, Experiment, Job):
        db.execute(delete(model).where(model.workspace_id.in_(owners)))
    db.execute(delete(DatasetVersion).where(DatasetVersion.dataset_id.in_(datasets)))
    for model in (Dataset, Activity, ApiKey, SessionToken):
        db.execute(delete(model).where(model.workspace_id.in_(owners)))
    db.execute(delete(Workspace).where(Workspace.id.in_(owners)))


def scheduled_cleanup(stop: Event, interval: int):
    from sqlalchemy import text

    logger = logging.getLogger(__name__)
    while not stop.wait(interval):
        try:
            with SessionLocal.begin() as db:
                if db.bind.dialect.name == "postgresql" and not db.scalar(
                    text("SELECT pg_try_advisory_xact_lock(7730162)")
                ):
                    continue
                result = retain(db, apply=True)
            logger.info("%s", json.dumps({"event": "retention.completed", **result}))
        except Exception as error:
            logger.error("%s", json.dumps({"event": "retention.failed", "error_type": type(error).__name__}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Commit the displayed cleanup policy.")
    parser.add_argument("--guest-hours", type=int, default=48)
    parser.add_argument("--telemetry-days", type=int, default=30)
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()
    if args.guest_hours < 24 or args.telemetry_days < 1 or not 1 <= args.limit <= 1000:
        parser.error("Use at least 24 guest hours, one telemetry day, and a batch limit from 1 to 1,000.")
    with SessionLocal.begin() as db:
        result = retain(db, **vars(args))
    print(json.dumps({"applied": args.apply, **result}))


if __name__ == "__main__":
    main()
