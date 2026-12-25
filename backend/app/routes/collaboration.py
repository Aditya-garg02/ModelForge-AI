from datetime import UTC, timedelta
from secrets import token_urlsafe
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from ..auth import digest, email_pattern, grant, owner_workspace, rate_limit, readable_workspace, role_for, session_token
from ..db import get_db
from ..models import ApiKey, Invitation, Membership, PromotionReview, SessionToken, User, Workspace, utcnow
from ..services import activity
from .models import get_model_version

router = APIRouter(prefix="/collaboration", tags=["Workspace collaboration"])


class InviteInput(BaseModel):
    email: str = Field(max_length=254)
    role: Literal["editor", "reviewer"]


class TokenInput(BaseModel):
    token: str = Field(min_length=16, max_length=128)


class PolicyInput(BaseModel):
    require_approval: bool


class ReviewInput(BaseModel):
    version_id: str = Field(max_length=32)
    threshold: float | None = Field(None, ge=0.01, le=0.99)


class DecisionInput(BaseModel):
    decision: Literal["approved", "rejected"]
    comment: str = Field(default="", max_length=1000)


def signed_actor(token):
    if token.actor_id is None:
        raise HTTPException(403, "Sign in to collaborate with another account.")
    return token.actor_id


@router.get("/workspaces")
def workspaces(token: SessionToken = Depends(session_token), db: Session = Depends(get_db)):
    actor = signed_actor(token)
    rows = db.scalars(select(Workspace).where(or_(Workspace.user_id == actor, Workspace.id.in_(
        select(Membership.workspace_id).where(Membership.user_id == actor)))))
    return [{"id": row.id, "name": row.name, "role": role_for(db, row, actor), "current": row.id == token.workspace_id}
            for row in rows]


@router.post("/switch/{identifier}")
def switch(identifier: str, token: SessionToken = Depends(session_token), db: Session = Depends(get_db)):
    actor = signed_actor(token)
    space = db.get(Workspace, identifier)
    if space is None:
        raise HTTPException(404, "Workspace not found.")
    role_for(db, space, actor)
    db.delete(token)
    return grant(db, space, actor)


@router.get("/members")
def members(space: Workspace = Depends(readable_workspace), db: Session = Depends(get_db)):
    owner = db.get(User, space.user_id) if space.user_id else None
    rows = db.execute(select(Membership, User).join(User).where(Membership.workspace_id == space.id)).all()
    return ([{"id": owner.id, "email": owner.email, "role": "owner"}] if owner else []) + [
        {"id": user.id, "email": user.email, "role": member.role} for member, user in rows]


@router.post("/invitations", status_code=201)
def invite(body: InviteInput, space: Workspace = Depends(owner_workspace),
           token: SessionToken = Depends(session_token), db: Session = Depends(get_db)):
    signed_actor(token)
    rate_limit(("invite", space.id), 10, 3600)
    email = body.email.strip().lower()
    if not email_pattern.fullmatch(email) or email == db.get(User, space.user_id).email:
        raise HTTPException(422, "Enter another collaborator's email address.")
    if db.scalar(select(func.count()).select_from(Membership).where(Membership.workspace_id == space.id)) >= 10:
        raise HTTPException(409, "This workspace has reached its ten-collaborator limit.")
    secret = token_urlsafe(32)
    row = Invitation(workspace_id=space.id, email=email, role=body.role, digest=digest(secret),
                     expires_at=utcnow() + timedelta(days=7))
    db.add(row)
    activity(db, space.id, "collaboration.invited", email + " · " + body.role)
    db.commit()
    return {"id": row.id, "code": secret, "expires_at": row.expires_at,
            "delivery": "Share this one-use code with the named collaborator through a trusted channel."}


@router.post("/invitations/accept")
def accept(body: TokenInput, token: SessionToken = Depends(session_token), db: Session = Depends(get_db)):
    actor = signed_actor(token)
    rate_limit(("invite-accept", actor), 10, 300)
    row = db.scalar(select(Invitation).where(Invitation.digest == digest(body.token)).with_for_update())
    user = db.get(User, actor)
    if row is None or row.accepted or row.expires_at.replace(tzinfo=UTC) <= utcnow() or row.email != user.email:
        raise HTTPException(404, "Invitation is unavailable for this account.")
    if db.scalar(select(Membership.id).where(Membership.workspace_id == row.workspace_id, Membership.user_id == actor)):
        raise HTTPException(409, "This account already belongs to that workspace.")
    db.scalar(select(Workspace).where(Workspace.id == row.workspace_id).with_for_update())
    if db.scalar(select(func.count()).select_from(Membership).where(Membership.workspace_id == row.workspace_id)) >= 10:
        raise HTTPException(409, "This workspace has reached its ten-collaborator limit.")
    row.accepted = True
    db.add(Membership(workspace_id=row.workspace_id, user_id=actor, role=row.role))
    activity(db, row.workspace_id, "collaboration.joined", user.email + " · " + row.role)
    db.commit()
    return {"workspace_id": row.workspace_id, "role": row.role}


@router.delete("/members/{identifier}", status_code=204)
def revoke(identifier: str, space: Workspace = Depends(owner_workspace), db: Session = Depends(get_db)):
    member = db.scalar(select(Membership).where(Membership.workspace_id == space.id, Membership.user_id == identifier))
    if member is None:
        raise HTTPException(404, "Collaborator not found.")
    db.execute(delete(ApiKey).where(ApiKey.workspace_id == space.id, ApiKey.actor_id == identifier))
    db.execute(delete(SessionToken).where(SessionToken.workspace_id == space.id, SessionToken.actor_id == identifier))
    db.delete(member)
    activity(db, space.id, "collaboration.revoked", identifier)
    db.commit()


@router.patch("/policy")
def policy(body: PolicyInput, space: Workspace = Depends(owner_workspace),
           token: SessionToken = Depends(session_token), db: Session = Depends(get_db)):
    signed_actor(token)
    space.require_approval = body.require_approval
    activity(db, space.id, "promotion.policy_changed", "Independent approval " + str(body.require_approval))
    db.commit()
    return {"require_approval": space.require_approval}


@router.get("/policy")
def read_policy(space: Workspace = Depends(readable_workspace)):
    return {"require_approval": space.require_approval}


@router.get("/reviews")
def reviews(space: Workspace = Depends(readable_workspace), db: Session = Depends(get_db)):
    rows = db.scalars(select(PromotionReview).where(PromotionReview.workspace_id == space.id)
                      .order_by(PromotionReview.created_at.desc()).limit(100))
    return [{"id": row.id, "version_id": row.version_id, "requester_id": row.requester_id,
             "reviewer_id": row.reviewer_id, "decision": row.decision, "comment": row.comment,
             "threshold": row.threshold, "created_at": row.created_at} for row in rows]


@router.post("/reviews", status_code=201)
def request_review(body: ReviewInput, space: Workspace = Depends(readable_workspace),
                   token: SessionToken = Depends(session_token), db: Session = Depends(get_db)):
    actor = signed_actor(token)
    if role_for(db, space, actor) == "reviewer":
        raise HTTPException(403, "An owner or editor must request promotion.")
    from .models import validate_threshold

    version, _ = get_model_version(db, body.version_id, space.id)
    validate_threshold(db, version, body.threshold)
    rate_limit(("promotion-review", space.id), 10, 3600)
    row = PromotionReview(workspace_id=space.id, version_id=version.id, requester_id=actor, threshold=body.threshold)
    db.add(row)
    activity(db, space.id, "promotion.requested", version.id)
    db.commit()
    return {"id": row.id, "decision": row.decision}


@router.post("/reviews/{identifier}/decision")
def decide(identifier: str, body: DecisionInput, space: Workspace = Depends(readable_workspace),
           token: SessionToken = Depends(session_token), db: Session = Depends(get_db)):
    actor = signed_actor(token)
    if role_for(db, space, actor) not in {"owner", "reviewer"}:
        raise HTTPException(403, "Only owners and reviewers can decide promotion reviews.")
    row = db.scalar(select(PromotionReview).where(PromotionReview.id == identifier,
                    PromotionReview.workspace_id == space.id).with_for_update())
    if row is None:
        raise HTTPException(404, "Review not found.")
    if row.requester_id == actor:
        raise HTTPException(403, "A different account must review this promotion.")
    if row.decision != "pending":
        raise HTTPException(409, "This promotion has already been reviewed.")
    row.decision, row.comment, row.reviewer_id = body.decision, body.comment.strip(), actor
    activity(db, space.id, "promotion." + body.decision, row.version_id)
    db.commit()
    return {"id": row.id, "decision": row.decision}
