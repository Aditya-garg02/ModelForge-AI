from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ..auth import rate_limit, readable_workspace, workspace
from ..db import get_db
from ..models import MonitorSchedule, Notification, Workspace, utcnow
from ..operations import run_due
from .experiments import get_experiment

router = APIRouter(prefix="/operations", tags=["Monitoring schedules and notifications"])


class ScheduleInput(BaseModel):
    experiment_id: str = Field(max_length=32)
    interval_minutes: int = Field(60, ge=15, le=1440)
    threshold: float = Field(0.2, gt=0, le=1)
    enabled: bool = True


@router.get("/schedules")
def schedules(space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    rows = db.scalars(select(MonitorSchedule).where(MonitorSchedule.workspace_id == space.id))
    return [{"id": row.id, "experiment_id": row.experiment_id, "interval_minutes": row.interval_minutes,
             "threshold": row.threshold, "enabled": row.enabled, "next_run": row.next_run} for row in rows]


@router.post("/schedules", status_code=201)
def schedule(body: ScheduleInput, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    if space.user_id is None:
        raise HTTPException(403, "Sign in to schedule monitoring.")
    get_experiment(db, body.experiment_id, space.id)
    rate_limit(("schedule", space.id), 10, 3600)
    if db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(7730164)"))
    row = db.scalar(select(MonitorSchedule).where(MonitorSchedule.workspace_id == space.id,
                    MonitorSchedule.experiment_id == body.experiment_id))
    if row is None:
        if db.scalar(select(func.count()).select_from(MonitorSchedule)) >= 100:
            raise HTTPException(409, "The service monitoring-schedule limit has been reached.")
        row = MonitorSchedule(workspace_id=space.id, experiment_id=body.experiment_id)
        db.add(row)
    row.interval_minutes, row.threshold, row.enabled = body.interval_minutes, body.threshold, body.enabled
    row.next_run = utcnow()
    db.commit()
    return {"id": row.id, "enabled": row.enabled}


@router.post("/schedules/{identifier}/run")
def run_schedule(identifier: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    row = db.scalar(select(MonitorSchedule).where(MonitorSchedule.id == identifier,
                    MonitorSchedule.workspace_id == space.id))
    if row is None:
        raise HTTPException(404, "Schedule not found.")
    rate_limit(("schedule-run", space.id), 3, 300)
    row.next_run, row.enabled = utcnow(), True
    db.flush()
    count = run_due(db, owner=space.id)
    db.commit()
    return {"processed": count}


@router.get("/notifications")
def notifications(space: Workspace = Depends(readable_workspace), db: Session = Depends(get_db)):
    rows = db.scalars(select(Notification).where(Notification.workspace_id == space.id)
                      .order_by(Notification.created_at.desc()).limit(100))
    return [{"id": row.id, "subject": row.subject, "details": row.details, "read": row.read,
             "created_at": row.created_at} for row in rows]


@router.post("/notifications/{identifier}/read")
def mark_read(identifier: str, space: Workspace = Depends(readable_workspace), db: Session = Depends(get_db)):
    row = db.scalar(select(Notification).where(Notification.id == identifier, Notification.workspace_id == space.id))
    if row is None:
        raise HTTPException(404, "Notification not found.")
    row.read = True
    db.commit()
    return {"read": True}
