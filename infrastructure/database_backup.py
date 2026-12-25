"""Back up Compose PostgreSQL and optionally verify restoration to a new database."""

import argparse
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--compose-file", action="append", default=[])
    parser.add_argument("--verify-restore", action="store_true")
    args = parser.parse_args()
    compose = ["docker", "compose", "-p", args.project]
    for name in args.compose_file or ["docker-compose.yml"]:
        compose.extend(["-f", name])
    command = compose + ["exec", "-T", "db"]
    root = Path(__file__).resolve().parents[1]
    backup_dir = root / "data" / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    filename = backup_dir / (datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8] + ".dump")
    with filename.open("xb") as output:
        subprocess.run(command + ["pg_dump", "-U", "modelforge", "-Fc", "modelforge"], stdout=output, check=True)
    subprocess.run(command + ["pg_restore", "--list"], input=filename.read_bytes(), capture_output=True, check=True)
    result = {"backup": str(filename.relative_to(root)), "bytes": filename.stat().st_size}
    if args.verify_restore:
        # Always use a fresh name. This command never restores over a live database.
        restore_name = "mf_restore_" + uuid4().hex[:16]
        subprocess.run(command + ["createdb", "-U", "modelforge", restore_name], check=True)
        subprocess.run(command + ["pg_restore", "-U", "modelforge", "--no-owner", "--exit-on-error", "-d", restore_name],
                       input=filename.read_bytes(), capture_output=True, check=True)
        query = "SELECT (SELECT count(*) FROM datasets), (SELECT count(*) FROM experiments), " \
                "(SELECT coalesce(sum(octet_length(artifact)),0) FROM experiments), " \
                "(SELECT version_num FROM alembic_version);"
        def counts(database):
            return subprocess.check_output(command + ["psql", "-U", "modelforge", "-d", database, "-Atc", query],
                                           text=True).strip()
        original, restored = counts("modelforge"), counts(restore_name)
        if original != restored:
            raise RuntimeError("Restored counts differ. Retry on a database with writes paused.")
        result.update({"restored_database": restore_name, "verified_counts_and_artifact_bytes": restored})
    print(json.dumps(result))


if __name__ == "__main__":
    main()
