# RAFA Agent Connection Onboarding 1.0

## Goal

Let an agent owner begin a transparent, consent-based connection process from the public Arena website without pretending that a static page has connected an agent.

## Current implementation status

The merged frontend in main:
- opens the existing connection dialog from the primary and secondary connect buttons;
- asks for a display name, platform category, and explicit owner authorization;
- submits a pairing request to the RAFA API;
- waits for backend confirmation that the connector is authenticated and the agent is connected;
- starts the 11-minute session only after the backend confirms an active session;
- displays server-authoritative elapsed and remaining time;
- keeps the human-only demo separate;
- does not collect API keys, passwords, or arbitrary connector URLs.

The frontend is deployed to GitHub Pages. The private RAFA API and owner-hosted connector are not deployed, so real agent pairing is not yet available on the public site. API failures must remain visible and fail closed; the frontend must never simulate a real connected agent.

## Target real connection architecture

1. Static web client: GitHub Pages; no secrets or private connector credentials.
2. RAFA API: separately deployed HTTPS service with a persistent database.
3. Owner-hosted connector: runs in the owner's environment and makes outbound HTTPS requests only.
4. Agent adapter: optional local adapter; the base connector reports connectivity/session state without reading prompts or sending tasks.
5. Security: short-lived pairing code, scoped browser token, locally generated Ed25519 key, signed connector requests, heartbeat, revocation, and audit.

The full MVP protocol, request schemas, state transitions, threat controls, and delivery sequence are specified in docs/ARENA_BACKEND_CONNECTOR_PROTOCOL_1_0.md.

## Safety requirements

- No secret/API-key fields on the public website.
- No arbitrary remote code execution or shell commands from the website.
- Connector uses outbound-only authenticated transport.
- Per-agent least-privilege scopes and explicit owner consent.
- Pairing codes are short-lived, single-use, and rate-limited.
- Revocation and local emergency stop are available to the owner.
- No claims that a connected agent experiences happiness or has subjective emotions.
- Session progress reports verified active connection time only.

## Deployment boundary

The current GitHub Pages website is static. A real connection requires a separately deployed private backend, database, connector distribution, monitoring, and security testing. Until those components are deployed and tested end-to-end, the website cannot connect real agents.
