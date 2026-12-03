import hashlib
import re
from collections import defaultdict, deque
from datetime import timedelta
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

from argon2 import PasswordHasher
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .models import SessionToken, Workspace, utcnow

bearer = HTTPBearer(auto_error=False)
passwords = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
email_pattern = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
DEMO_ID = "00000000000000000000000000000001"
_limits: dict[tuple, deque[tuple[float, int]]] = defaultdict(deque)
_limit_lock = Lock()


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def grant(db, workspace):
    token = token_urlsafe(32)
    days = 1 if workspace.user_id is None else 14
    db.add(SessionToken(workspace_id=workspace.id, digest=digest(token), expires_at=utcnow() + timedelta(days=days)))
    db.commit()
    return {"token": token, "id": workspace.id, "name": workspace.name, "guest": workspace.user_id is None}


def rate_limit(key, requests: int, seconds=60, *, weight=1):
    now = monotonic()
    with _limit_lock:
        if len(_limits) >= 4096:
            for item, timestamps in list(_limits.items()):
                if not timestamps or now - timestamps[-1][0] >= 3600:
                    _limits.pop(item, None)
            if len(_limits) >= 4096 and key not in _limits:
                raise HTTPException(429, "Rate limit exceeded. Try again later.")
        events = _limits[key]
        while events and now - events[0][0] >= seconds:
            events.popleft()
        if sum(value for _, value in events) + weight > requests:
            raise HTTPException(429, "Rate limit exceeded. Try again later.", headers={"Retry-After": str(seconds)})
        events.append((now, weight))


def client_key(request: Request, name: str):
    return (name, request.client.host if request.client else "unknown")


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


def workspace(token: SessionToken = Depends(session_token), db: Session = Depends(get_db)) -> Workspace:
    return db.get(Workspace, token.workspace_id)
