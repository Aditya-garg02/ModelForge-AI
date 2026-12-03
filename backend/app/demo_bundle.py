"""Install a demo database generated from bundled datasets during the image build."""

import sqlite3
from pathlib import Path

from sqlalchemy import create_engine, select

from .auth import DEMO_ID
from .db import SessionLocal, engine
from .models import Activity, Dataset, DatasetVersion, Experiment, ExperimentMetric, Job, Model, ModelVersion, Workspace
from .services import seed_demo

TABLES = (Workspace, Dataset, DatasetVersion, Job, Experiment, ExperimentMetric, Model, ModelVersion, Activity)


def install_demo_bundle(path, sessions=SessionLocal):
    bundle = Path(path).resolve(strict=True)
    if not bundle.is_file():
        raise ValueError("The configured demo bundle must be a local SQLite file.")
    source = create_engine("sqlite://", creator=lambda: sqlite3.connect(
        f"{bundle.as_uri()}?mode=ro&immutable=1", uri=True,
    ))
    try:
        with sessions.begin() as db, source.connect() as fixtures:
            if db.get(Workspace, DEMO_ID) is not None:
                return False
            owners = fixtures.execute(select(Workspace.id, Workspace.user_id)).all()
            if owners != [(DEMO_ID, None)]:
                raise ValueError("The demo bundle must contain only the public reference workspace.")
            if fixtures.scalar(select(Model.id).where(Model.workspace_id == DEMO_ID).limit(1)) is None:
                raise ValueError("The image build did not produce a demo model.")
            for model in TABLES:
                table = model.__table__
                rows = [dict(row) for row in fixtures.execute(select(table)).mappings()]
                if rows:
                    db.execute(table.insert(), rows)
        return True
    finally:
        source.dispose()


if __name__ == "__main__":
    seed_demo()
    with SessionLocal() as session:
        if session.scalar(select(Model.id).where(Model.workspace_id == DEMO_ID)) is None:
            raise SystemExit("Failed to train the public demo model.")
    engine.dispose()
