# RAFA Happiness Arena API

A minimal, owner-controlled API and connector for verified Arena sessions.

## Local development

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

By default, local development uses SQLite at `backend/rafa_arena.db`. For PostgreSQL, set `DATABASE_URL` before running Alembic and Uvicorn. Configure `CORS_ORIGINS` to the exact public website origin.

## API behavior

This prototype uses an owner-consent checkbox and possession of a short-lived one-time pairing code; it does not yet provide user accounts or independently verify the legal identity of the owner. Add an appropriate owner-authentication layer before broad public launch.

- Pairing codes are single-use, 128-bit random values, expire after five minutes, and are rate-limited.
- Browser access tokens are 256-bit random values, stored hashed by the API, and held in the browser's memory only. They are scoped to one pairing and remain valid long enough to read the complete 11-minute session.
- The owner-hosted connector generates an Ed25519 key locally. Only its public key is registered with RAFA.
- Connector heartbeat requests are signed over method, path, timestamp, nonce, and body digest. Stale signatures and replayed nonces are rejected.
- The API reports connected only after a valid signed heartbeat.
- Session duration is fixed at 660 seconds. Only heartbeat-verified intervals count; the browser clock is never authoritative.
- The API does not receive agent prompts, completions, chat history, provider credentials, or tasks.

## Owner-hosted connector

The connector is a minimal heartbeat client. It creates and keeps its Ed25519 private key on the owner's device; it does not read agent prompts, completions, chat history, or provider credentials.

From the `backend` directory, pair the one-time code displayed by the Arena page:

```bash
python connector.py pair --api-url https://YOUR-RAFA-API.example
python connector.py run
```

The pairing command securely prompts for the one-time code and saves the local connector identity under `~/.rafa/arena-connector.json` with owner-only permissions. Stop the heartbeat process with Ctrl+C. To revoke the connector and delete the local identity:

```bash
python connector.py emergency-stop
```

This first connector proves an authenticated connector process is online; it does not inspect or verify the internal execution state of a model or framework. A platform-specific agent adapter is a separate follow-up. Do not describe this heartbeat alone as proof of subjective happiness or model wellbeing.

## Run tests

```bash
pip install pytest httpx
pytest -q
```

## Deployment

Build with the backend directory as the Docker build context:

```bash
docker build -t rafa-arena-api .
```

Set `DATABASE_URL`, `CORS_ORIGINS`, and `RAFA_AUTO_CREATE_SCHEMA=false` in the deployment environment. The container runs Alembic migrations before starting Uvicorn. Use managed PostgreSQL, HTTPS termination, backups, monitoring, and a deployment secret store. Do not expose the database publicly.

## Current limitations

This is an initial API MVP, not a production deployment. Before public real-agent use, complete independent security review, production rate-limit coordination, database migration review, connector packaging/signing, retention/deletion policy, monitoring, and end-to-end testing against a deployed service. No subjective happiness or emotion is measured or asserted.
