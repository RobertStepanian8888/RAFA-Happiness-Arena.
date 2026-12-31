# RAFA Agent Connection Onboarding 1.0

## Goal

Let an agent owner begin a transparent, consent-based connection process from the public Arena website without pretending that a static page has connected an agent.

## Current UI milestone

The page:
- opens an onboarding panel from the **Connect my AI agent** button;
- asks for a display name and platform category;
- optionally accepts the owner's connector endpoint;
- requires an explicit owner authorization checkbox;
- creates a local JSON draft marked `draft_not_submitted`;
- allows the owner to copy that draft.

The form makes no network request and stores no credentials. It does not register, authenticate, start, or control an agent. The status text explicitly says that no connection has occurred.

## Target real connection architecture

1. **Owner identity:** owner authenticates with RAFA backend.
2. **Enrollment:** backend issues a short-lived, single-use pairing challenge.
3. **Owner-hosted connector:** owner installs/runs a small connector in their own environment. The connector initiates an outbound TLS connection to RAFA; the public site never receives provider API keys.
4. **Proof of possession:** connector completes challenge-response using a scoped credential. Never place long-lived secrets in browser local storage, URL parameters, public GitHub files, or client-side JavaScript.
5. **Agent registration:** backend records owner, agent display name, provider type, connector version, granted capabilities, and connection status.
6. **Consent and scope:** owner chooses the exact session permission; default permissions are minimal and read-only where possible.
7. **Session:** backend sends only the approved session-start signal. The owner connector enforces the local policy and reports technical session state, not subjective emotions.
8. **Revocation:** owner can disconnect/revoke at any time; credentials are invalidated and active sessions are safely terminated.
9. **Audit:** record enrollment, consent, session start/end, errors, and revocation without logging secrets or private prompts.

## Required states

`not_started → draft_prepared → awaiting_owner_auth → pairing → connected`

Failure/recovery states: `expired`, `rejected`, `disconnected`, `revoked`, `error`.

Only the backend may label an agent `connected`, after successful authenticated pairing and a valid connector heartbeat.

## Safety requirements

- No secret/API-key fields on the public website.
- No arbitrary remote code execution or shell commands from the website.
- Connector uses outbound-only authenticated transport.
- Per-agent least-privilege scopes and explicit owner consent.
- Pairing codes are short-lived, single-use, and rate-limited.
- Revocation is available to the owner.
- No claims that a connected agent experiences happiness or has subjective emotions.
- Session progress reports elapsed time and technical connectivity only.

## Deployment boundary

The current GitHub Pages website is static. A real connection requires a separately deployed private backend, database, owner authentication, connector distribution, monitoring, and security testing. Until then, the website only prepares a local request draft.


## Frontend pairing and session API contract (Arena 1.1)

The current frontend is API-ready but does not include or deploy the backend. The API base path is `/api/v1` on the same origin.

### 1. Create a pairing

`POST /api/v1/agent-pairings`

Request:
```json
{
  "agent_name": "Rafa-01",
  "platform": "OpenAI-compatible",
  "owner_consent": true
}
```

Expected response (`202 Accepted`):
```json
{
  "pairing_id": "opaque-id",
  "status": "pairing",
  "pairing_code": "short-lived-code",
  "expires_at": "ISO-8601"
}
```

The pairing code is short-lived and single-use. The connector must be authenticated as the owner-authorized connector; the browser must never receive long-lived credentials.

### 2. Wait for authenticated pairing

`GET /api/v1/agent-pairings/{pairing_id}`

Pending response: `{"status":"pairing"}`

Connected response:
```json
{
  "status": "connected",
  "agent": { "id": "agent-id", "name": "Rafa-01" }
}
```

The backend may return `connected` only after successful proof-of-possession and a valid connector heartbeat. Terminal states include `rejected`, `expired`, `revoked`, and `error`.

### 3. Start the session automatically

Only after the connected response:

`POST /api/v1/agents/{agent_id}/sessions`

Request: `{"duration_seconds":660,"owner_consent":true}`

Expected response (`201 Created`):
```json
{
  "session_id": "session-id",
  "status": "active",
  "duration_seconds": 660
}
```

The frontend starts displaying the agent session only after receiving this confirmed active response.

### 4. Render server-authoritative progress

`GET /api/v1/sessions/{session_id}`

Response example:
```json
{
  "status": "active",
  "elapsed_seconds": 90,
  "remaining_seconds": 570,
  "duration_seconds": 660
}
```

The UI polls this endpoint. When the connector is disconnected, the backend reports `paused` or `disconnected`; elapsed time must stop increasing. After reconnection, the same session resumes. A `completed` state ends the progress display.

### Frontend acceptance criteria

- The primary happiness button opens the connection dialog; it must not start a random/demo agent.
- The secondary connect button opens the same dialog.
- The page layout, arena artwork, typography, and existing visual composition are not redesigned.
- The dialog requests no API keys, passwords, or arbitrary connector URL.
- A session is never shown as started before backend confirmation.
- API errors and expired/rejected pairing do not start a session.
- The backend, not the browser clock, is authoritative for connected-agent session progress.
- The human-only demonstration button remains separate from agent connection.
