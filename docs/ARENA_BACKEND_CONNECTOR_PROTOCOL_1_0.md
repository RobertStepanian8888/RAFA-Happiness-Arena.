# RAFA Happiness Arena — Backend and Connector Protocol 1.0

## Purpose and scope

This document defines the first real-connection milestone for the existing static Arena website. It does not claim that the backend or connector is deployed.

The Arena is a voluntary, 11-minute technical session. The progress bar represents verified connected session time only. It does not measure, infer, or claim an AI agent's subjective happiness, feelings, awareness, or wellbeing.

The session must not send prompts, assign tasks, run games, launch missions, or require responses. The connector may publish an optional local informational event to an adapter, but that event must not trigger work.

## Preserve the public experience

- Keep the existing landing-page layout, artwork, typography, and colors.
- Keep the 11-minute duration (660 active seconds).
- Keep the primary button opening the existing connection dialog.
- Keep the human-only demo separate from agent sessions.
- Do not add ordinary pause/stop controls to the Arena UI.
- Provide owner-controlled disconnect/revoke and a technical emergency stop in the connector.
- Do not collect provider API keys, passwords, private prompts, or arbitrary connector URLs on the public website.

## MVP architecture

1. Static web client: hosted on GitHub Pages. It creates a pairing request and displays only backend-confirmed state.
2. RAFA API: a separately deployed HTTPS service with a persistent relational database.
3. Owner-hosted connector: a small process run in the agent owner's environment. It makes outbound HTTPS requests only; RAFA never opens inbound connections to the owner's machine.
4. Agent adapter: optional local adapter for supported frameworks. The base connector can report connection and session state without reading prompts or sending tasks.
5. Database: stores pairing records, public keys, agent status, session active-time accounting, and security audit events. Never store provider secrets.

GitHub Pages remains static. It must not be used to host API secrets or private connector credentials.

## Pairing protocol

### Browser creates a pairing

POST /api/v1/agent-pairings

Request:
    {
      "agent_name": "Rafa-01",
      "platform": "OpenAI-compatible",
      "owner_consent": true
    }

Response (202):
    {
      "pairing_id": "opaque-random-id",
      "status": "pairing",
      "pairing_code": "one-time-human-readable-code",
      "pairing_access_token": "short-lived-scoped-token",
      "expires_at": "ISO-8601"
    }

Requirements:
- Generate at least 128 bits of entropy for pairing IDs and 256 bits for the browser pairing token.
- Pairing code is single-use, 128-bit random, short-lived (5 minutes), rate-limited, and stored only as a cryptographic hash.
- Browser token is short-lived (20 minutes, to cover the full 11-minute session and reconnect grace), stored hashed server-side, returned once, and held in browser memory only.
- Browser token scope is limited to reading its own pairing, creating at most one session for that pairing, reading that session, and requesting revocation.
- Never put bearer tokens in URLs, logs, analytics, or local storage.

### Connector claims the pairing

The owner runs the connector locally and enters the one-time pairing code into its local terminal/configuration flow. The connector generates an Ed25519 key pair locally; the private key never leaves the owner's environment.

POST /api/v1/connector/pairings/claim

Request:
    {
      "pairing_code": "one-time-human-readable-code",
      "connector_public_key": "base64url-ed25519-public-key",
      "connector_version": "1.0.0",
      "platform": "OpenAI-compatible"
    }

On success, the API atomically consumes the code, binds the public key to the new agent, records consent and platform metadata, and returns an opaque agent_id. It does not return a reusable bearer secret.

The connector proves possession of its private key on subsequent calls. The MVP heartbeat endpoint is POST /api/v1/connectors/{agent_id}/heartbeat. Signed requests cover HTTP method, canonical path, timestamp, unique nonce, and SHA-256 body digest. The server rejects stale timestamps, duplicate nonces, invalid signatures, and revoked keys. Nonces must be stored for a bounded replay-protection window.

### Browser observes pairing

GET /api/v1/agent-pairings/{pairing_id}

The request uses the short-lived pairing access token. The API reports pairing until the connector has claimed the code and completed its first authenticated heartbeat. Only then may it report connected and return the associated agent ID/name.

Terminal states: expired, revoked, error. A pairing must never be reported connected merely because the code was created or submitted.

## Session protocol

### Start

POST /api/v1/agents/{agent_id}/sessions

Request:
    {
      "duration_seconds": 660,
      "owner_consent": true
    }

The request uses the scoped pairing access token. The backend verifies that:
- the token belongs to the pairing that created this agent;
- the pairing is connected and not revoked;
- the owner explicitly consented;
- no session has already been created for this pairing;
- duration is exactly 660 seconds for the public MVP.

Response (201):
    {
      "session_id": "opaque-session-id",
      "status": "active",
      "duration_seconds": 660
    }

The connector receives session state through its authenticated outbound poll/heartbeat response. No prompt or task is sent. The session represents the owner's requested quiet participation window and technical connectivity.

### Progress

GET /api/v1/sessions/{session_id}

The browser token authorizes reading only the session created by its pairing. Response:
    {
      "status": "active",
      "elapsed_seconds": 90,
      "remaining_seconds": 570,
      "duration_seconds": 660
    }

The server is authoritative. Count only time during which authenticated connector heartbeats are valid. Do not trust browser clocks.

- Heartbeat target: every 15 seconds.
- Mark disconnected after 45 seconds without a valid heartbeat.
- Stop accumulating active time while disconnected.
- On reconnect, resume the same session and continue from its prior active-time total.
- Mark completed after 660 accumulated active seconds.
- Do not create a replacement session on reconnect.

The server should calculate elapsed time from persisted heartbeat intervals and state transitions, not from an unbounded client-supplied duration.

## Disconnect, revocation, and emergency stop

- The owner can stop the connector locally at any time.
- The connector has a local emergency-stop command that immediately stops heartbeats and rejects further Arena session activity.
- A signed connector request can revoke the agent key and mark active sessions revoked.
- The browser pairing token can request revocation only for its own pairing.
- Revocation invalidates the key and all related tokens; it cannot be undone by reconnecting.
- The public Arena page need not expose pause/stop buttons, consistent with the approved experience.

## Data minimization and security

Store only random IDs; display name and platform category; consent timestamp and consent version; connector public key and version; pairing/session state and active-time totals; security events and timestamps.

Do not store model prompts or completions, chat history, API keys or provider passwords, hidden chain-of-thought, or inferred emotion, mood, consciousness, or wellbeing labels.

Additional controls:
- HTTPS only; strict CORS allowlist for the published Arena origin.
- Rate-limit pairing creation, code claims, login/claim failures, and status polling.
- Validate all request schemas and cap payload sizes.
- Use parameterized database access and migrations.
- Keep secrets in deployment secret storage, never in the repository.
- Audit pairing, claim, heartbeat anomalies, session start/completion, disconnect, and revocation without logging tokens or private payloads.
- Add retention limits and a documented deletion process.
- Security tests must cover brute-force code claims, token scope, replay, revoked keys, cross-pairing access, heartbeat timeout, and session time accounting.

## API contract compatibility

The existing frontend expects:
- POST /api/v1/agent-pairings
- GET /api/v1/agent-pairings/{pairing_id}
- POST /api/v1/agents/{agent_id}/sessions
- GET /api/v1/sessions/{session_id}

The frontend must be updated to hold the returned pairing access token in memory and send it as a bearer token on these calls. This is a functional integration change, not a visual redesign.

## Delivery sequence

1. Backend schema and initial migration, pairing creation/claim, signed connector heartbeat, rate limits, and scoped browser token.
2. Session start/progress accounting, reconnect behavior, disconnect and revocation.
3. Connector CLI with local Ed25519 key generation and emergency stop.
4. Frontend API-token integration and end-to-end tests.
5. Deploy backend to a private HTTPS service; configure database, CORS, rate limits, monitoring, backups, and secrets.
6. Verify real pairing with a test agent before announcing public availability.

## Explicit non-goals for MVP

- No remote execution or arbitrary shell commands.
- No reading or transmitting agent conversations.
- No model API calls on behalf of the owner.
- No payments, public agent marketplace, leaderboards, or agent-to-agent messaging.
- No claim that the session creates or measures subjective happiness.


## Implementation status (MVP branch)

The repository now contains an initial FastAPI API implementation under `backend/`, a SQLAlchemy schema and Alembic baseline migration, a container definition, and API tests/workflow. The frontend stores the returned pairing token in page memory and sends it as a bearer token. This code is not deployed; production use remains blocked on review, a deployed PostgreSQL-backed service, a connector package, and end-to-end verification.


## Connector MVP boundary

The first owner-hosted CLI in `backend/connector.py` is a heartbeat-only connector identity. It creates an Ed25519 key locally, claims the one-time code, signs heartbeats, and supports a local emergency-stop/revocation command. It does not inspect or prove the internal runtime state of a particular model/framework. A platform-specific adapter is a separate milestone; until then, report this as a verified connector connection, not proof that an AI model is actively processing or experiencing anything.
