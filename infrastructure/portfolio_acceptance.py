"""Exercise actual isolated training, inference and cancellation on a loopback Portfolio API."""

import argparse
import json
from time import monotonic, sleep
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

from compose_smoke import IRIS, request, wait_until


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:18000")
    args = parser.parse_args()
    if urlsplit(args.api).hostname not in {"localhost", "127.0.0.1"}:
        parser.error("This resource probe is restricted to loopback.")
    api = args.api.rstrip("/") + "/api"
    wait_until(lambda: request(api + "/health"), "Portfolio startup", timeout=150)
    session = request(api + "/auth/guest", "POST")
    headers = {"Authorization": "Bearer " + session["token"]}
    sample = next(row for row in request(api + "/datasets", headers=headers) if row["source"] == "iris")
    raw = request(api + "/datasets/versions/" + sample["version_id"] + "/download", headers=headers)
    boundary = "mf-" + uuid4().hex
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="Iris.csv"\r\n'
            'Content-Type: text/csv\r\n\r\n').encode() + raw + f"\r\n--{boundary}--\r\n".encode()
    with urlopen(Request(api + "/datasets", data=body, method="POST",
                         headers={**headers, "Content-Type": "multipart/form-data; boundary=" + boundary}), timeout=30) as response:
        version = json.load(response)["version_id"]
    config = {"dataset_version_id": version, "target": "target", "algorithm": "logistic", "time_budget": 60}
    started = monotonic()
    job = request(api + "/jobs", "POST", config, headers)
    def completed():
        status = request(api + "/jobs/" + job["id"], headers=headers)
        if status["status"] in {"failed", "cancelled"}:
            raise RuntimeError(json.dumps(status))
        return status if status["status"] == "completed" else None
    result = wait_until(completed, "isolated Portfolio training", timeout=150)
    exp = request(api + "/experiments/" + result["experiment_id"], headers=headers)
    prediction = request(api + "/experiments/" + exp["id"] + "/predict", "POST", {"features": IRIS}, headers)
    assert prediction["rows"][0]["prediction"] == "setosa"
    pending = request(api + "/jobs", "POST", config | {"algorithm": "random_forest",
                      "params": {"n_estimators":100,"max_depth":20}}, headers)
    request(api + "/jobs/" + pending["id"] + "/cancel", "POST", headers=headers)
    end = monotonic() + 30
    while monotonic() < end:
        cancelled = request(api + "/jobs/" + pending["id"], headers=headers)
        if cancelled["status"] == "cancelled":
            break
        sleep(.2)
    assert cancelled["status"] == "cancelled", cancelled
    print(json.dumps({"real_training_completed": True, "accuracy": exp["metrics"]["accuracy"],
                      "prediction": "setosa", "cancelled": True,
                      "elapsed_seconds": round(monotonic() - started, 2)}))


if __name__ == "__main__":
    main()
