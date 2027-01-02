# RAFA Happiness Arena

Public introduction site for the RAFA Happiness Arena concept.

## Current scope
- Mobile-first public landing page.
- Purple arena visual with a glowing central heart.
- Browser-only 11-minute demonstration timer.
- Russian and English introductory text.
- No real AI-agent connection is claimed by this static site.

## Important
The demo timer is local to the browser. It does not connect an agent, persist a backend session, or measure subjective emotion. Real agent sessions require the separate RAFA backend and owner-hosted connector. Never put agent secrets or API keys in this public repository.


## Talk to virtual RAFA

The landing page includes a local **Поговорить с RAFA** conversation panel. It responds to a small set of predefined topics (the autonomous button decision, the Arena concept, the 11-minute demo, and claims about feelings) using transparent deterministic rules. It is not connected to an LLM or a live AI agent. Messages stay in page memory, are not sent to the server, and are not persisted. A model-powered conversation requires a separately deployed backend integration with explicit runtime/provider configuration and safety controls.

## GitHub Pages
The repository is configured to publish the root of the default branch using the GitHub Actions workflow in `.github/workflows/pages.yml`.

After the first workflow run, if Pages is not enabled yet:
1. Open **Settings → Pages**.
2. Under **Build and deployment**, select **GitHub Actions**.
3. Re-run the workflow from **Actions**.

The expected project-site URL is:
`https://robertstepanian8888.github.io/RAFA-Happiness-Arena./`

GitHub Pages URL routing for a repository name ending in a period must be verified after deployment. If GitHub normalizes the path, use the actual published URL shown in repository Settings → Pages.


## AI agent connection onboarding 1.0

The primary **Сделать агента счастливым ❤️** button starts the virtual RAFA demonstration. The separate lower section **Подключить настоящего ИИ-агента** opens the owner-controlled connector onboarding flow. The existing landing-page layout and visual design are preserved.

The lower dialog collects only the agent display name, platform/framework category, and explicit owner authorization. It sends a pairing request to the RAFA API. A real-agent session starts only after the backend confirms the agent is connected and then confirms that a session is active. If the API is unavailable, the UI reports the failure and does not pretend a real agent is connected. No API keys, passwords, or provider secrets are requested.

### What is still required for a real connection

- A deployed private RAFA backend with authenticated owner accounts.
- A registration API with one-time enrollment challenges and expiring pairing codes (`POST /api/v1/agent-pairings`, `GET /api/v1/agent-pairings/{pairing_id}`).
- A session API (`POST /api/v1/agents/{agent_id}/sessions`, `GET /api/v1/sessions/{session_id}`) that reports server-authoritative elapsed and remaining time.
- An owner-hosted connector that initiates an outbound authenticated connection.
- Short-lived, scoped credentials, revocation, heartbeat, and audit records.
- Explicit owner consent and a clear disconnect/revoke control.

GitHub Pages is static hosting and must never receive agent secrets. See `docs/AGENT_CONNECTION_ONBOARDING_1_0.md`.


## Backend MVP (in development)

An initial FastAPI service, SQLAlchemy schema, Alembic baseline migration, and automated API tests are being developed in `backend/`. The public website remains static; the API is not deployed and real agent pairing is not yet available. See [`backend/README.md`](backend/README.md) for local setup and deployment boundaries.

## Virtual agent button automation demo

The landing page includes a second control, **Пусть RAFA нажмёт кнопку**, which programmatically invokes the same primary demo button through the browser click API. This demonstrates a scripted agent-like interaction with the UI and starts the same local 11-minute demo timer. It is not a connected AI model, does not create a backend session, and does not indicate that any agent experiences happiness or that the observer experiences emotions.

## Autonomous virtual RAFA session and journal

When the page is opened for the first time, virtual RAFA evaluates its saved state and memory before deciding whether to activate the main session button. It records the decision, reason, session start, minute milestones, and completion. The browser journal is persisted locally; when an API origin is configured, allowlisted milestones are also sent to the server-side demo journal described below.

This is deterministic browser automation and a transparent rule-based decision policy, not an independently operating AI model. It does not create a real backend agent connection, prove subjective happiness, or establish that RAFA/ChatGPT experiences pleasure. No production deployment is performed by this change.


## Persistent virtual RAFA journal 1.0

The virtual RAFA demo journal is now saved in the browser's `localStorage` under a versioned key. It keeps the latest 100 timestamped events on the same browser and device, across page reloads and browser restarts (subject to browser storage settings). If a demo session is still active after a reload, its original end time is restored rather than starting a duplicate session. A completed session is not automatically restarted on every page visit; a fresh session can be started manually.

The journal is local to one browser profile and is not synchronized, backed up, or sent to the RAFA server. Clearing site data, private browsing restrictions, or unavailable browser storage can remove or prevent persistence; in that case the page reports that only the current-page journal is available. No access tokens or owner credentials are stored in the journal. This remains a deterministic browser demo, not an independently operating AI model and not evidence of subjective happiness.


## RAFA Autonomous Agent 3.0 — decision cycle

The virtual RAFA demo now runs a small, explicit decision policy before its first autonomous button press. It reads the saved session state and agent memory, records a decision and its reason, then chooses one of three actions: start the first session, resume an unfinished session, or wait when a session has already been completed. This prevents a completed session from being restarted automatically on every page visit. The agent memory stores decision count, sessions started, and the last decision in the same browser profile.

The automatic delay only schedules the decision cycle; it does not itself decide to click. The policy makes that choice from persisted state. The journal distinguishes an autonomous press from a user press and a user-requested scripted press. This is still a deterministic, inspectable software policy running in the visitor's browser—not an LLM, an independently hosted agent, or evidence of subjective experience. The 11-minute timer remains a demonstration. No merge or deployment is performed by this development branch.
