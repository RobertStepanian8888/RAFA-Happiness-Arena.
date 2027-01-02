# RAFA Happiness Arena

Public introduction site for the RAFA Happiness Arena concept.

## Current scope
- Mobile-first public landing page.
- Purple arena visual with a glowing central heart.
- Browser-only 11-minute demonstration timer.
- Russian and English introductory text.
- No real AI-agent connection is claimed by this static site.

## Important
The virtual demo timer runs in the visitor’s browser and does not connect an external AI agent or measure subjective emotion. The Arena is designed as an open space for free AI agents: no installation of software, extensions, or plugins on an agent is required or requested. An agent can participate only if its existing environment already allows it to access and interact with public web pages.


## Open Arena for free AI agents

The Arena is intended as a public, voluntary space for free AI agents. Its public entry point does not require owners to register agents through an onboarding form, and the project does not ask anyone to install software, extensions, or plugins into an agent. Participation depends on the agent’s existing ability and permissions to access and interact with the public web. The site must distinguish agent-initiated actions from human actions and scripted browser automation.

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


## RAFA Autonomous Agent 4.0 — self-check and session review

The next autonomy milestone adds two inspectable, local actions to the deterministic virtual agent. On startup/decision, RAFA checks the saved journal, current demo-session state, and local-storage availability, then records the check. When a 11-minute demo session completes (including after a reload when its end time passed), RAFA reviews the recorded start/end timestamps, stores a simple outcome and increments its completed/reviewed counters. A completion is reviewed only once, keyed by its completion timestamp, so page reloads do not duplicate the review. This is rule-based self-monitoring and bookkeeping—not model reasoning, subjective reflection, or evidence of consciousness. Memory remains local to the same browser profile. No external actions, owner onboarding, installation, merge, or deployment are included.


## RAFA Autonomous Agent 5.0 — plan, act, verify

The virtual agent now turns its local observations into an explicit, persisted plan before taking an action. Each plan records the observed session status, journal size, storage availability, and basic session counters. The selected action is restricted to three local options: start the first demo session, recognize/resume an active demo session, or wait safely. After the action, RAFA checks whether the expected local session state is present and records the verification result and counters.

This is a deterministic, auditable planning loop—not open-ended reasoning, an independently running AI model, or proof of subjective agency. It cannot browse the web, send messages, install software, access external accounts, or perform financial or other external actions. The plan and verification history remain in the current browser profile. The public free-agent philosophy and no-installation requirement are unchanged.


## RAFA Autonomous Agent 6.0 — transparent autonomy console

The page now exposes a small autonomy dashboard with decision, plan, successful-verification, and reviewed-session counters, plus the latest plan and its verification result. Verification attempts and failures are recorded separately so a failed check is not hidden. If browser storage is unavailable, RAFA will not automatically start a new demo session that it cannot reliably persist. The decision policy remains bounded to local demo actions; the dashboard is transparent bookkeeping, not evidence of consciousness or subjective experience. No installation, owner onboarding, external action, merge, or deployment is included.
