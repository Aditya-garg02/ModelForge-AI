"""Fixed, bounded maintenance authenticated by this repository's GitHub Actions OIDC."""

import os
import subprocess
import tempfile
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import boto3
import jwt
from botocore.config import Config
from fastapi import APIRouter, Header, HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.engine import make_url

from .auth import rate_limit
from .config import settings
from .db import SessionLocal
from .models import DatasetVersion, Experiment, Job
from .operations import run_due
from .retention import retain

router = APIRouter(tags=["Operator maintenance"])
ISSUER = "https://token.actions.githubusercontent.com"
AUDIENCE = "modelforge-maintenance"


@lru_cache(maxsize=1)
def oidc_keys():
    return jwt.PyJWKClient(ISSUER + "/.well-known/jwks", cache_jwk_set=True, lifespan=3600, timeout=5)


def verify_operator(token):
    config = settings()
    if not config.maintenance_enabled:
        raise HTTPException(404, "Maintenance is not enabled.")
    try:
        if len(token) > 16000:
            raise ValueError("Token length")
        key = oidc_keys().get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["RS256"], audience=AUDIENCE, issuer=ISSUER,
                            options={"require": ["exp", "iat", "nbf", "iss", "aud", "sub", "jti"]}, leeway=5)
        # GitHub's immutable subject includes both IDs. Match the configured
        # repository exactly, even if another account later claims its name.
        owner, repository = config.maintenance_repository.split("/")
        subject = (f"repo:{owner}@{config.maintenance_owner_id}/{repository}@{config.maintenance_repository_id}"
                   ":ref:refs/heads/main")
        expected = {
            "repository": config.maintenance_repository, "repository_id": config.maintenance_repository_id,
            "repository_owner_id": config.maintenance_owner_id, "ref": "refs/heads/main", "sub": subject,
            "workflow_ref": f"{config.maintenance_repository}/.github/workflows/maintenance.yml@refs/heads/main",
        }
        if any(claims.get(key) != value for key, value in expected.items()):
            raise ValueError("Workflow identity")
        if claims.get("event_name") not in {"schedule", "workflow_dispatch"}:
            raise ValueError("Workflow event")
        rate_limit(("maintenance-token", claims["jti"]), 1, 3600)
    except HTTPException:
        raise
    except (jwt.PyJWTError, ValueError, TypeError) as error:
        raise HTTPException(401, "A valid main-branch maintenance workflow identity is required.") from error


def storage():
    # Server-controlled AWS-standard configuration. No caller-supplied endpoints or object names.
    return boto3.client("s3", config=Config(signature_version="s3v4", connect_timeout=5, read_timeout=20,
                         retries={"max_attempts": 2}, s3={"addressing_style": "path"}))


def backup_database():
    config = settings()
    if not config.backup_bucket or not config.backup_public_key:
        return {"status": "not-configured"}
    url = make_url(config.database_url)
    if url.get_backend_name() != "postgresql":
        return {"status": "postgresql-required"}
    bucket, client = config.backup_bucket, storage()
    today = datetime.now(UTC).date()
    key = f"daily/{today.isoformat()}.dump.age"
    existing = client.list_objects_v2(Bucket=bucket, Prefix=key, MaxKeys=1).get("Contents", [])
    if any(item["Key"] == key for item in existing):
        return {"status": "already-backed-up", "object": key}
    env = {**os.environ, "PGPASSWORD": url.password or "", "PGHOST": url.host or "",
           "PGPORT": str(url.port or 5432), "PGUSER": url.username or "", "PGDATABASE": url.database or "",
           "PGSSLMODE": str(url.query.get("sslmode", "require" if config.require_postgres_tls else "prefer")),
           "PGCONNECT_TIMEOUT": "10"}
    with tempfile.TemporaryDirectory(prefix="mf-backup-") as folder:
        target = Path(folder) / "backup.age"
        # Stream directly into age: plaintext backups are never written to disk.
        dump = subprocess.Popen(["pg_dump", "-Fc", "--no-owner", "--no-acl"], stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, env=env)
        encrypt = subprocess.Popen(["age", "-r", config.backup_public_key, "-o", str(target)],
                                   stdin=dump.stdout, stderr=subprocess.DEVNULL)
        dump.stdout.close()
        try:
            deadline = datetime.now(UTC) + timedelta(seconds=90)
            while encrypt.poll() is None:
                if datetime.now(UTC) >= deadline or (target.exists() and target.stat().st_size > 32 * 1024 * 1024):
                    raise RuntimeError("Backup exceeded its 90-second / 32-MiB budget.")
                try:
                    encrypt.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    pass
            if dump.wait(timeout=5) != 0 or encrypt.returncode != 0:
                raise RuntimeError("The encrypted database backup failed.")
            size = target.stat().st_size
            if size > 32 * 1024 * 1024:
                raise RuntimeError("Backup exceeded the storage budget.")
            with target.open("rb") as source:
                client.put_object(Bucket=bucket, Key=key, Body=source, ContentType="application/octet-stream")
        finally:
            for process in (dump, encrypt):
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
    # Exact application-owned prefix, bounded listing and at most seven daily backups (224 MiB).
    for item in client.list_objects_v2(Bucket=bucket, Prefix="daily/", MaxKeys=100).get("Contents", []):
        try:
            date = datetime.strptime(item["Key"], "daily/%Y-%m-%d.dump.age").date()
        except ValueError:
            continue
        if date < today - timedelta(days=6):
            client.delete_object(Bucket=bucket, Key=item["Key"])
    return {"status": "saved", "object": key, "bytes": size, "encryption": "age"}


@router.post("/maintenance")
def maintenance(authorization: str = Header(default="")):
    rate_limit("maintenance-admission", 60, 60)
    verify_operator(authorization.removeprefix("Bearer "))
    with SessionLocal.begin() as db:
        if db.bind.dialect.name == "postgresql" and not db.scalar(text("SELECT pg_try_advisory_xact_lock(7730165)")):
            raise HTTPException(409, "Maintenance is already running.")
        if db.scalar(select(Job.id).where(Job.status.in_(["queued", "running"])).limit(1)):
            raise HTTPException(409, "Retry maintenance after active training finishes.")
        cleaned = retain(db, apply=True)
        monitored = run_due(db, limit=4)
        stored = db.scalar(select(func.coalesce(func.sum(func.length(DatasetVersion.data)), 0))) + db.scalar(
            select(func.coalesce(func.sum(func.length(Experiment.artifact)), 0)))
        storage_status = {"bytes": stored, "limit_bytes": settings().max_total_storage_mb * 1024 * 1024}
        storage_status["warning"] = stored >= storage_status["limit_bytes"] * 0.8
        try:
            backup = backup_database()
        except Exception as error:
            raise HTTPException(503, "Encrypted backup failed; inspect provider storage and retry.") from error
    return {"retention": cleaned, "monitoring_schedules": monitored, "storage": storage_status, "backup": backup}
