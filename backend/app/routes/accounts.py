from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import (
    client_identity, client_key, digest, email_pattern, grant, owner_workspace,
    passwords, rate_limit, role_for, session_token, workspace,
)
from ..config import settings
from ..db import get_db
from ..models import Job, SessionToken, User, Workspace
from ..schemas import Credentials, EraseWorkspace, NameInput
from ..retention import erase_workspaces

router = APIRouter(prefix="/auth", tags=["Accounts"])


@router.post("/guest", status_code=201)
def guest(request: Request, db: Session = Depends(get_db)):
    if not settings().allow_guest:
        raise HTTPException(403, "Guest access is disabled.")
    rate_limit(("service-auth", "guest"), 300, 300)
    rate_limit(client_key(request, "guest"), 12, 3600)
    space = Workspace(name="Guest Workspace")
    db.add(space)
    db.flush()
    return grant(db, space)


@router.post("/register", status_code=201)
def register(body: Credentials, request: Request, db: Session = Depends(get_db)):
    rate_limit(("service-auth", "account"), 300, 300)
    rate_limit(client_key(request, "account"), 10, 300)
    email = body.email.strip().lower()
    if not email_pattern.fullmatch(email):
        raise HTTPException(422, "Enter a valid email address.")
    user = User(email=email, password_hash=passwords.hash(body.password))
    db.add(user)
    try:
        db.flush()
        space = Workspace(user_id=user.id, name="Personal Workspace")
        db.add(space)
        db.flush()
        return grant(db, space)
    except IntegrityError as exc:
        raise HTTPException(409, "An account already uses this email.") from exc


@router.post("/login")
def login(body: Credentials, request: Request, db: Session = Depends(get_db)):
    rate_limit(("service-auth", "account"), 300, 300)
    rate_limit(client_key(request, "account"), 10, 300)
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    try:
        if user is None:
            passwords.hash(body.password)
            raise VerifyMismatchError()
        passwords.verify(user.password_hash, body.password)
    except VerifyMismatchError as exc:
        raise HTTPException(401, "Email or password is incorrect.") from exc
    if passwords.check_needs_rehash(user.password_hash):
        user.password_hash = passwords.hash(body.password)
    return grant(db, db.scalar(select(Workspace).where(Workspace.user_id == user.id)))


@router.get("/me")
def me(space: Workspace = Depends(workspace), token: SessionToken = Depends(session_token), db: Session = Depends(get_db)):
    user = db.get(User, token.actor_id) if token.actor_id else None
    return {"id": space.id, "name": space.name, "guest": user is None, "email": user.email if user else None,
            "role": role_for(db, space, token.actor_id), "actor_id": token.actor_id,
            "require_approval": space.require_approval}


@router.get("/client-identity")
def identity(request: Request, space: Workspace = Depends(owner_workspace)):
    from ipaddress import ip_address, ip_network

    address, source = client_identity(request)
    peer = ip_address(request.client.host)
    network = str(ip_network(f"{peer}/24" if peer.version == 4 else f"{peer}/64", strict=False)) if peer.is_private else None
    return {"fingerprint": digest(address), "source": source, "private_proxy_network": network}


@router.patch("/workspace")
def rename(body: NameInput, space: Workspace = Depends(owner_workspace), db: Session = Depends(get_db)):
    if not body.name.strip():
        raise HTTPException(422, "Choose a non-empty workspace name.")
    space.name = body.name.strip()
    db.commit()
    return {"name": space.name}


@router.delete("/session", status_code=204)
def logout(token: SessionToken = Depends(session_token), db: Session = Depends(get_db)):
    db.delete(token)
    db.commit()


@router.delete("/workspace", status_code=204)
def erase(body: EraseWorkspace, space: Workspace = Depends(owner_workspace), db: Session = Depends(get_db)):
    rate_limit(("erase", space.id), 5, 300)
    if body.confirmation != space.name:
        raise HTTPException(422, "Type the workspace name to confirm permanent deletion.")
    user = db.get(User, space.user_id) if space.user_id else None
    if user is not None:
        try:
            passwords.verify(user.password_hash, body.password or "")
        except VerifyMismatchError as exc:
            raise HTTPException(401, "Confirm your current password to delete the account.") from exc
    if db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(7730161)"))
    if db.scalar(select(Job.id).where(Job.workspace_id == space.id, Job.status.in_(["queued", "running"])).limit(1)):
        raise HTTPException(409, "Cancel active jobs and wait for them to finish before deleting this workspace.")
    erase_workspaces(db, [space.id])
    if user is not None:
        db.delete(user)
    db.commit()
