"""Restore an age-encrypted dump into a NEW isolated Compose database, never over production."""

import argparse
import json
import subprocess
from pathlib import Path
from uuid import uuid4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--identity", required=True)
    parser.add_argument("--project", required=True)
    parser.add_argument("--image", default="modelforge-pending-portfolio")
    args = parser.parse_args()
    source, identity = Path(args.input).resolve(), Path(args.identity).resolve()
    if not source.is_file() or not identity.is_file():
        parser.error("Supply an existing encrypted dump and its recovery identity.")
    database = "mf_recovery_" + uuid4().hex[:16]
    command = ["docker", "compose", "-p", args.project, "exec", "-T", "db"]
    subprocess.run(command + ["createdb", "-U", "modelforge", database], check=True)
    decrypt = subprocess.Popen([
        "docker", "run", "--rm", "--user", "0:0", "--read-only", "--network", "none", "--entrypoint", "age",
        "-v", str(source) + ":/backup.age:ro", "-v", str(identity) + ":/identity:ro",
        args.image, "--decrypt", "-i", "/identity", "/backup.age",
    ], stdout=subprocess.PIPE)
    try:
        restored = subprocess.run(command + ["pg_restore", "-U", "modelforge", "--no-owner", "--no-acl",
                                             "--exit-on-error", "-d", database],
                                  stdin=decrypt.stdout, capture_output=True, timeout=120)
        decrypt.stdout.close()
        if restored.returncode != 0 or decrypt.wait(timeout=10) != 0:
            raise RuntimeError("Recovery failed; inspect the new isolated database.")
    finally:
        if decrypt.poll() is None:
            decrypt.kill()
            decrypt.wait()
    query = ("SELECT (SELECT count(*) FROM datasets), (SELECT count(*) FROM experiments), "
             "(SELECT coalesce(sum(octet_length(artifact)),0) FROM experiments), "
             "(SELECT version_num FROM alembic_version);")
    evidence = subprocess.check_output(command + ["psql", "-U", "modelforge", "-d", database, "-Atc", query], text=True).strip()
    print(json.dumps({"restored_database": database, "counts_artifact_bytes_revision": evidence}))


if __name__ == "__main__":
    main()
