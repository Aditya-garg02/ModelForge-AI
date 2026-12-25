"""Exercise an isolated Compose project's Redis worker, PostgreSQL, and MLflow."""

import argparse
import hashlib
import json
import subprocess
from secrets import token_hex
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

IRIS = {"sepal length (cm)": 5.1, "sepal width (cm)": 3.5, "petal length (cm)": 1.4, "petal width (cm)": .2}


def request(url, method="GET", body=None, headers=None, timeout=10):
    data = json.dumps(body).encode() if body is not None else None
    options = {**(headers or {}), **({"Content-Type": "application/json"} if data is not None else {})}
    with urlopen(Request(url, data=data, method=method, headers=options), timeout=timeout) as response:
        result = response.read()
        return json.loads(result) if response.headers.get_content_type() == "application/json" else result


def wait_until(callback, description, timeout=90):
    end = monotonic() + timeout
    last_status = None
    while monotonic() < end:
        try:
            result = callback()
            if result:
                return result
        except (HTTPError, URLError, OSError) as error:
            last_status = getattr(error, "code", type(error).__name__)
        sleep(.5)
    raise RuntimeError(f"Timed out waiting for {description} (last HTTP or network status: {last_status}).")


def audit(args):
    command = ["docker", "compose", "-p", args.project]
    for path in args.compose_file or ["docker-compose.yml"]:
        command.extend(["-f", path])
    command.extend(["--profile", "full"])

    def compose(*parts):
        subprocess.run([*command, *parts], check=True)

    api = args.api.rstrip("/") + "/api"
    tracking = args.mlflow.rstrip("/")
    status = request(api + "/health")
    assert status["profile"] == ("demo" if args.portfolio else "full") and status["database"] == "connected"
    assert b"ModelForge AI" in request(args.frontend.rstrip("/") + "/workspace/evaluation")
    assert request(args.frontend.rstrip("/") + "/api/health") == status

    guest = request(api + "/auth/guest", "POST")
    headers = {"Authorization": "Bearer " + guest["token"]}

    def app(path, method="GET", body=None):
        return request(api + path, method, body, headers)

    samples = app("/datasets")
    assert len([item for item in samples if item["demo"]]) == 4
    demo = next(item for item in app("/experiments") if item["demo"] and item["algorithm"] == "logistic")
    assert app(f"/experiments/{demo['id']}/predict", "POST", {"features": IRIS})["rows"][0]["prediction"] == "setosa"
    print("NGINX deep link, healthy PostgreSQL API, and build-time trained demo prediction verified", flush=True)
    if not args.portfolio:
        account = request(api + "/auth/register", "POST", {
            "email": f"audit-{token_hex(6)}@example.invalid", "password": token_hex(24),
        })
        reference = next(iter(IRIS))
        explanation = request(api + f"/experiments/{demo['id']}/shap?" + urlencode({"feature": reference}),
                              headers={"Authorization": "Bearer " + account["token"]}, timeout=120)
        assert explanation["samples"] > 0
        assert abs(explanation["waterfall"][-1]["end"] - explanation["prediction"]) < 1e-5
        print("Numeric SHAP contributions sum to the predicted output", flush=True)

    dataset = app("/datasets/samples/iris", "POST")
    config = {"dataset_version_id": dataset["version_id"], "target": "target", "algorithm": "logistic", "smote": True}

    def poll_job(job_id):
        job = app("/jobs/" + job_id)
        return job if job["status"] in {"completed", "failed", "cancelled"} else None

    def start_job(value):
        job = app("/jobs", "POST", value)
        assert job["status"] == "queued"
        return job["id"]

    job_id = start_job(config)
    completed = wait_until(lambda: poll_job(job_id), "training completion")
    assert completed["status"] == "completed" and completed["progress"] == 100 and completed["logs"]
    exp_id = completed["experiment_id"]
    experiment = app(f"/experiments/{exp_id}")
    assert len(experiment["detail"]["probability_curves"]) == 3
    artifact = app(f"/experiments/{exp_id}/artifact")
    artifact_checksum = hashlib.sha256(artifact).hexdigest()
    registered = app("/models", "POST", {"name": "Infrastructure smoke test", "experiment_id": exp_id})
    worker = "Portfolio in-process worker" if args.portfolio else "Redis worker"
    print(f"{worker} trained a SMOTE classifier and saved status, metrics, and model bytes in PostgreSQL", flush=True)

    def verify_app_persistence():
        wait_until(lambda: request(api + "/health")["database"] == "connected", "PostgreSQL and API restart",
                   timeout=240 if args.portfolio else 90)
        assert any(item["id"] == dataset["id"] for item in app("/datasets"))
        assert any(item["id"] == registered["id"] for item in app("/models"))
        assert hashlib.sha256(app(f"/experiments/{exp_id}/artifact")).hexdigest() == artifact_checksum
        batch = app(f"/experiments/{exp_id}/batch", "POST", {"rows": [IRIS, IRIS]})
        assert batch["count"] == 2 and all(row["prediction"] == "setosa" for row in batch["rows"])

    if args.portfolio:
        # Restart the API while retaining the database volume and the existing guest session.
        compose("restart", "backend", "frontend")
        verify_app_persistence()
        print("Portfolio inference and saved records survived an API restart", flush=True)
        return

    def tracked():
        response = request(tracking + "/api/2.0/mlflow/experiments/get-by-name?" + urlencode({
            "experiment_name": "ModelForge AI",
        }))
        experiment_number = response["experiment"]["experiment_id"]
        found = request(tracking + "/api/2.0/mlflow/runs/search", "POST", {
            "experiment_ids": [experiment_number], "filter": f"tags.modelforge_experiment = '{exp_id}'",
        })
        return next(iter(found.get("runs", [])), None)

    run = wait_until(tracked, "the networked MLflow run")
    uri = run["info"]["artifact_uri"]
    scheme = "mlflow-artifacts:/"
    assert uri.startswith(scheme)
    artifact_url = tracking + "/api/2.0/mlflow-artifacts/artifacts/" + uri[len(scheme):] + "/pipeline.joblib"

    def tracked_artifact():
        contents = request(artifact_url)
        return hashlib.sha256(contents).hexdigest() == artifact_checksum

    wait_until(tracked_artifact, "MLflow model artifact")
    training_log = artifact_url.rsplit("/", 1)[0] + "/training.log"
    assert b"Model artifact and evaluation saved." in request(training_log)
    print("MLflow HTTP tracking and byte-identical artifact verified", flush=True)

    invalid_id = start_job({**config, "params": {"C": -1.0}})
    failed = wait_until(lambda: poll_job(invalid_id), "worker failure")
    assert failed["status"] == "failed" and failed["error"] and failed["experiment_id"] is None

    compose("stop", "worker")
    try:
        cancelled_id = start_job(config)
        assert app("/jobs/" + cancelled_id)["status"] == "queued"
        assert app(f"/jobs/{cancelled_id}/cancel", "POST")["cancel_requested"]
    finally:
        compose("start", "worker")
    cancelled = wait_until(lambda: poll_job(cancelled_id), "queued cancellation")
    assert cancelled["status"] == "cancelled" and cancelled["experiment_id"] is None
    print("Invalid job and cancellation across worker stop/start verified", flush=True)

    compose("restart", "db", "redis", "mlflow", "backend", "worker", "frontend")
    verify_app_persistence()
    wait_until(tracked_artifact, "MLflow artifact after restart")
    print("Dataset, experiment, registry, predictions, and MLflow artifact survived service restarts", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="Explicit name of the disposable test project.")
    parser.add_argument("--compose-file", action="append")
    parser.add_argument("--portfolio", action="store_true", help="Exercise the three-service CPU-only demo profile.")
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--frontend", default="http://127.0.0.1:5173")
    parser.add_argument("--mlflow", default="http://127.0.0.1:5000")
    audit(parser.parse_args())
