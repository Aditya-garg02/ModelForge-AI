from datetime import timedelta
from io import BytesIO
from time import monotonic, sleep

import joblib
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from backend.app.db import Base, SessionLocal, engine, make_engine
from backend.app.main import app
from backend.app.models import Deployment, SessionToken, Workspace, utcnow
from backend.app.retention import retain
from backend.app.services import run_job
from datasets.catalog import sample


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(engine)
    with TestClient(app) as active:
        yield active
    engine.dispose()


def guest(client):
    response = client.post("/api/auth/guest")
    assert response.status_code == 201, response.text
    return {"Authorization": "Bearer " + response.json()["token"]}


def poll(client, headers, job_id):
    end = monotonic() + 20
    while monotonic() < end:
        response = client.get(f"/api/jobs/{job_id}", headers=headers)
        assert response.status_code == 200, response.text
        result = response.json()
        if result["status"] in {"completed", "failed", "cancelled"}:
            return result
        sleep(.05)
    pytest.fail("Training did not finish.")


def upload(client, headers):
    result = client.post("/api/datasets", headers=headers, files={"file": ("Iris.csv", sample("iris")[-1], "text/csv")})
    assert result.status_code == 201, result.text
    return result.json()


def test_upload_train_predict_and_deploy(client):
    headers, stranger = guest(client), guest(client)
    dataset = upload(client, headers)
    version, dataset_id = dataset["version_id"], dataset["id"]
    assert dataset["profile"]["rows"] == 150
    assert client.get("/api/datasets", headers=stranger).json() == []
    assert client.get(f"/api/datasets/versions/{version}/explore", headers=stranger).status_code == 404
    assert client.patch(f"/api/datasets/{dataset_id}", headers=headers, json={"target": "target"}).status_code == 200
    config = {"dataset_version_id": version, "algorithm": "logistic", "target": "target"}
    preview = client.post("/api/datasets/preprocessing", headers=headers, json=config)
    assert preview.status_code == 200, preview.text
    assert preview.json()["output_shape"][1] == 4
    job = client.post("/api/jobs", headers=headers, json=config)
    assert job.status_code == 202, job.text
    done = poll(client, headers, job.json()["id"])
    assert done["status"] == "completed", done
    exp = done["experiment_id"]
    endpoint = f"/api/experiments/{exp}"
    result = client.get(endpoint, headers=headers).json()
    assert result["basis"] == "Held-out test"
    assert result["metrics"]["accuracy"] > .8
    assert result["config"]["seed"] == 42
    assert client.get(endpoint, headers=stranger).status_code == 404
    assert client.post(f"{endpoint}/predict", headers=stranger, json={"features": {}}).status_code == 404
    assert client.get(f"{endpoint}/artifact", headers=stranger).status_code == 404
    features = {"sepal length (cm)": 5.1, "sepal width (cm)": 3.5, "petal length (cm)": 1.4, "petal width (cm)": .2}
    prediction = client.post(f"{endpoint}/predict", headers=headers, json={"features": features, "explain": True})
    assert prediction.status_code == 200, prediction.text
    row = prediction.json()["rows"][0]
    assert row["prediction"] == "setosa" and len(row["explanation"]) == 4
    download = client.get(f"{endpoint}/artifact", headers=headers)
    pipeline = joblib.load(BytesIO(download.content))
    assert pipeline.predict(pd.DataFrame([features]))[0] == row["prediction"]
    assert client.post(f"{endpoint}/predict", headers=headers, json={"features": {}}).status_code == 422
    batch = client.post(f"{endpoint}/batch", headers=headers, json={"rows": [features] * 10})
    assert batch.status_code == 200 and batch.json()["count"] == 10
    monitor = client.get("/api/monitoring/" + exp, headers=headers).json()
    assert monitor["predictions"] == 11 and len(monitor["drift"]) == 4
    assert monitor["performance"] is None and monitor["error_rate"] > 0
    assert client.put(f"/api/monitoring/predictions/{row['id']}/label", headers=headers,
                      json={"label": "setosa"}).status_code == 200
    assert client.get("/api/monitoring/" + exp, headers=headers).json()["performance"] == {"accuracy": 1}
    snapshots = "/api/monitoring/" + exp + "/snapshots"
    assert client.post(snapshots, headers=headers).status_code == 201
    assert client.get(snapshots, headers=headers).json()[0]["sample"] == 11
    model = client.post("/api/models", headers=headers, json={"experiment_id": exp, "name": "Iris validation"})
    assert model.status_code == 201, model.text
    model_version = model.json()["versions"][0]["id"]
    assert client.put(f"/api/deployments/{model_version}", headers=stranger).status_code == 404
    activated = client.put(f"/api/deployments/{model_version}", headers=headers)
    assert activated.status_code == 200, activated.text
    assert client.get("/api/deployments", headers=headers).json()[0]["id"] == activated.json()["id"]
    assert client.get("/api/deployments", headers=stranger).json() == []
    deploy = f"/api/inference/{activated.json()['id']}"
    key = client.post("/api/keys", headers=headers, json={"name": "Integration test"}).json()
    other_key = client.post("/api/keys", headers=stranger, json={"name": "Other workspace"}).json()["key"]
    assert client.get(f"{deploy}/schema").status_code == 401
    assert client.get(f"{deploy}/schema", headers={"X-API-Key": other_key}).status_code == 404
    assert client.post(f"{deploy}/predict", headers={"X-API-Key": key["key"]},
                       json={"features": features}).json()["rows"][0]["prediction"] == "setosa"
    assert client.delete("/api/keys/" + key["id"], headers=headers).status_code == 204
    assert client.get(f"{deploy}/schema", headers={"X-API-Key": key["key"]}).status_code == 401
    retained_key = client.post("/api/keys", headers=headers, json={"name": "Guest expiration test"}).json()["key"]
    assert client.get(f"{endpoint}/report/pdf", headers=headers).content.startswith(b"%PDF")
    assert "Iris" in client.get(f"{endpoint}/report/html", headers=headers).text
    with SessionLocal.begin() as db:
        owner = db.get(Deployment, activated.json()["id"]).workspace_id
        db.execute(update(SessionToken).where(SessionToken.workspace_id == owner)
                   .values(expires_at=utcnow() - timedelta(hours=1)))
        db.get(Workspace, owner).created_at = utcnow() - timedelta(days=3)
    assert client.get(f"{deploy}/schema", headers={"X-API-Key": retained_key}).status_code == 401
    with SessionLocal.begin() as db:
        assert retain(db)["expired_guest_workspaces"] == 1
        assert db.get(Workspace, owner) is not None
    with SessionLocal.begin() as db:
        assert retain(db, apply=True)["expired_guest_workspaces"] == 1
    with SessionLocal() as db:
        assert db.get(Workspace, owner) is None
        assert db.get(Deployment, activated.json()["id"]) is None


def test_accounts_and_invalid_job_retry(client):
    body = {"email": "student@example.org", "password": "a long test password"}
    register = client.post("/api/auth/register", json=body)
    assert register.status_code == 201, register.text
    assert client.post("/api/auth/login", json={**body, "password": "different pass"}).status_code == 401
    signed_in = client.post("/api/auth/login", json=body)
    assert signed_in.status_code == 200
    headers = {"Authorization": "Bearer " + signed_in.json()["token"]}
    assert signed_in.json()["id"] == register.json()["id"]
    dataset = upload(client, headers)
    job = client.post("/api/jobs", headers=headers, json={
        "dataset_version_id": dataset["version_id"], "algorithm": "tree", "target": "sepal length (cm)",
        "params": {"max_depth": 1000},
    })
    assert job.status_code == 202, job.text
    result = poll(client, headers, job.json()["id"])
    assert result["status"] == "failed" and result["error"]
    assert client.post(f"/api/jobs/{result['id']}/retry", headers=headers).status_code == 202
    assert client.delete("/api/auth/session", headers=headers).status_code == 204
    assert client.get("/api/datasets", headers=headers).status_code == 401


def test_regression_workflow_and_saved_config_reproduction(client):
    headers = guest(client)
    raw = b"x,z,target\n" + b"".join(f"{i},{i%4},{3*i+1}\n".encode() for i in range(100))
    upload = client.post("/api/datasets", headers=headers, files={"file": ("regression.csv", raw, "text/csv")})
    assert upload.status_code == 201, upload.text
    config = {"dataset_version_id": upload.json()["version_id"], "task": "regression",
              "algorithm": "linear", "target": "target", "impute": "mean"}
    assert client.post("/api/datasets/preprocessing", headers=headers, json=config).json()["output_shape"][1] == 2
    job = client.post("/api/jobs", headers=headers, json=config)
    done = poll(client, headers, job.json()["id"])
    assert done["status"] == "completed", done
    endpoint = "/api/experiments/" + done["experiment_id"]
    report = client.get(endpoint, headers=headers).json()
    assert report["metrics"]["rmse"] == pytest.approx(0, abs=1e-8)
    reproduce = client.post(endpoint + "/reproduce", headers=headers)
    again = poll(client, headers, reproduce.json()["id"])
    assert again["status"] == "completed", again
    assert client.get("/api/experiments/" + again["experiment_id"], headers=headers).json()["metrics"] == report["metrics"]
    model = client.post("/api/models", headers=headers, json={"experiment_id": report["id"], "name": "Regression test"})
    assert model.status_code == 201, model.text
    deployment = client.put("/api/deployments/" + model.json()["versions"][0]["id"], headers=headers).json()
    api_key = client.post("/api/keys", headers=headers, json={"name": "Regression test"}).json()["key"]
    prediction = client.post("/api/inference/" + deployment["id"] + "/predict", headers={"X-API-Key": api_key},
                             json={"features": {"x": 12, "z": 0}})
    assert prediction.status_code == 200, prediction.text
    assert prediction.json()["rows"][0]["prediction"] == pytest.approx(37)


def test_job_queue_ownership_and_cancellation(client, monkeypatch):
    from backend.app.routes import experiments

    pending = []
    monkeypatch.setattr(experiments, "enqueue", pending.append)
    headers, stranger = guest(client), guest(client)
    version = upload(client, headers)["version_id"]
    config = {"dataset_version_id": version, "algorithm": "logistic", "target": "target"}
    job = client.post("/api/jobs", headers=headers, json=config)
    assert job.status_code == 202
    identifier = job.json()["id"]
    assert pending == [identifier]
    assert client.post("/api/jobs", headers=headers, json=config).status_code == 409
    assert client.post(f"/api/jobs/{identifier}/cancel", headers=stranger).status_code == 404
    assert client.post(f"/api/jobs/{identifier}/cancel", headers=headers).status_code == 200
    run_job(identifier)
    done = poll(client, headers, identifier)
    assert done["status"] == "cancelled" and done["experiment_id"] is None
    assert client.post(f"/api/jobs/{identifier}/retry", headers=headers).status_code == 202


def test_request_safety_and_dataset_deletion(client):
    origin = "http://localhost:5173"
    assert client.options("/api/datasets", headers={"Origin": origin, "Access-Control-Request-Method": "POST"}
                          ).headers["access-control-allow-origin"] == origin
    disallowed = client.options("/api/datasets", headers={
        "Origin": "https://example.invalid", "Access-Control-Request-Method": "POST",
    })
    assert "access-control-allow-origin" not in disallowed.headers
    rejection = client.post("/api/auth/login", json={"email": "student@example.org", "password": "dummy"})
    assert rejection.status_code == 422 and "dummy" not in rejection.text
    assert rejection.headers["cache-control"] == "no-store"
    too_large = client.post("/api/datasets", headers={"Content-Length": str(100 * 1024 * 1024)}, content=b"")
    assert too_large.status_code == 413

    headers, stranger = guest(client), guest(client)
    raw = b"name,value\n=example,1\nnormal,-2\n"
    result = client.post("/api/datasets", headers=headers, files={"file": ("../review.csv", raw, "text/csv")})
    assert result.status_code == 201, result.text
    dataset = result.json()
    assert dataset["name"] == "review"
    path = f"/api/datasets/versions/{dataset['version_id']}/download"
    assert client.get(path, headers=stranger).status_code == 404
    download = client.get(path, headers=headers)
    assert "'=example" in download.text and "normal,-2" in download.text
    assert client.post("/api/datasets", headers=headers, files={"file": ("artifact.joblib", b"invalid")}).status_code == 422
    assert client.delete(f"/api/datasets/{dataset['id']}", headers=stranger).status_code == 404
    assert client.delete(f"/api/datasets/{dataset['id']}", headers=headers).status_code == 204
    assert client.get(path, headers=headers).status_code == 404


def test_weighted_rate_limit_and_hashed_session_tokens(client):
    from fastapi import HTTPException

    from backend.app.auth import digest, rate_limit

    token = guest(client)["Authorization"].split()[-1]
    with SessionLocal() as db:
        assert db.scalar(select(SessionToken).where(SessionToken.digest == token)) is None
        assert db.scalar(select(SessionToken).where(SessionToken.digest == digest(token))) is not None
    rate_limit(("audit", "batch-test"), 10, weight=7)
    with pytest.raises(HTTPException) as error:
        rate_limit(("audit", "batch-test"), 10, weight=4)
    assert error.value.status_code == 429


def test_public_profile_requires_https_origin_and_tls_database():
    from pydantic import ValidationError

    from backend.app.config import Settings

    secret = "private-test-value"
    with pytest.raises(ValidationError) as error:
        Settings(require_postgres_tls=True, cors_origins="*", database_url=secret)
    assert secret not in str(error.value)
    assert Settings(require_postgres_tls=True, cors_origins="https://portal.example.org").require_postgres_tls
    with pytest.raises(ValueError, match="PostgreSQL with TLS"):
        make_engine("sqlite:///:memory:", require_postgres_tls=True)
    secured = make_engine("postgresql://example-user@db.example.org/demo?sslmode=require", require_postgres_tls=True)
    assert secured.url.query["sslmode"] == "require"
    secured.dispose()
