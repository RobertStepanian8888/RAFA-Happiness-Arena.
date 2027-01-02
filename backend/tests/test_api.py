import base64
import hashlib
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_rafa_arena.db")
os.environ.setdefault("RAFA_AUTO_CREATE_SCHEMA", "true")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import delete

from app.main import (
    app, Base, engine, SessionLocal, Pairing, Connector, Nonce,
    ArenaSession, AuditEvent, RateLimitEvent, DemoSession, DemoSessionEvent,
)

client = TestClient(app)


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def clean_db():
    with SessionLocal() as db:
        for model in (DemoSessionEvent, DemoSession, Nonce, ArenaSession, Connector, AuditEvent, RateLimitEvent, Pairing):
            db.execute(delete(model))
        db.commit()


def make_pairing():
    response = client.post("/api/v1/agent-pairings", json={
        "agent_name": "Test Agent", "platform": "Custom", "owner_consent": True,
    })
    assert response.status_code == 202, response.text
    return response.json()


def signed_heartbeat(agent_id: str, private_key: Ed25519PrivateKey, nonce: str):
    body = b'{"state":"online"}'
    timestamp = str(int(time.time()))
    path = f"/api/v1/connectors/{agent_id}/heartbeat"
    canonical = "\n".join([
        "POST", path, timestamp, nonce, hashlib.sha256(body).hexdigest(),
    ]).encode()
    signature = b64(private_key.sign(canonical))
    return client.post(path, content=body, headers={
        "Content-Type": "application/json",
        "X-RAFA-Timestamp": timestamp,
        "X-RAFA-Nonce": nonce,
        "X-RAFA-Signature": signature,
    })


def setup_connected_agent():
    pairing = make_pairing()
    private_key = Ed25519PrivateKey.generate()
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    claim = client.post("/api/v1/connector/pairings/claim", json={
        "pairing_code": pairing["pairing_code"],
        "connector_public_key": b64(public_bytes),
        "connector_version": "test",
        "platform": "Custom",
    })
    assert claim.status_code == 200, claim.text
    agent_id = claim.json()["agent_id"]
    assert client.get(
        f"/api/v1/agent-pairings/{pairing['pairing_id']}",
        headers={"Authorization": f"Bearer {pairing['pairing_access_token']}"},
    ).json()["status"] == "claimed"
    heartbeat = signed_heartbeat(agent_id, private_key, "first-nonce")
    assert heartbeat.status_code == 200, heartbeat.text
    return pairing, agent_id, private_key


def setup_function():
    clean_db()


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_pairing_requires_explicit_owner_consent():
    response = client.post("/api/v1/agent-pairings", json={
        "agent_name": "No Consent", "platform": "Custom", "owner_consent": False,
    })
    assert response.status_code == 400


def test_claim_requires_single_use_code_and_authenticated_heartbeat():
    pairing, agent_id, private_key = setup_connected_agent()
    status_response = client.get(
        f"/api/v1/agent-pairings/{pairing['pairing_id']}",
        headers={"Authorization": f"Bearer {pairing['pairing_access_token']}"},
    )
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "connected"
    replay = client.post("/api/v1/connector/pairings/claim", json={
        "pairing_code": pairing["pairing_code"],
        "connector_public_key": b64(private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )),
        "connector_version": "test",
        "platform": "Custom",
    })
    assert replay.status_code == 400


def test_signed_heartbeat_replay_is_rejected():
    pairing, agent_id, private_key = setup_connected_agent()
    replay = signed_heartbeat(agent_id, private_key, "first-nonce")
    assert replay.status_code == 401


def test_session_requires_pairing_scope_and_reports_server_time():
    pairing, agent_id, private_key = setup_connected_agent()
    auth = {"Authorization": f"Bearer {pairing['pairing_access_token']}"}
    response = client.post(f"/api/v1/agents/{agent_id}/sessions", headers=auth, json={
        "duration_seconds": 660, "owner_consent": True,
    })
    assert response.status_code == 201, response.text
    session_id = response.json()["session_id"]
    progress = client.get(f"/api/v1/sessions/{session_id}", headers=auth)
    assert progress.status_code == 200
    assert progress.json()["duration_seconds"] == 660
    assert progress.json()["elapsed_seconds"] == 0
    assert progress.json()["remaining_seconds"] == 660
    forbidden = client.get(f"/api/v1/sessions/{session_id}", headers={
        "Authorization": "Bearer " + b64(os.urandom(32)),
    })
    assert forbidden.status_code == 401


def test_session_duration_cannot_be_changed():
    pairing, agent_id, private_key = setup_connected_agent()
    response = client.post(
        f"/api/v1/agents/{agent_id}/sessions",
        headers={"Authorization": f"Bearer {pairing['pairing_access_token']}"},
        json={"duration_seconds": 30, "owner_consent": True},
    )
    assert response.status_code == 400



def test_virtual_demo_journal_persists_events_and_requires_scoped_token():
    created = client.post("/api/v1/demo-sessions")
    assert created.status_code == 201, created.text
    data = created.json()
    assert data["duration_seconds"] == 660
    session_id = data["session_id"]
    auth = {"Authorization": f"Bearer {data['access_token']}"}

    started = client.post(
        f"/api/v1/demo-sessions/{session_id}/events",
        headers=auth,
        json={"event_type": "agent_started", "elapsed_seconds": 0},
    )
    assert started.status_code == 201, started.text
    minute = client.post(
        f"/api/v1/demo-sessions/{session_id}/events",
        headers=auth,
        json={"event_type": "minute_completed", "elapsed_seconds": 60},
    )
    assert minute.status_code == 201, minute.text

    history = client.get(f"/api/v1/demo-sessions/{session_id}", headers=auth)
    assert history.status_code == 200, history.text
    assert history.json()["elapsed_seconds"] == 60
    assert [event["event_type"] for event in history.json()["events"]] == [
        "session_created", "agent_started", "minute_completed",
    ]

    forbidden = client.get(
        f"/api/v1/demo-sessions/{session_id}",
        headers={"Authorization": "Bearer " + b64(os.urandom(32))},
    )
    assert forbidden.status_code == 401


def test_virtual_demo_journal_enforces_660_second_completion():
    created = client.post("/api/v1/demo-sessions")
    data = created.json()
    session_id = data["session_id"]
    auth = {"Authorization": f"Bearer {data['access_token']}"}

    early = client.post(
        f"/api/v1/demo-sessions/{session_id}/events",
        headers=auth,
        json={"event_type": "session_completed", "elapsed_seconds": 659},
    )
    assert early.status_code == 400

    completed = client.post(
        f"/api/v1/demo-sessions/{session_id}/events",
        headers=auth,
        json={"event_type": "session_completed", "elapsed_seconds": 660},
    )
    assert completed.status_code == 201
    history = client.get(f"/api/v1/demo-sessions/{session_id}", headers=auth)
    assert history.json()["status"] == "completed"
    assert history.json()["elapsed_seconds"] == 660

    after_completion = client.post(
        f"/api/v1/demo-sessions/{session_id}/events",
        headers=auth,
        json={"event_type": "session_resumed", "elapsed_seconds": 660},
    )
    assert after_completion.status_code == 409
