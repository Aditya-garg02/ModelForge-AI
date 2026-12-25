from datetime import datetime, timedelta
from io import BytesIO
from itertools import count
from uuid import uuid4

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import select
from starlette.requests import Request

from backend.app.auth import client_identity
from backend.app.config import settings
from backend.app.db import Base, SessionLocal, engine
from backend.app.main import app
from backend.app.models import Experiment, Job, MonitorSchedule, Prediction, Workspace, utcnow
from backend.app.operations import run_due
from backend.app.pdf_report import report_pdf
from backend.app.schemas import TrainingConfig
from backend.app.services import run_job
from datasets.catalog import sample
from ml_engine.data import load_frame
from ml_engine.training import train


test_clients = count(1)


@pytest.fixture
def client():
    Base.metadata.create_all(engine)
    # Independent scenarios have independent clients. Requests inside the same
    # scenario still share the real database-backed address quota.
    with TestClient(app, client=(f"192.0.2.{next(test_clients)}", 50000)) as value:
        yield value


def account(client):
    response = client.post('/api/auth/register', json={
        'email': uuid4().hex+'@example.test', 'password': 'completion-fixture-password-123'})
    assert response.status_code == 201, response.text
    return response.json(), {'Authorization': 'Bearer '+response.json()['token']}


def fitted_version(client, headers, *, binary=False):
    raw = sample('iris')[-1]
    if binary:
        frame = pd.read_csv(BytesIO(raw))
        raw = frame[frame.target != 'virginica'].to_csv(index=False).encode()
    upload = client.post('/api/datasets', headers=headers, files={'file': ('iris.csv', raw, 'text/csv')})
    assert upload.status_code == 201, upload.text
    owner = client.get('/api/auth/me', headers=headers).json()['id']
    config = TrainingConfig(dataset_version_id=upload.json()['version_id'], target='target', algorithm='logistic')
    with SessionLocal.begin() as db:
        row = Job(workspace_id=owner, dataset_version_id=config.dataset_version_id, config=config.model_dump())
        db.add(row)
        db.flush()
        identifier = row.id
    run_job(identifier, mirror_tracking=False)
    with SessionLocal() as db:
        exp = db.scalar(select(Experiment).where(Experiment.job_id == identifier))
        assert exp is not None
        exp_id = exp.id
    model = client.post('/api/models', headers=headers, json={'name':'Reviewed model', 'experiment_id':exp_id})
    assert model.status_code == 201, model.text
    return model.json(), exp_id


def test_independent_review_roles_scope_and_revocation(client):
    owner, auth = account(client)
    reviewer, reviewer_auth = account(client)
    stranger, stranger_auth = account(client)
    reviewer_email = client.get('/api/auth/me', headers=reviewer_auth).json()['email']
    invitation = client.post('/api/collaboration/invitations', headers=auth,
                             json={'email':reviewer_email, 'role':'reviewer'}).json()
    assert client.post('/api/collaboration/invitations/accept', headers=stranger_auth,
                       json={'token':invitation['code']}).status_code == 404
    accepted = client.post('/api/collaboration/invitations/accept', headers=reviewer_auth,
                           json={'token':invitation['code']})
    assert accepted.status_code == 200
    assert client.post('/api/collaboration/invitations/accept', headers=reviewer_auth,
                       json={'token':invitation['code']}).status_code == 404
    switched = client.post('/api/collaboration/switch/'+owner['id'], headers=reviewer_auth).json()
    review_auth = {'Authorization':'Bearer '+switched['token']}
    assert client.get('/api/auth/me', headers=review_auth).json()['role'] == 'reviewer'
    assert client.post('/api/datasets', headers=review_auth,
                       files={'file':('x.csv',sample('iris')[-1],'text/csv')}).status_code == 403
    assert client.patch('/api/auth/workspace',headers=review_auth,json={'name':'Stolen'}).status_code == 403
    assert client.post('/api/collaboration/switch/'+owner['id'],headers=stranger_auth).status_code == 403
    model, _ = fitted_version(client, auth)
    version = model['versions'][0]['id']
    assert client.patch('/api/collaboration/policy',headers=auth,json={'require_approval':True}).status_code == 200
    assert client.put('/api/deployments/'+version,headers=auth).status_code == 409
    requested = client.post('/api/collaboration/reviews',headers=auth,json={'version_id':version}).json()
    endpoint = '/api/collaboration/reviews/'+requested['id']+'/decision'
    assert client.post(endpoint,headers=auth,json={'decision':'approved'}).status_code == 403
    assert client.post(endpoint,headers=stranger_auth,json={'decision':'approved'}).status_code == 404
    assert client.post(endpoint,headers=review_auth,json={'decision':'approved','comment':'Reviewed held-out evidence.'}).status_code == 200
    assert client.put('/api/deployments/'+version,headers=auth).status_code == 200
    member_id = next(row['id'] for row in client.get('/api/collaboration/members',headers=auth).json()
                     if row['email'] == reviewer_email)
    assert client.delete('/api/collaboration/members/'+member_id,headers=auth).status_code == 204
    assert client.get('/api/models',headers=review_auth).status_code == 401
    card = client.get('/api/models/'+model['id']+'/card',headers=auth).json()
    assert card['versions'][0]['configuration']['seed'] == 42
    assert client.get('/api/models/'+model['id']+'/card',headers=stranger_auth).status_code == 404


def test_serving_threshold_is_applied_and_bound_to_approval(client):
    _, auth = account(client)
    model, _ = fitted_version(client, auth, binary=True)
    version = model['versions'][0]['id']
    deployment = client.put('/api/deployments/'+version, headers=auth, json={'threshold':0.01})
    assert deployment.status_code == 200
    key = client.post('/api/keys',headers=auth,json={'name':'Threshold fixture'}).json()['key']
    features = {'sepal length (cm)':5.1,'sepal width (cm)':3.5,'petal length (cm)':1.4,'petal width (cm)':0.2}
    result = client.post('/api/inference/'+deployment.json()['id']+'/predict',headers={'X-API-Key':key},
                         json={'features':features}).json()['rows'][0]
    probabilities = result['probabilities']
    expected = 'versicolor' if probabilities['versicolor'] >= 0.01 else 'setosa'
    assert result['prediction'] == expected
    multi, _ = fitted_version(client,auth)
    assert client.put('/api/deployments/'+multi['versions'][0]['id'],headers=auth,json={'threshold':0.4}).status_code == 422


def test_calibration_selector_comparison_and_artifact_roundtrip():
    frame = load_frame('iris.csv', sample('iris')[-1], 500, 20)
    config = TrainingConfig(dataset_version_id='test', target='target', algorithm='logistic', calibration='sigmoid',
                            compare_selectors=['none','kbest'], time_budget=180)
    model, result = train(frame,config)
    assert result['calibration'] == 'sigmoid' and result['calibration_rows'] == 24
    assert {row['selector'] for row in result['leaderboard']} == {'none','kbest'}
    assert 0 <= result['detail']['confidence_interval']['low'] <= result['detail']['confidence_interval']['high'] <= 1
    buffer = BytesIO()
    joblib.dump(model,buffer)
    buffer.seek(0)
    restored = joblib.load(buffer)
    assert np.allclose(model.predict_proba(frame.head()), restored.predict_proba(frame.head()))
    assert sum(model[-1].calibrated_classifiers_[0].estimator.estimator[-1].n_iter_) > 0


def test_pdf_is_parseable_paginated_and_literal_safe():
    payload = report_pdf('Report ) /OpenAction ( unsafe', [('Data', 'Evidence (literal) \\ '+('long line\n'*100))],
                         [{'feature':'x ) (', 'importance':-0.3}])
    parsed = PdfReader(BytesIO(payload), strict=True)
    assert len(parsed.pages) >= 2
    assert parsed.trailer['/Root'].get('/OpenAction') is None
    text = '\n'.join(page.extract_text() for page in parsed.pages)
    assert 'Evidence (literal)' in text and 'Permutation importance' in text


def test_proxy_identity_ignores_untrusted_and_spoofed_headers(monkeypatch):
    config = settings()
    monkeypatch.setattr(config,'trusted_client_header','cf-connecting-ip')
    monkeypatch.setattr(config,'trusted_proxy_cidrs','10.0.0.0/8')
    def probe(peer, headers):
        return client_identity(Request({'type':'http','client':(peer,1000),'headers':headers}))
    assert probe('8.8.8.8',[(b'cf-connecting-ip',b'1.1.1.1')]) == ('8.8.8.8','socket')
    assert probe('10.1.2.3',[(b'x-forwarded-for',b'1.1.1.1')]) == ('10.1.2.3','socket')
    assert probe('10.1.2.3',[(b'cf-connecting-ip',b'1.1.1.1')]) == ('1.1.1.1','trusted-edge-header')
    assert probe('10.1.2.3',[(b'cf-connecting-ip',b'not-an-ip')]) == ('10.1.2.3','socket')


def test_real_experiment_report_downloads_include_timestamp_and_charts(client):
    _, owner = account(client)
    _, exp = fitted_version(client, owner, binary=True)
    path = f"/api/experiments/{exp}/report/"
    response = client.get(path + "json", headers=owner)
    assert response.status_code == 200
    payload = response.json()
    assert datetime.fromisoformat(payload["experiment"]["created_at"])
    assert payload["experiment"]["id"] == exp and payload["configuration"]["algorithm"] == "logistic"
    assert payload["charts"][0]["points"]
    assert "<svg" in client.get(path + "html", headers=owner).text
    assert "accuracy" in client.get(path + "csv", headers=owner).text
    assert PdfReader(BytesIO(client.get(path + "pdf", headers=owner).content), strict=True).pages


def test_identity_diagnostics_are_private_and_workspace_scoped(client):
    _, owner = account(client)
    _, other = account(client)
    path = "/api/auth/client-identity"
    result = client.get(path, headers=owner).json()
    assert set(result) == {"fingerprint", "source"} and result["source"] == "socket"
    assert client.get(path, headers=owner | {"X-Forwarded-For": "192.0.2.30"}).json() == result
    assert client.get(path, headers=other).json()["fingerprint"] != result["fingerprint"]


def test_disabled_historical_model_cannot_be_activated_or_approved(client):
    _, owner = account(client)
    model, exp_id = fitted_version(client, owner)
    version = model["versions"][0]["id"]
    with SessionLocal.begin() as db:
        db.get(Experiment, exp_id).algorithm = "lightgbm"
    assert client.get("/api/experiments/" + exp_id, headers=owner).status_code == 200
    assert client.put("/api/deployments/" + version, headers=owner).status_code == 422
    assert client.post("/api/collaboration/reviews", headers=owner, json={"version_id": version}).status_code == 422


def test_scheduled_monitoring_delivers_owned_alerts(client):
    account_row, auth = account(client)
    _, exp_id = fitted_version(client,auth)
    created = client.post('/api/operations/schedules',headers=auth,
                          json={'experiment_id':exp_id,'interval_minutes':15,'threshold':0.01})
    assert created.status_code == 201
    with SessionLocal.begin() as db:
        features = {name: 100.0 for name in db.get(Experiment, exp_id).result["schema"]}
        db.add_all(Prediction(workspace_id=account_row['id'], experiment_id=exp_id, latency_ms=1,
                             features=features, result={"prediction":"virginica"}) for _ in range(12))
        db.flush()
        row = db.scalar(select(MonitorSchedule).where(MonitorSchedule.id == created.json()['id']))
        row.next_run = utcnow()-timedelta(minutes=1)
        assert run_due(db,owner=account_row['id']) == 1
        assert row.next_run.replace(tzinfo=utcnow().tzinfo) > utcnow()
        db.flush()
        row.next_run = utcnow()-timedelta(minutes=1)
        assert run_due(db,owner=account_row['id']) == 1
    messages = client.get('/api/operations/notifications',headers=auth).json()
    assert sum(item['subject'] == 'Dataset drift detected' for item in messages) == 1
    assert messages[0]['details']['alerts']
    with SessionLocal.begin() as db:
        for prediction in db.scalars(select(Prediction).where(Prediction.workspace_id == account_row['id'])):
            prediction.latency_ms = 1500
        db.scalar(select(MonitorSchedule).where(MonitorSchedule.id == created.json()['id'])).next_run = utcnow()
        db.flush()
        assert run_due(db,owner=account_row['id']) == 1
    updated = client.get('/api/operations/notifications',headers=auth).json()
    assert "Serving latency" in updated[0]["details"]["alerts"]
    _, other = account(client)
    assert client.post('/api/operations/notifications/'+messages[0]['id']+'/read',headers=other).status_code == 404
    assert client.post('/api/operations/notifications/'+messages[0]['id']+'/read',headers=auth).status_code == 200
    with SessionLocal() as db:
        assert db.get(Workspace,account_row['id']) is not None
