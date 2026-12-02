from io import BytesIO
from time import monotonic, sleep

import joblib
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app.db import Base, engine
from backend.app.main import app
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
    assert client.get(f"{endpoint}/report/pdf", headers=headers).content.startswith(b"%PDF")
    assert "Iris" in client.get(f"{endpoint}/report/html", headers=headers).text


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
