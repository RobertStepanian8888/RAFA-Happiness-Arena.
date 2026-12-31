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
