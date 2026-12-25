import hashlib
import re
from datetime import timedelta
from secrets import token_urlsafe
from time import time

from argon2 import PasswordHasher
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import SessionLocal, get_db
from .models import Membership, RateBucket, SessionToken, Workspace, utcnow

bearer = HTTPBearer(auto_error=False)
passwords = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
email_pattern = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
DEMO_ID = "00000000000000000000000000000001"


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def grant(db, workspace, actor_id=None):
    token = token_urlsafe(32)
    days = 1 if workspace.user_id is None else 14
    db.add(SessionToken(workspace_id=workspace.id, actor_id=actor_id or workspace.user_id,
                        digest=digest(token), expires_at=utcnow() + timedelta(days=days)))
    db.commit()
    return {"token": token, "id": workspace.id, "name": workspace.name, "guest": workspace.user_id is None}


def rate_limit(key, requests: int, seconds=60, *, weight=1):
    """Atomically reserve a weighted fixed-window quota in the shared datastore."""
    from sqlalchemy.dialects.postgresql import insert as postgres_insert
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert

    if weight < 1 or requests < 1 or seconds < 1:
        raise ValueError("Rate limit values must be positive.")
    now = int(time())
    window = now // seconds
    expires = (window + 1) * seconds
    identifier = digest(repr((key, seconds)))
    accepted = None
    if weight <= requests:
        with SessionLocal.begin() as db:
            insert = postgres_insert if db.bind.dialect.name == "postgresql" else sqlite_insert
            statement = insert(RateBucket).values(digest=identifier, window=window, used=weight, expires=expires)
            statement = statement.on_conflict_do_update(
                index_elements=[RateBucket.digest, RateBucket.window],
                set_={"used": RateBucket.used + weight},
                where=RateBucket.used + weight <= requests,
            ).returning(RateBucket.used)
            accepted = db.scalar(statement)
    if accepted is None:
        raise HTTPException(429, "Rate limit exceeded. Try again later.", headers={"Retry-After": str(expires - now)})


def client_key(request: Request, name: str):
    return (name, client_identity(request)[0])


def client_identity(request):
    from ipaddress import ip_address, ip_network
    from .config import settings

    peer = request.client.host if request.client else "unknown"
    config = settings()
    if config.trusted_client_header != "none":
        try:
            trusted = any(ip_address(peer) in ip_network(item.strip(), strict=False)
                          for item in config.trusted_proxy_cidrs.split(",") if item.strip())
            if trusted:
                value = request.headers.get(config.trusted_client_header, "")
                return str(ip_address(value)), "trusted-edge-header"
        except ValueError:
            pass
    return peer, "socket"


def session_token(
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> SessionToken:
    token = None
    if credentials and len(credentials.credentials) <= 256:
        token = db.scalar(select(SessionToken).where(
            SessionToken.digest == digest(credentials.credentials), SessionToken.expires_at > utcnow()
        ))
    if token is None:
        raise HTTPException(401, "Sign in or start a guest workspace.")
    return token


def role_for(db, space, actor_id):
    if space.user_id == actor_id and actor_id is not None:
        return "owner"
    if actor_id is None and space.user_id is None:
        return "owner"
    member = db.scalar(select(Membership).where(Membership.workspace_id == space.id, Membership.user_id == actor_id))
    if member is None:
        raise HTTPException(403, "Workspace access has been revoked.")
    return member.role


def readable_workspace(token: SessionToken = Depends(session_token), db: Session = Depends(get_db)) -> Workspace:
    space = db.get(Workspace, token.workspace_id)
    if space is None:
        raise HTTPException(401, "Workspace is unavailable.")
    role_for(db, space, token.actor_id)
    return space


def workspace(request: Request, token: SessionToken = Depends(session_token), db: Session = Depends(get_db)) -> Workspace:
    space = readable_workspace(token, db)
    if request.method not in {"GET", "HEAD", "OPTIONS"} and role_for(db, space, token.actor_id) == "reviewer":
        raise HTTPException(403, "Reviewers can inspect workspace data and decide promotion reviews.")
    return space


def owner_workspace(token: SessionToken = Depends(session_token), db: Session = Depends(get_db)) -> Workspace:
    space = readable_workspace(token, db)
    if role_for(db, space, token.actor_id) != "owner":
        raise HTTPException(403, "Only the workspace owner can change this setting.")
    return space
