from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from time import monotonic, sleep
from uuid import uuid4

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sklearn.metrics import confusion_matrix
from sqlalchemy import func, select

from backend.app.auth import rate_limit
from backend.app.db import Base, SessionLocal, engine
from backend.app.main import app
from backend.app.models import ApiKey, Dataset, Job, RateBucket, User, Workspace, utcnow
from backend.app.schemas import TrainingConfig
from datasets.catalog import sample
from ml_engine.data import load_frame
from ml_engine.evaluation import probability_evaluation
from ml_engine.quality import assess, compare_versions
from ml_engine.training import train


@pytest.mark.parametrize("task,key", [("classification", "iris"), ("regression", "diabetes")])
@pytest.mark.parametrize("mode", ["quick", "balanced", "advanced"])
def test_automl_mode_matrix(task, key, mode):
    frame = load_frame(key + ".csv", sample(key)[-1], 500, 20)
    config = TrainingConfig(dataset_version_id="test", task=task, target="target", mode=mode,
                            trials=2, folds=2, time_budget=60)
    model, result = train(frame, config)
    valid = [row for row in result["leaderboard"] if "error" not in row]
    lower = result["primary_metric"] in {"rmse", "mae", "mse"}
    winner = min(valid, key=lambda row: row["validation"]) if lower else max(valid, key=lambda row: row["validation"])
    assert result["algorithm"] == winner["algorithm"]
    assert all(len(row["cv_scores"]) == 2 and row["duration"] > 0 and row["transformed_features"] > 0 for row in valid)
    assert len(model.predict(frame.head(2))) == 2
    assert result["splits"]["test"] > 0 and result["basis"] == "Held-out test"


def test_quality_and_version_comparison_describe_actual_data():
    frame = pd.DataFrame({"x": [1., 2., 3., 4., np.nan], "target": [1., 2., 3., 4., 4.], "constant": ["a"] * 5})
    quality = assess(frame, "target")
    assert quality["score"] < 100 and quality["constant_columns"] == ["constant"]
    assert any("missing" in text for text in quality["recommendations"])
    assert any("leakage" in text for text in quality["warnings"])
    assert quality["suggested_task"] == "classification"
    changed = frame.drop(columns=["constant"]).assign(new=1).iloc[:3]
    comparison = compare_versions(frame, changed)
    assert comparison["rows_delta"] == -2
    assert comparison["added_columns"] == ["new"] and comparison["removed_columns"] == ["constant"]


def test_binary_thresholds_use_full_held_out_outputs():
    frame = load_frame("iris.csv", sample("iris")[-1], 300, 10)
    frame = frame[frame.target != "virginica"]
    model, _ = train(frame, TrainingConfig(dataset_version_id="test", task="classification",
                                         target="target", algorithm="logistic"))
    x, y = frame.drop(columns=["target"]), frame.target
    _, detail = probability_evaluation(model, x, y, True)
    for row in detail["threshold_analysis"]:
        expected = confusion_matrix(y == model.classes_[1], model.predict_proba(x)[:, 1] >= row["threshold"],
                                    labels=[False, True])
        assert np.array_equal(row["confusion"], expected) and expected.sum() == len(frame)


def test_shared_rate_reservations_are_atomic_across_connections():
    Base.metadata.create_all(engine)
    key = ("concurrent", uuid4().hex)

    def reserve(_):
        try:
            rate_limit(key, 10, weight=3)
            return True
        except HTTPException as error:
            assert error.status_code == 429
            return False

    with ThreadPoolExecutor(max_workers=8) as executor:
        assert sum(executor.map(reserve, range(12))) == 3
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(RateBucket)) > 0


def test_owned_quality_key_expiry_and_account_erasure():
    Base.metadata.create_all(engine)
    with TestClient(app) as client:
        email = uuid4().hex + "@example.test"
        password = "test-only-secret-123"
        account = client.post("/api/auth/register", json={"email": email, "password": password}).json()
        headers = {"Authorization": "Bearer " + account["token"]}
        uploaded = client.post("/api/datasets", headers=headers,
                               files={"file": ("iris.csv", sample("iris")[-1], "text/csv")}).json()
        version = uploaded["version_id"]
        quality = client.get(f"/api/datasets/versions/{version}/quality?target=target", headers=headers)
        assert quality.status_code == 200 and quality.json()["suggested_task"] == "classification"
        report = client.get(f"/api/datasets/versions/{version}/quality?report=true", headers=headers)
        assert report.headers["content-type"] == "application/json"
        assert "attachment" in report.headers["content-disposition"]
        key = client.post("/api/keys", headers=headers, json={"name": "Expiring", "expires_days": 1}).json()
        with SessionLocal.begin() as db:
            row = db.get(ApiKey, key["id"])
            assert row.expires_at is not None
            row.expires_at = utcnow() - timedelta(seconds=1)
        assert client.get("/api/inference/missing/health", headers={"X-API-Key": key["key"]}).status_code == 401
        job = client.post("/api/jobs", headers=headers, json={"dataset_version_id": version, "target": "target",
                                                            "algorithm": "logistic"}).json()
        deadline = monotonic() + 20
        while monotonic() < deadline:
            status = client.get("/api/jobs/" + job["id"], headers=headers).json()
            if status["status"] == "completed":
                break
            sleep(.05)
        assert status["status"] == "completed"
        second = client.post("/api/datasets/" + uploaded["id"] + "/versions", headers=headers,
                             files={"file": ("iris.csv", sample("iris")[-1].replace(b"target", b"next_target"),
                                              "text/csv")})
        assert second.status_code == 201
        assert client.patch("/api/datasets/" + uploaded["id"], headers=headers,
                            json={"target": "next_target"}).status_code == 200
        old_quality = client.get(f"/api/datasets/versions/{version}/quality", headers=headers)
        assert old_quality.status_code == 200 and old_quality.json()["target"] is None
        change = client.get("/api/datasets/versions/" + second.json()["version_id"] + "/compare/" + version,
                            headers=headers).json()
        assert change["added_columns"] == ["next_target"] and change["removed_columns"] == ["target"]
        with SessionLocal.begin() as db:
            db.get(Job, job["id"]).status = "running"
        erase = {"confirmation": account["name"], "password": password}
        assert client.request("DELETE", "/api/auth/workspace", headers=headers, json=erase).status_code == 409
        with SessionLocal.begin() as db:
            db.get(Job, job["id"]).status = "completed"
        assert client.request("DELETE", "/api/auth/workspace", headers=headers,
                              json={**erase, "password": "incorrect"}).status_code == 401
        assert client.request("DELETE", "/api/auth/workspace", headers=headers, json=erase).status_code == 204
        assert client.get("/api/auth/me", headers=headers).status_code == 401
        with SessionLocal() as db:
            assert db.get(Workspace, account["id"]) is None
            assert db.get(Dataset, uploaded["id"]) is None
            assert db.scalar(select(User).where(User.email == email)) is None


def test_scheduled_retention_removes_expired_guest_and_preserves_active_owner():
    from backend.app.retention import scheduled_cleanup

    Base.metadata.create_all(engine)
    with SessionLocal.begin() as db:
        expired = Workspace(name="Expired maintenance fixture", created_at=utcnow() - timedelta(days=4))
        active = Workspace(name="Current maintenance fixture")
        db.add_all([expired, active])
        db.flush()
        expired_id, active_id = expired.id, active.id

    class OneInterval:
        def __init__(self):
            self.calls = 0

        def wait(self, _interval):
            self.calls += 1
            return self.calls > 1

    scheduled_cleanup(OneInterval(), 60)
    with SessionLocal() as db:
        assert db.get(Workspace, expired_id) is None
        assert db.get(Workspace, active_id) is not None
