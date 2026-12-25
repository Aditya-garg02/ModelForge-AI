"""Bounded, workspace-scoped drift scheduling and in-app delivery."""

import json
import logging
from datetime import timedelta

from sqlalchemy import select, text
from fastapi import HTTPException

from .db import SessionLocal
from .config import settings
from .models import MonitorSchedule, MonitoringEvent, Notification, Prediction, Workspace, utcnow


def run_due(db, *, owner=None, limit=4, now=None):
    from .routes.models import monitor

    now = now or utcnow()
    if db.bind.dialect.name == "postgresql" and not db.scalar(text("SELECT pg_try_advisory_xact_lock(7730163)")):
        return 0
    query = select(MonitorSchedule).where(MonitorSchedule.enabled.is_(True), MonitorSchedule.next_run <= now)
    if owner:
        query = query.where(MonitorSchedule.workspace_id == owner)
    rows = db.scalars(query.order_by(MonitorSchedule.next_run).limit(limit).with_for_update()).all()
    for row in rows:
        space = db.get(Workspace, row.workspace_id)
        row.next_run = now + timedelta(minutes=row.interval_minutes)
        try:
            status = monitor(row.experiment_id, row.threshold, space, db)
            alerts = [item["feature"] for item in status["drift"] if item.get("alert")]
            drift_detected = bool(alerts)
            if status["sample"] >= 10 and status["latency_ms"] > settings().monitor_latency_warn_ms:
                alerts.append("Serving latency")
            if status["requests"] >= 10 and status["error_rate"] > settings().monitor_error_warn_ratio:
                alerts.append("Prediction error rate")
            details = {key: status[key] for key in ("predictions", "sample", "error_rate", "latency_ms", "labelled", "performance")}
            details.update({"alerts": alerts, "threshold": row.threshold, "scheduled": True})
            db.add(MonitoringEvent(workspace_id=space.id, experiment_id=row.experiment_id, details=details))
            latest_prediction = db.scalar(select(Prediction.id).where(
                Prediction.workspace_id == space.id, Prediction.experiment_id == row.experiment_id
            ).order_by(Prediction.created_at.desc(), Prediction.id.desc()).limit(1))
            prior = db.scalar(select(Notification).where(Notification.workspace_id == space.id,
                Notification.subject.in_(["Dataset drift detected", "Serving health threshold exceeded"]),
                Notification.details["experiment_id"].as_string() == row.experiment_id
            ).order_by(Notification.created_at.desc()).limit(1))
            duplicate = prior and prior.details.get("experiment_id") == row.experiment_id and (
                prior.details.get("last_prediction") == latest_prediction and prior.details.get("alerts") == alerts
            )
            if alerts and not duplicate:
                db.add(Notification(workspace_id=space.id,
                                    subject="Dataset drift detected" if drift_detected else "Serving health threshold exceeded",
                                    details={"experiment_id": row.experiment_id, "alerts": alerts,
                                             "last_prediction": latest_prediction,
                                             "channel": "in-app", "status": "delivered"}))
        except (ValueError, KeyError, HTTPException) as error:
            if isinstance(error, HTTPException) and error.status_code == 404:
                row.enabled = False
            db.add(Notification(workspace_id=space.id, subject="Scheduled monitoring needs attention",
                                details={"experiment_id": row.experiment_id, "error": type(error).__name__,
                                         "channel": "in-app", "status": "failed"}))
    return len(rows)


def scheduled_operations(stop):
    logger = logging.getLogger(__name__)
    while not stop.wait(60):
        try:
            with SessionLocal.begin() as db:
                count = run_due(db)
                from sqlalchemy import delete
                from time import time
                from .models import Prediction, RateBucket

                expired = db.execute(select(RateBucket.digest, RateBucket.window)
                                     .where(RateBucket.expires < int(time())).limit(1000)).all()
                for identifier, window in expired:
                    db.execute(delete(RateBucket).where(RateBucket.digest == identifier, RateBucket.window == window))
                stale = select(Prediction.id).order_by(Prediction.created_at.desc(), Prediction.id.desc()).offset(10000)
                db.execute(delete(Prediction).where(Prediction.id.in_(stale)).execution_options(synchronize_session=False))
            if count:
                logger.info("%s", json.dumps({"event": "monitoring.scheduled", "count": count}))
        except Exception as error:
            logger.error("%s", json.dumps({"event": "monitoring.failed", "error_type": type(error).__name__}))
