"""Measure a small isolated local inference workload and assert quota rejection."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from time import perf_counter
from urllib.error import HTTPError
from urllib.parse import urlsplit

from compose_smoke import IRIS, request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:18000")
    args = parser.parse_args()
    if urlsplit(args.api).hostname not in {"localhost", "127.0.0.1"}:
        parser.error("This development probe is restricted to loopback.")
    base = args.api.rstrip("/") + "/api"
    guest = request(base + "/auth/guest", "POST")
    headers = {"Authorization": "Bearer " + guest["token"]}
    exp = next(row for row in request(base + "/experiments", headers=headers)
               if row["demo"] and row["algorithm"] == "logistic")
    endpoint = base + "/experiments/" + exp["id"]

    def prediction(_):
        start = perf_counter()
        result = request(endpoint + "/predict", "POST", {"features": IRIS}, headers)
        assert result["rows"][0]["prediction"] == "setosa"
        return (perf_counter() - start) * 1000

    start = perf_counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        durations = sorted(pool.map(prediction, range(24)))
    elapsed = perf_counter() - start
    for _ in range(2):
        assert request(endpoint + "/batch", "POST", {"rows": [IRIS] * 500}, headers)["count"] == 500
    try:
        request(endpoint + "/batch", "POST", {"rows": [IRIS] * 1000}, headers)
    except HTTPError as error:
        assert error.code == 429
    else:
        raise AssertionError("Weighted row quota did not reject the oversized remaining reservation.")
    print(json.dumps({"requests": 24, "concurrency": 4, "successes": len(durations),
                      "elapsed_seconds": round(elapsed, 3), "median_ms": round(median(durations), 2),
                      "p95_ms": round(durations[int(.95 * (len(durations) - 1))], 2),
                      "batch_rows_succeeded": 1000, "weighted_quota_rejected_next_1000": True}))


if __name__ == "__main__":
    main()
