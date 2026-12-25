from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException

from backend.app.config import settings
from backend.app.maintenance import AUDIENCE, ISSUER, verify_operator


def test_maintenance_checks_signed_repository_workflow_and_event(monkeypatch):
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(settings(), "maintenance_enabled", True)
    monkeypatch.setattr("backend.app.maintenance.oidc_keys", lambda: SimpleNamespace(
        get_signing_key_from_jwt=lambda _: SimpleNamespace(key=private.public_key())))
    monkeypatch.setattr("backend.app.maintenance.rate_limit", lambda *args, **kwargs: None)
    now = datetime.now(UTC)
    claims = {
        "iss": ISSUER, "aud": AUDIENCE, "repository_owner_id": "261755119",
        "sub": "repo:Aditya-garg02@261755119/ModelForge-AI@1511157104:ref:refs/heads/main",
        "iat": now, "nbf": now, "exp": now + timedelta(minutes=5), "jti": "fixture-token",
        "repository": "Aditya-garg02/ModelForge-AI", "repository_id": "1511157104",
        "ref": "refs/heads/main", "event_name": "workflow_dispatch",
        "workflow_ref": "Aditya-garg02/ModelForge-AI/.github/workflows/maintenance.yml@refs/heads/main",
    }
    verify_operator(jwt.encode(claims, private, algorithm="RS256"))
    for changed in [
        {"repository_owner_id": "0"}, {"sub": "repo:Aditya-garg02/ModelForge-AI:ref:refs/heads/main"},
        {"sub": "repo:Aditya-garg02@0/ModelForge-AI@1511157104:ref:refs/heads/main"},
        {"repository": "other/repo"}, {"repository_id": "0"}, {"ref": "refs/heads/feature"},
        {"event_name": "pull_request"}, {"event_name": "push"}, {"aud": "other"},
        {"iss": "https://untrusted.example"}, {"sub": "repo:other/repo:ref:refs/heads/main"},
        {"workflow_ref": "Aditya-garg02/ModelForge-AI/.github/workflows/other.yml@refs/heads/main"},
        {"exp": now - timedelta(minutes=1)},
    ]:
        with pytest.raises(HTTPException) as denied:
            verify_operator(jwt.encode(claims | changed, private, algorithm="RS256"))
        assert denied.value.status_code == 401
    with pytest.raises(HTTPException):
        verify_operator(jwt.encode(claims, rsa.generate_private_key(public_exponent=65537, key_size=2048), algorithm="RS256"))


def test_maintenance_disabled_by_default(monkeypatch):
    monkeypatch.setattr(settings(), "maintenance_enabled", False)
    with pytest.raises(HTTPException) as denied:
        verify_operator("unused")
    assert denied.value.status_code == 404
