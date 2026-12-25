"""Temporarily use a dedicated timeout worker, then restore and verify the normal worker."""

import argparse
import json
import subprocess
from time import sleep


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--compose-file", action="append", default=[])
    args = parser.parse_args()
    compose = ["docker", "compose", "-p", args.project]
    for name in args.compose_file or ["docker-compose.yml"]:
        compose.extend(["-f", name])
    compose.extend(["--profile", "full"])
    backend = subprocess.check_output(compose + ["ps", "-q", "backend"], text=True).strip()
    if not backend:
        raise RuntimeError("The isolated API container must be running.")
    worker_name = args.project + "-timeout-worker"
    subprocess.run(["docker", "cp", "infrastructure/worker_recovery.py", backend + ":/tmp/worker_recovery.py"], check=True)
    execute = ["docker", "exec", "-e", "PYTHONPATH=/app", backend, "python", "/tmp/worker_recovery.py"]
    subprocess.run(compose + ["stop", "worker"], check=True)
    probe = None
    started = False
    try:
        subprocess.run(compose + ["run", "-d", "--no-deps", "--name", worker_name, "worker",
                                  "python", "-m", "celery", "-A", "mlops.worker", "worker",
                                  "--concurrency=1", "--loglevel=INFO", "--time-limit=1", "--soft-time-limit=0"],
                       check=True)
        started = True
        sleep(6)
        output = subprocess.check_output(execute, text=True)
        probe = json.loads(output.strip().splitlines()[-1])
    finally:
        if started:
            subprocess.run(["docker", "logs", "--tail", "30", worker_name], check=False)
            subprocess.run(["docker", "stop", worker_name], check=True)
            subprocess.run(["docker", "rm", worker_name], check=True)
        subprocess.run(compose + ["up", "-d", "--wait", "--wait-timeout", "180", "worker"], check=True)
    if probe is None:
        raise RuntimeError("The timeout probe failed. The normal worker has been restored.")
    # Bringing the normal worker back may recreate its API dependency after an image update.
    backend = subprocess.check_output(compose + ["ps", "-q", "backend"], text=True).strip()
    subprocess.run(["docker", "cp", "infrastructure/worker_recovery.py", backend + ":/tmp/worker_recovery.py"], check=True)
    execute = ["docker", "exec", "-e", "PYTHONPATH=/app", backend, "python", "/tmp/worker_recovery.py"]
    output = subprocess.check_output(execute + ["--resume", probe["recovery_job"]], text=True)
    recovery = json.loads(output.strip().splitlines()[-1])
    print(json.dumps({**probe, **recovery}))


if __name__ == "__main__":
    main()
