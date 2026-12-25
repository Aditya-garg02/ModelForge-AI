"""Run inside an isolated Full API container to test forced worker timeout recovery."""

import json
import argparse
from datetime import timedelta
from time import monotonic, sleep

import numpy as np
import pandas as pd
from sqlalchemy import select

from backend.app.config import settings
from backend.app.db import SessionLocal
from backend.app.models import Experiment, Job, Workspace, utcnow
from backend.app.schemas import TrainingConfig
from backend.app.services import dataset_from_bytes, expire_interrupted_jobs
from mlops.worker import app, execute


def await_status(identifier, statuses, seconds=40):
    end = monotonic() + seconds
    while monotonic() < end:
        with SessionLocal() as db:
            job = db.get(Job, identifier)
            if job.status in statuses:
                return job.status
        sleep(.1)
    raise RuntimeError("Worker status did not reach the expected state.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume")
    args = parser.parse_args()
    if settings().profile != "full" or not settings().broker_url:
        raise SystemExit("Use an isolated Full stack with a real Redis worker.")
    if args.resume:
        execute.apply_async(args=[args.resume])
        assert await_status(args.resume, {"completed", "failed"}, seconds=90) == "completed"
        with SessionLocal() as db:
            assert db.scalar(select(Experiment.id).where(Experiment.job_id == args.resume)) is not None
        print(json.dumps({"recovery_job": args.resume, "subsequent_training_persisted": True}))
        return
    rng = np.random.default_rng(42)
    frame = pd.DataFrame(rng.normal(size=(3000, 40)), columns=["x" + str(i) for i in range(40)])
    frame["target"] = rng.integers(0, 2, len(frame)).astype(str)
    ready_by = monotonic() + 90
    before = None
    while monotonic() < ready_by:
        before = app.control.inspect(timeout=3).stats()
        if before:
            break
        sleep(.5)
    if not before or len(before) != 1:
        raise RuntimeError("Use one isolated audit worker.")
    worker_name = next(iter(before))
    if before[worker_name]["pool"]["timeouts"][1] != 1:
        raise RuntimeError("Use a dedicated audit worker with a one-second global hard limit.")
    previous_processes = before[worker_name]["pool"]["processes"]
    with SessionLocal.begin() as db:
        space = Workspace(name="Worker recovery audit")
        db.add(space)
        db.flush()
        _, version = dataset_from_bytes(db, space.id, "timeout.csv", frame.to_csv(index=False).encode())
        config = TrainingConfig(dataset_version_id=version.id, task="classification", target="target",
                                algorithm="random_forest", params={"n_estimators": 100, "max_depth": 20})
        timed = Job(workspace_id=space.id, dataset_version_id=version.id, config=config.model_dump())
        db.add(timed)
        db.flush()
        job_id, owner, version_id = timed.id, space.id, version.id
    execute.apply_async(args=[job_id])
    await_status(job_id, {"running"})
    deadline = monotonic() + 30
    replaced = False
    while monotonic() < deadline:
        current = app.control.inspect(timeout=3).stats() or {}
        processes = current.get(worker_name, {}).get("pool", {}).get("processes", [])
        if processes and processes != previous_processes:
            replaced = True
            break
        sleep(.5)
    if not replaced:
        raise RuntimeError("Hard timeout did not replace the worker child. Recovery is unverified.")
    with SessionLocal.begin() as db:
        row = db.get(Job, job_id)
        if row.status != "running":
            raise RuntimeError("Expected an interrupted running record after process termination.")
        # Advance the record's age to exercise the normal five-minute watchdog immediately.
        row.started_at = utcnow() - timedelta(minutes=6)
    with SessionLocal() as db:
        expire_interrupted_jobs(db)
        assert db.get(Job, job_id).status == "failed"
    with SessionLocal.begin() as db:
        retry = Job(workspace_id=owner, dataset_version_id=version_id,
                    config=config.model_copy(update={"algorithm": "logistic", "params": {}}).model_dump())
        db.add(retry)
        db.flush()
        retry_id = retry.id
    print(json.dumps({"interrupted_job": job_id, "recovery_job": retry_id,
                      "worker_child_replaced": True,
                      "watchdog_failed_interrupted_job": True}))


if __name__ == "__main__":
    main()
