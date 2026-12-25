import subprocess
import sys

from backend.app.db import Base, SessionLocal, engine
from backend.app.models import Dataset, DatasetVersion, Job, Workspace
from backend.app.schemas import TrainingConfig
from backend.app.services import run_isolated


def test_isolated_training_terminates_a_stuck_process_and_records_failure(monkeypatch):
    Base.metadata.create_all(engine)
    with SessionLocal.begin() as db:
        space = Workspace(name="Isolated fixture")
        db.add(space)
        db.flush()
        data = Dataset(workspace_id=space.id, name="Fixture")
        db.add(data)
        db.flush()
        version = DatasetVersion(dataset_id=data.id, version=1, data=b"x\n1\n", profile={})
        db.add(version)
        db.flush()
        job = Job(workspace_id=space.id, dataset_version_id=version.id,
                  config=TrainingConfig(dataset_version_id=version.id, time_budget=10).model_dump())
        db.add(job)
        db.flush()
        identifier = job.id
    real_popen, children = subprocess.Popen, []

    def stuck(*args, **kwargs):
        child = real_popen([sys.executable, "-c", "import time; time.sleep(120)"], **kwargs)
        children.append(child)
        return child

    clock = iter([0.0, 999.0])
    monkeypatch.setattr("backend.app.services.subprocess.Popen", stuck)
    monkeypatch.setattr("backend.app.services.monotonic", lambda: next(clock))
    run_isolated(identifier)
    assert children[0].poll() is not None
    with SessionLocal() as db:
        row = db.get(Job, identifier)
        assert row.status == "failed" and "hard wall-clock" in row.error and row.finished_at is not None
