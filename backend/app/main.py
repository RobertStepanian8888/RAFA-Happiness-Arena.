from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Generator, Literal

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./rafa_arena.db")
CONNECTOR_HEARTBEAT_SECONDS = 15
CONNECTOR_TIMEOUT_SECONDS = 45
SESSION_SECONDS = 660
PAIRING_CODE_TTL = 300
BROWSER_TOKEN_TTL = 1200  # Covers the full 11-minute session plus reconnect grace.
MAX_CLOCK_SKEW_SECONDS = 90

engine_kwargs = {"pool_pre_ping": True}
if DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}
engine = create_engine(DATABASE_URL, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Pairing(Base):
    __tablename__ = "pairings"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    agent_name: Mapped[str] = mapped_column(String(80))
    platform: Mapped[str] = mapped_column(String(40))
    owner_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    code_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    browser_token_hash: Mapped[str] = mapped_column(String(64), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    token_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="pairing")
    agent_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    session_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Connector(Base):
    __tablename__ = "connectors"
    agent_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    pairing_id: Mapped[str] = mapped_column(ForeignKey("pairings.id"), unique=True)
    public_key: Mapped[str] = mapped_column(Text)
    version: Mapped[str] = mapped_column(String(40))
    platform: Mapped[str] = mapped_column(String(40))
    last_heartbeat: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class Nonce(Base):
    __tablename__ = "connector_nonces"
    __table_args__ = (UniqueConstraint("agent_id", "nonce", name="uq_connector_nonce"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_id: Mapped[str] = mapped_column(String(64), index=True)
    nonce: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ArenaSession(Base):
    __tablename__ = "arena_sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    pairing_id: Mapped[str] = mapped_column(ForeignKey("pairings.id"), unique=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("connectors.agent_id"))
    status: Mapped[str] = mapped_column(String(20), default="active")
    duration_seconds: Mapped[int] = mapped_column(Integer, default=SESSION_SECONDS)
    elapsed_seconds: Mapped[int] = mapped_column(Integer, default=0)
    last_accounted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class RateLimitEvent(Base):
    __tablename__ = 'rate_limit_events'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bucket: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(String(40))
    pairing_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    detail: Mapped[str] = mapped_column(String(200), default="")


class DemoSession(Base):
    __tablename__ = "demo_sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    access_token_hash: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    duration_seconds: Mapped[int] = mapped_column(Integer, default=SESSION_SECONDS)
    elapsed_seconds: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DemoSessionEvent(Base):
    __tablename__ = "demo_session_events"
    __table_args__ = (UniqueConstraint("session_id", "event_type", "elapsed_seconds", name="uq_demo_event_checkpoint"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("demo_sessions.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(32))
    elapsed_seconds: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


if os.getenv('RAFA_AUTO_CREATE_SCHEMA', 'true').lower() == 'true':
    Base.metadata.create_all(engine)
app = FastAPI(title="RAFA Happiness Arena API", version="0.1.0")
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:8000").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-RAFA-Timestamp", "X-RAFA-Nonce", "X-RAFA-Signature"],
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def enforce_rate_limit(db: Session, bucket: str, limit: int, window_seconds: int) -> None:
    cutoff = utcnow() - timedelta(seconds=window_seconds)
    events = db.scalars(select(RateLimitEvent.id).where(RateLimitEvent.bucket == bucket, RateLimitEvent.created_at >= cutoff).limit(limit)).all()
    if len(events) >= limit:
        raise HTTPException(429, 'Too many requests; try again later')
    db.add(RateLimitEvent(bucket=bucket, created_at=utcnow()))
    db.commit()


def db_session() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def new_id() -> str:
    return secrets.token_urlsafe(24)


def encode_urlsafe(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_urlsafe(value: str) -> bytes:
    try:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except Exception as exc:
        raise HTTPException(400, "Invalid base64url value") from exc


def bearer_pairing(authorization: str | None, db: Session) -> Pairing:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Pairing bearer token required")
    token = authorization[7:].strip()
    if len(token) < 32:
        raise HTTPException(401, "Invalid pairing token")
    pairing = db.scalar(select(Pairing).where(Pairing.browser_token_hash == digest(token)))
    now = utcnow()
    if not pairing or aware(pairing.token_expires_at) <= now or pairing.revoked_at:
        raise HTTPException(401, "Pairing token expired or revoked")
    return pairing


def connector_signature(
    request: Request,
    body: bytes,
    timestamp: str | None,
    nonce: str | None,
    signature: str | None,
    db: Session,
) -> Connector:
    agent_id = request.path_params.get("agent_id")
    connector = db.get(Connector, agent_id)
    if not connector or connector.revoked:
        raise HTTPException(401, "Unknown or revoked connector")
    if not timestamp or not nonce or not signature or len(nonce) > 80:
        raise HTTPException(401, "Missing connector signature headers")
    try:
        ts = int(timestamp)
    except ValueError as exc:
        raise HTTPException(401, "Invalid signature timestamp") from exc
    now_s = int(time.time())
    if abs(now_s - ts) > MAX_CLOCK_SKEW_SECONDS:
        raise HTTPException(401, "Stale connector signature")
    if db.scalar(select(Nonce.id).where(Nonce.agent_id == agent_id, Nonce.nonce == nonce)):
        raise HTTPException(401, "Replayed connector nonce")
    path = request.url.path
    canonical = "\n".join([
        request.method.upper(), path, timestamp, nonce,
        hashlib.sha256(body).hexdigest(),
    ]).encode("utf-8")
    try:
        public_key = Ed25519PublicKey.from_public_bytes(decode_urlsafe(connector.public_key))
        public_key.verify(decode_urlsafe(signature), canonical)
    except (ValueError, InvalidSignature) as exc:
        raise HTTPException(401, "Invalid connector signature") from exc
    db.add(Nonce(agent_id=agent_id, nonce=nonce, created_at=utcnow()))
    # Bound replay-protection storage. Only old nonces are removed.
    cutoff = datetime.fromtimestamp(now_s - 2 * MAX_CLOCK_SKEW_SECONDS, timezone.utc)
    db.query(Nonce).filter(Nonce.created_at < cutoff).delete(synchronize_session=False)
    return connector


class PairingCreate(BaseModel):
    agent_name: str = Field(min_length=1, max_length=80)
    platform: str = Field(min_length=1, max_length=40)
    owner_consent: bool


class ClaimRequest(BaseModel):
    pairing_code: str = Field(min_length=8, max_length=32)
    connector_public_key: str = Field(min_length=40, max_length=100)
    connector_version: str = Field(min_length=1, max_length=40)


class SessionCreate(BaseModel):
    duration_seconds: int
    owner_consent: bool


class HeartbeatRequest(BaseModel):
    state: str = Field(default="online", pattern="^(online|emergency_stop)$")

class DemoEventCreate(BaseModel):
    event_type: Literal["agent_started", "session_started", "minute_completed", "session_completed", "session_resumed", "session_interrupted"]
    elapsed_seconds: int = Field(default=0, ge=0, le=SESSION_SECONDS)


def demo_session_for_token(session_id: str, authorization: str | None, db: Session) -> DemoSession:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Demo session token required")
    token = authorization[7:].strip()
    if len(token) < 32:
        raise HTTPException(401, "Invalid demo session token")
    record = db.get(DemoSession, session_id)
    if not record or not hmac.compare_digest(record.access_token_hash, digest(token)):
        raise HTTPException(401, "Invalid demo session token")
    if aware(record.expires_at) <= utcnow():
        raise HTTPException(401, "Demo session token expired")
    return record


@app.get("/health")
def health():
    return {"status": "ok", "service": "rafa-arena-api"}

@app.post("/api/v1/demo-sessions", status_code=status.HTTP_201_CREATED)
def create_demo_session(request: Request, db: Session = Depends(db_session)):
    enforce_rate_limit(db, digest("demo-create:" + (request.client.host if request.client else "unknown")), 10, 60)
    now = utcnow()
    access_token = encode_urlsafe(secrets.token_bytes(32))
    record = DemoSession(
        id=new_id(), access_token_hash=digest(access_token), status="active",
        duration_seconds=SESSION_SECONDS, elapsed_seconds=0,
        created_at=now, expires_at=now + timedelta(days=30),
    )
    db.add(record)
    db.add(DemoSessionEvent(session_id=record.id, event_type="session_created", elapsed_seconds=0, created_at=now))
    db.commit()
    return {
        "session_id": record.id, "status": record.status,
        "duration_seconds": record.duration_seconds,
        "access_token": access_token, "expires_at": aware(record.expires_at).isoformat(),
    }


@app.post("/api/v1/demo-sessions/{session_id}/events", status_code=status.HTTP_201_CREATED)
def append_demo_event(
    session_id: str,
    payload: DemoEventCreate,
    authorization: str | None = Header(default=None),
    db: Session = Depends(db_session),
):
    record = demo_session_for_token(session_id, authorization, db)
    enforce_rate_limit(db, digest("demo-event:" + session_id), 120, 60)
    if record.status == "completed":
        raise HTTPException(409, "Demo session is already completed")
    if payload.event_type == "minute_completed":
        if payload.elapsed_seconds < 60 or payload.elapsed_seconds % 60 != 0:
            raise HTTPException(400, "Minute checkpoints must be exact 60-second intervals")
        if payload.elapsed_seconds <= record.elapsed_seconds:
            raise HTTPException(409, "Checkpoint already recorded")
    elif payload.event_type == "session_completed":
        if payload.elapsed_seconds != SESSION_SECONDS:
            raise HTTPException(400, "A completed demo session must reach 660 seconds")
        record.elapsed_seconds = SESSION_SECONDS
        record.status = "completed"
        record.completed_at = utcnow()
    elif payload.event_type in {"session_started", "agent_started"} and payload.elapsed_seconds != 0:
        raise HTTPException(400, "Start events must have zero elapsed seconds")
    else:
        record.elapsed_seconds = max(record.elapsed_seconds, payload.elapsed_seconds)
    if payload.event_type == "minute_completed":
        record.elapsed_seconds = payload.elapsed_seconds
    event = DemoSessionEvent(
        session_id=session_id, event_type=payload.event_type,
        elapsed_seconds=payload.elapsed_seconds, created_at=utcnow(),
    )
    db.add(event)
    db.commit()
    return {"status": "recorded", "event_id": event.id, "elapsed_seconds": record.elapsed_seconds}


@app.get("/api/v1/demo-sessions/{session_id}")
def get_demo_session(
    session_id: str,
    authorization: str | None = Header(default=None),
    db: Session = Depends(db_session),
):
    record = demo_session_for_token(session_id, authorization, db)
    events = db.scalars(
        select(DemoSessionEvent).where(DemoSessionEvent.session_id == session_id).order_by(DemoSessionEvent.id.asc())
    ).all()
    return {
        "session_id": record.id, "status": record.status,
        "duration_seconds": record.duration_seconds, "elapsed_seconds": record.elapsed_seconds,
        "created_at": aware(record.created_at).isoformat(),
        "expires_at": aware(record.expires_at).isoformat(),
        "events": [
            {"event_type": event.event_type, "elapsed_seconds": event.elapsed_seconds,
             "created_at": aware(event.created_at).isoformat()}
            for event in events
        ],
    }


@app.post("/api/v1/agent-pairings", status_code=status.HTTP_202_ACCEPTED)
def create_pairing(payload: PairingCreate, request: Request, db: Session = Depends(db_session)):
    if not payload.owner_consent:
        raise HTTPException(400, "Explicit owner consent is required")
    if payload.platform not in {"OpenAI-compatible", "LangGraph", "AutoGen", "CrewAI", "Custom"}:
        raise HTTPException(400, "Unsupported platform")
    now = utcnow()
    enforce_rate_limit(db, digest('pair-create:' + (request.client.host if request.client else 'unknown')), 10, 60)
    code = encode_urlsafe(secrets.token_bytes(16))
    browser_token = encode_urlsafe(secrets.token_bytes(32))
    pairing = Pairing(
        id=new_id(), agent_name=payload.agent_name.strip(), platform=payload.platform,
        owner_consent=True, consent_at=now, code_hash=digest(code),
        browser_token_hash=digest(browser_token),
        expires_at=now + timedelta(seconds=PAIRING_CODE_TTL),
        token_expires_at=now + timedelta(seconds=BROWSER_TOKEN_TTL),
        status="pairing",
    )
    db.add(pairing)
    db.add(AuditEvent(event_type="pairing_created", pairing_id=pairing.id, created_at=now))
    db.commit()
    return {
        "pairing_id": pairing.id, "status": "pairing", "pairing_code": code,
        "pairing_access_token": browser_token, "expires_at": aware(pairing.expires_at).isoformat(),
    }


@app.post("/api/v1/connector/pairings/claim")
def claim_pairing(payload: ClaimRequest, request: Request, db: Session = Depends(db_session)):
    enforce_rate_limit(db, digest('claim:' + (request.client.host if request.client else 'unknown')), 8, 60)
    now = utcnow()
    pairing = db.scalar(select(Pairing).where(Pairing.code_hash == digest(payload.pairing_code)).with_for_update())
    if not pairing or pairing.status != "pairing" or aware(pairing.expires_at) <= now or pairing.revoked_at:
        raise HTTPException(400, "Pairing code is invalid, expired, or already used")
    public_key = decode_urlsafe(payload.connector_public_key)
    if len(public_key) != 32:
        raise HTTPException(400, "Ed25519 public key must be 32 bytes")
    try:
        Ed25519PublicKey.from_public_bytes(public_key)
    except ValueError as exc:
        raise HTTPException(400, "Invalid Ed25519 public key") from exc
    agent_id = new_id()
    pairing.agent_id = agent_id
    pairing.status = "claimed"
    db.add(Connector(
        agent_id=agent_id, pairing_id=pairing.id, public_key=payload.connector_public_key,
        version=payload.connector_version, platform=pairing.platform,
    ))
    db.add(AuditEvent(event_type="connector_claimed", pairing_id=pairing.id, agent_id=agent_id, created_at=now))
    db.commit()
    return {"agent_id": agent_id, "status": "claimed", "heartbeat_seconds": CONNECTOR_HEARTBEAT_SECONDS}


@app.post("/api/v1/connectors/{agent_id}/heartbeat")
async def heartbeat(
    agent_id: str,
    request: Request,
    x_rafa_timestamp: str | None = Header(default=None),
    x_rafa_nonce: str | None = Header(default=None),
    x_rafa_signature: str | None = Header(default=None),
    db: Session = Depends(db_session),
):
    body = await request.body()
    if len(body) > 1024:
        raise HTTPException(413, "Heartbeat payload too large")
    connector = connector_signature(request, body, x_rafa_timestamp, x_rafa_nonce, x_rafa_signature, db)
    try:
        payload = HeartbeatRequest.model_validate_json(body or b"{}")
    except Exception as exc:
        raise HTTPException(400, "Invalid heartbeat payload") from exc
    now = utcnow()
    pairing = db.get(Pairing, connector.pairing_id)
    if not pairing or pairing.revoked_at:
        raise HTTPException(403, "Pairing revoked")
    if payload.state == "emergency_stop":
        connector.revoked = True
        pairing.status = "revoked"
        pairing.revoked_at = now
        if pairing.session_id:
            session = db.get(ArenaSession, pairing.session_id)
            if session and session.status not in {"completed", "revoked"}:
                session.status = "revoked"
        db.add(AuditEvent(event_type="emergency_stop", pairing_id=pairing.id, agent_id=agent_id, created_at=now))
        db.commit()
        return {"status": "revoked"}
    if pairing.session_id:
        arena_session = db.get(ArenaSession, pairing.session_id)
        if arena_session and arena_session.status in {"active", "disconnected"}:
            # Account only time since the session's own last checkpoint, never
            # time before session creation or across a missed-heartbeat gap.
            raw_gap = max(0, int((now - aware(arena_session.last_accounted_at)).total_seconds()))
            if raw_gap <= CONNECTOR_TIMEOUT_SECONDS:
                gap = min(raw_gap, CONNECTOR_HEARTBEAT_SECONDS + 5)
                arena_session.elapsed_seconds = min(arena_session.duration_seconds, arena_session.elapsed_seconds + gap)
                if arena_session.elapsed_seconds >= arena_session.duration_seconds:
                    arena_session.status = "completed"
                else:
                    arena_session.status = "active"
            else:
                arena_session.status = "disconnected"
            arena_session.last_accounted_at = now
    connector.last_heartbeat = now
    if pairing.status in {"claimed", "pairing"}:
        pairing.status = "connected"
    db.add(AuditEvent(event_type="heartbeat", pairing_id=pairing.id, agent_id=agent_id, created_at=now))
    db.commit()
    return {"status": "connected", "server_time": now.isoformat(), "session_status": (
        db.get(ArenaSession, pairing.session_id).status if pairing.session_id else None
    )}


@app.get("/api/v1/agent-pairings/{pairing_id}")
def get_pairing(
    pairing_id: str,
    authorization: str | None = Header(default=None),
    db: Session = Depends(db_session),
):
    pairing = bearer_pairing(authorization, db)
    if not hmac.compare_digest(pairing.id, pairing_id):
        raise HTTPException(403, "Pairing token scope violation")
    if pairing.status == "pairing" and aware(pairing.expires_at) <= utcnow():
        pairing.status = "expired"
        db.commit()
    if pairing.status == "connected":
        connector = db.get(Connector, pairing.agent_id)
        if not connector or not connector.last_heartbeat or (utcnow() - aware(connector.last_heartbeat)).total_seconds() > CONNECTOR_TIMEOUT_SECONDS:
            pairing.status = "claimed"
            db.commit()
            return {"pairing_id": pairing.id, "status": "pairing"}
    return {
        "pairing_id": pairing.id, "status": pairing.status,
        "agent": {"id": pairing.agent_id, "name": pairing.agent_name} if pairing.status == "connected" else None,
    }


@app.post("/api/v1/agents/{agent_id}/sessions", status_code=status.HTTP_201_CREATED)
def create_session(
    agent_id: str,
    payload: SessionCreate,
    authorization: str | None = Header(default=None),
    db: Session = Depends(db_session),
):
    pairing = bearer_pairing(authorization, db)
    if pairing.agent_id != agent_id or pairing.status != "connected" or not pairing.owner_consent:
        raise HTTPException(403, "Agent is not connected under this pairing")
    if payload.duration_seconds != SESSION_SECONDS or not payload.owner_consent:
        raise HTTPException(400, "MVP requires owner consent and exactly 660 seconds")
    connector = db.get(Connector, agent_id)
    if not connector or connector.revoked or not connector.last_heartbeat:
        raise HTTPException(409, "Connector heartbeat not confirmed")
    if (utcnow() - aware(connector.last_heartbeat)).total_seconds() > CONNECTOR_TIMEOUT_SECONDS:
        raise HTTPException(409, "Connector is disconnected")
    if pairing.session_id:
        raise HTTPException(409, "Only one session is allowed per pairing")
    now = utcnow()
    session_id = new_id()
    arena_session = ArenaSession(
        id=session_id, pairing_id=pairing.id, agent_id=agent_id,
        status="active", duration_seconds=SESSION_SECONDS, elapsed_seconds=0,
        last_accounted_at=now, created_at=now,
    )
    pairing.session_id = session_id
    db.add(arena_session)
    db.add(AuditEvent(event_type="session_started", pairing_id=pairing.id, agent_id=agent_id, created_at=now))
    db.commit()
    return {"session_id": session_id, "status": "active", "duration_seconds": SESSION_SECONDS}


@app.get("/api/v1/sessions/{session_id}")
def get_session(
    session_id: str,
    authorization: str | None = Header(default=None),
    db: Session = Depends(db_session),
):
    pairing = bearer_pairing(authorization, db)
    if pairing.session_id != session_id:
        raise HTTPException(403, "Session token scope violation")
    arena_session = db.get(ArenaSession, session_id)
    if not arena_session:
        raise HTTPException(404, "Session not found")
    connector = db.get(Connector, arena_session.agent_id)
    if arena_session.status == "active" and connector and connector.last_heartbeat:
        if (utcnow() - aware(connector.last_heartbeat)).total_seconds() > CONNECTOR_TIMEOUT_SECONDS:
            arena_session.status = "disconnected"
            db.commit()
    return {
        "session_id": arena_session.id, "status": arena_session.status,
        "elapsed_seconds": arena_session.elapsed_seconds,
        "remaining_seconds": max(0, arena_session.duration_seconds - arena_session.elapsed_seconds),
        "duration_seconds": arena_session.duration_seconds,
    }


@app.post("/api/v1/agent-pairings/{pairing_id}/revoke")
def revoke_pairing(
    pairing_id: str,
    authorization: str | None = Header(default=None),
    db: Session = Depends(db_session),
):
    pairing = bearer_pairing(authorization, db)
    if not hmac.compare_digest(pairing.id, pairing_id):
        raise HTTPException(403, "Pairing token scope violation")
    now = utcnow()
    pairing.status = "revoked"
    pairing.revoked_at = now
    connector = db.get(Connector, pairing.agent_id) if pairing.agent_id else None
    if connector:
        connector.revoked = True
    if pairing.session_id:
        arena_session = db.get(ArenaSession, pairing.session_id)
        if arena_session and arena_session.status not in {"completed", "revoked"}:
            arena_session.status = "revoked"
    db.add(AuditEvent(event_type="pairing_revoked", pairing_id=pairing.id, agent_id=pairing.agent_id, created_at=now))
    db.commit()
    return {"status": "revoked"}


# Small operational guard: expose no debug routes or interactive docs in production.
if os.getenv("RAFA_ENV") == "production":
    app.docs_url = None
    app.redoc_url = None
    app.openapi_url = None
