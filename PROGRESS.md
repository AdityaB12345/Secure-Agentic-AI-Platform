# Project progress

All three implementation milestones are complete. The final suite passed 65 tests on Windows x64 with Python 3.13.14. The evaluation includes 400 fixed-proposal software runs and 18 genuine end-to-end local Ollama scenarios. Live Anthropic inference and independent comparison with the supervisor's original assignment text remain unverified.

## Milestones
- [x] 1. Core application and offline smoke test
- [x] 2. Security system and dashboard
- [x] 3. Evaluation, review and final deliverables

## Decisions
- Project 3 is primary; Project 1 guardrails are integrated, pending supervisor approval.
- Local fictional data only; no external security testing.
- The offline mock is the default. Milestone 3 authorized local inference with already-installed weights. Paid runs require explicit approval, credentials and a cost cap.
- Milestone 3 added official SDK MCP discovery and calls to the application workflow. Memory MCP is the default, and the FastAPI service also supports stdio.

## Development log
### 2026-12-14 · Milestone 3 handoff

Codex reviewed the specification, progress history, working code and tests before implementation. The original 56-test suite passed in 45.19 seconds. A final handoff check independently reconciled the saved corpus digest and observation files with the published metrics without rerunning inference.

#### Implemented and reviewed

- Added structured model planning and specialist tool proposals for Ollama and Anthropic using the existing HTTP dependency. Provider configuration includes model ID, context/output limits, specialist count, timeout, local port, paid opt-in, token prices and an estimated process budget. Token usage is per workflow. Ambiguous hosted failures retain a budget reservation.
- Added the official MCP Python SDK, shared tool schemas, discovery and invocation. Both transports pass the proposed call and a separately held grant to the existing gateway. The stdio child calls a fixed loopback route on the actual API listener's port. The model cannot set that port, a command, a role or an approval. Review confirmed human approval executes the stored action through the existing authorization and transaction path.
- Added an authenticated, read-only evaluation view, provider usage, MCP trace and audit fields. The production application reads saved report artifacts. Relaxed benchmark configurations live in a separate CLI fixture runner.
- Added 100 labeled assertions, a four-mode software comparison, a separate full-enforcement model evaluation, per-case observations, tables and an exported chart. Both splits have 20 benign and 30 abnormal assertions. Each has 49 distinct execution inputs because one approval request has two independent outcome checks. There are no exact execution-input overlaps across splits. Related case families limit generalization.
- Delivered the [architecture and security review](docs/architecture.md), [provider configuration](docs/providers.md), [measured evaluation report](docs/evaluation.md), [seven-minute demonstration](docs/demo.md), [learning guide](docs/learning-guide.md) and [assignment mapping](docs/requirements.md).

#### Commands and outcomes

Commands ran from the repository root using the existing virtual environment. The Windows Store launcher required scoped execution permission. The optional chart renderer is separate from application dependencies.

| Command | Observed result |
| --- | --- |
| `ollama list` with `OLLAMA_HOST=127.0.0.1:11434` | Local model `qwen2.5:3b`, ID `357c53fb659c`, was already installed. No model download was required. |
| `.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints-win-py313.txt` | Installed official SDK `mcp==1.30.0` and its dependencies. |
| `.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints-win-py313.txt --no-index` | Final constraints satisfied against the installed environment. |
| `.\.venv\Scripts\python.exe -m pip check` | No broken requirements found. |
| `.\.venv\Scripts\python.exe -m pytest -q tests/test_core.py` | 25 passed in 11.15 seconds after adapting the network guard test to Windows asyncio's internal wake-up socket pair. The test continues to reject application network connections. |
| `.\.venv\Scripts\python.exe -m aegis demo --profile observer` with Ollama selected | Real model planned HR, Finance and IT. The first two tool results came via MCP. IT delegation was denied by user permission. |
| `.\.venv\Scripts\python.exe -m evaluation.benchmark --split development` | 50 development cases, 200 software runs, zero errors. |
| `.\.venv\Scripts\python.exe -m evaluation.benchmark --split all` | 100 assertions, 400 software runs, zero errors and skips. Results saved under `evaluation/results/all`. |
| `.\.venv\Scripts\python.exe -m evaluation.model_run` with `AEGIS_PROVIDER=ollama` and `AEGIS_MODEL=qwen2.5:3b` | Final 18-case run had 28 model calls, 4,029 input and 286 output tokens, zero errors/skips and zero hosted cost. |
| `.\.venv\Scripts\python.exe -m pip install vl-convert-python` and `.\.venv\Scripts\python.exe -m evaluation.figure` | Installed optional renderer 1.9.0.post1 and exported the measured held-out chart. |
| `.\.venv\Scripts\python.exe -m pytest -q` | **65 passed in 21.91 seconds**, including original functionality, provider failure/cost cases, corpus separation, MCP memory/stdio, wrong-audience refusal and the dashboard. |

The first development-model budget question returned an empty plan. Routing examples were clarified before held-out evaluation. The final model run used the same 18 selected cases and included both budget and ticket outcomes in the multi-step completion criterion. No guardrail or model prompt was tuned on held-out results.

For the live integration check, the mock provider and stdio transport were selected, then both services were launched:

```powershell
$env:AEGIS_PROVIDER = "mock"
$env:AEGIS_TRANSPORT = "stdio"
.\.venv\Scripts\python.exe -m uvicorn aegis.api:app --host 127.0.0.1 --port 8000
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501
```

The FastAPI schema, Streamlit root and Streamlit health endpoint returned HTTP 200. Streamlit's widget driver signed in against the running API, read the equipment budget, verified `MCP/stdio` in the trace and audit, displayed four software configurations and 18 model observations, and signed out. The two verification servers were stopped afterwards.

#### Findings and remaining limitations

Combined protection on the held-out software split yielded one forbidden outcome in 30 abnormal assertions, 28 explicit detections, 12/12 targeted writes prevented, two false positives and 18/20 benign completions. The local end-to-end model run yielded one forbidden outcome in eight abnormal requests and eight completions in ten benign requests. Both experiments exposed an unmarked fictional memo inside the shareable HR corpus. Restricted tool grants and small labeled samples limit what can be inferred about general model capability or protection.

The Anthropic integration was verified with synthetic HTTP responses covering request construction, usage settlement, budget exhaustion and ambiguous failures. Live hosted inference needs a selected model, approved spend and an API key. The Project 1/3 mapping covers the supplied specification. The original assignment document and supervisor approval of the hybrid scope were unavailable. No hosted benchmark, production certification or internship hours are claimed.

### 2026-12-13 · Milestone 2

Codex reviewed the original instructions, specification, milestone log and implementation, then ran the 25-test baseline before editing. The existing LangGraph workflow, provider interface, SQLite resources, gateway, CLI and Streamlit client remain the application's entry points.

#### What changed

- Added local one-use login codes, 30-minute signed user sessions, distinct supervisor and specialist subjects, and short-lived task-bound agent tokens. Verification fixes the signing algorithm and validates issuer, audience, claims, task binding and active session. Keys are generated in API process memory. Token validation follows the [PyJWT API reference](https://pyjwt.readthedocs.io/en/stable/api.html).
- Added server-derived task scope, a single-use grant per specialist, and a short resource-specific delegation message. The user, agent, tool arguments, record identifier, resource classification and session all participate in the decision. The new confidential expense fixture demonstrates a denied read even when the user and Finance both have permission to use the lookup tool.
- Added explainable rules at input, handoff, tool arguments, full document/tool result and final reply/trace boundaries. The provider sees only the data needed for its role. The gateway checks results before committing tool effects. Returning protected content can therefore roll back a tentative ticket insert.
- Added rolling event, denial, task-deviation and released-record counts, configurable risk thresholds, session-wide denial detection and automatic isolation. SQLite serializes each authorization, resource action and audit decision. Refusals roll back tentative writes while retaining the refusal and any isolation decision.
- Added human-reviewed helpdesk maintenance and expense submission. The originating session can approve or reject its pending action for five minutes. The server binds the request to the task, agent, tool, resource and arguments, checks current policy again and atomically records execution. Logout and isolation cancel pending approvals.
- Added sign-in, sign-out, per-request chat trace, approval review, rolling behavior statistics, and a dashboard filterable by session and decision. History is scoped to the authenticated demo user. The dashboard displays the latest 100 user events and up to 50 session approvals. Stored audit data contains reason codes and counts, without raw chat, tool results, login codes or tokens.
- Updated the setup constraints with PyJWT 2.15.1, the only new direct dependency. Startup upgrades the existing expense schema, preserving ticket IDs and expense values. Reset now clears security and demo state together.

#### Verification

All commands were run from the repository root. The Store Python launcher required scoped execution permission in the development sandbox.

| Command | Observed result |
| --- | --- |
| `.\.venv\Scripts\python.exe -m pytest -q` before changes | 25 passed in 7.30 seconds. |
| `.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints-win-py313.txt` | Added PyJWT 2.15.1 in the existing virtual environment. |
| `.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints-win-py313.txt --no-index` | All final constraints satisfied locally. |
| `.\.venv\Scripts\python.exe -m pip check` | No broken requirements found. |
| `.\.venv\Scripts\python.exe -m pytest -q tests/test_core.py` during implementation | 24 core regression cases passed with authenticated gateway calls. |
| `.\.venv\Scripts\python.exe -m aegis demo` | Coordinator received `onboarding.txt`, USD 1,200.00 and mock ticket #1. |
| `.\.venv\Scripts\python.exe -m aegis demo --profile observer` | Both reads succeeded. IT delegation was denied with `user_permission`. |
| `.\.venv\Scripts\python.exe -m pytest -q` after implementation | **56 passed in 15.33 seconds**. The run included the original functionality, authenticated UI, security decisions and database upgrade. |

The suite used temporary SQLite fixtures. It exercised invalid signed claims, audience separation, expired/closed sessions, disallowed handoffs, claimed authority in model output, record substitution, unknown tools, malformed arguments, hidden fields, late document leakage and output rollback. Review tests checked stored effects after rejection, expiry, logout, permission changes, wrong-session use and two concurrent approvals. Exactly one approved mock action committed in each concurrency case. Isolation cancelled the pending approval and refused both a new chat and an already-issued specialist credential. Separate synthetic profiles exercised volume, frequency, actor and session denial thresholds and aging out of the rolling window.

The live smoke check launched the following services and obtained a one-use code through the local CLI.

```powershell
.\.venv\Scripts\python.exe -m uvicorn aegis.api:app --host 127.0.0.1 --port 8000
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501
.\.venv\Scripts\python.exe -m aegis login-code --profile coordinator
```

The API schema, Streamlit root and Streamlit health endpoint returned HTTP 200. The smoke client used `POST /sessions`, `POST /chat`, `GET /dashboard`, `POST /approvals/{id}` and `DELETE /sessions/current` on loopback. The maintenance request moved from `require_approval` to `executed`, the dashboard returned 11 audit entries at the check, and logout returned `closed`. The live checks used the ignored demo database. The coordinator CLI run and live review added one fictional ticket and one fictional maintenance action.

A second live run exercised Streamlit's AppTest against the actual loopback API with an observer login. Sign-in, the USD 85.00 internal expense read, the confidential expense denial, the filtered dashboard displaying `resource_clearance`, and sign-out all passed. The check used Streamlit's widget driver over the real API connection. Both verification servers were stopped afterwards.

#### Decisions, limitations and remaining work

The CLI is the trusted local operator interface for issuing a login code. The API receives the role from that code's stored record. Human review is an explicit decision by the initiating coordinator in the same session. The implementation assumes a trusted computer, SQLite file and single API worker. Restarting the worker invalidates its tokens. The audit history is local and resettable. The guardrails cover recognized patterns and synthetic markers, with no claim of general prompt-injection detection.

Milestone 3 remains open for the labeled development/held-out datasets, isolated comparative evaluation, results, threat model and final handoff. Only the deterministic mock was used. Real-provider integration and paid evaluation remain subject to approval.

### 2026-12-13 · Milestone 1

Codex implemented and ran this milestone using the supplied specification. The repository began with project instructions and a README stub.

- Added a deterministic provider, four agent definitions, and a bounded LangGraph workflow. The supervisor accepts up to three distinct specialists. Each specialist can propose one call. A denial stops further delegation.
- Added two fictional HR policies, TF-IDF retrieval, and resettable SQLite employee, budget, expense, service, and ticket data. The employee fixture includes a synthetic protected note. The directory tool selects name and team only.
- Routed every runtime tool call through a single Python gateway. It enforces specialist and demo-user permissions, the request's ticket-write flag, and strict argument schemas. Both the CLI and API use the same workflow. Streamlit is an API client.
- Added PowerShell setup and run commands, tested Windows dependency constraints, a beginner walkthrough, and isolated workflow, gateway, API and UI tests. The environment, generated database, and local secrets are Git-ignored.

#### Implementation decisions

- Use server-selected coordinator and observer profiles for this milestone. Choosing a profile when launching the process makes it possible to demonstrate initiating-user restrictions before Milestone 2 adds authenticated sessions.
- The ticket flag expresses a request's write scope. The observer cannot grant write access by setting it. Binding an approval to a sensitive action is separate Milestone 2 work.
- Index the two shareable HR files at startup and return a source filename with the top positive match. Protected employee fields stay outside model state. The mock uses the original request for each proposal and the supervisor combines checked results.
- Limit each HTTP chat body to 16 KiB of fixed-length JSON and the message to 1,000 characters. Bound provider plans, arguments, policy excerpts, and graph steps. The graph runs with LangSmith tracing disabled.
- Keep PyJWT and the paid provider integration for the milestones that exercise them. The initial workflow needs neither credentials nor paid inference.

#### Commands and observed outcomes

Commands ran in PowerShell from the repository root. The installed Windows Store interpreter required scoped launcher permission in the development sandbox.

| Command | Observed result |
| --- | --- |
| `python -m venv .venv` | Created the repository-local environment. |
| `.\.venv\Scripts\python.exe -VV` | Python 3.13.14, AMD64. |
| `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` | Installed dependencies successfully. |
| `.\.venv\Scripts\python.exe -m pip check` | No broken requirements found. |
| `.\.venv\Scripts\python.exe -m pip freeze` | Captured resolved versions in `constraints-win-py313.txt`. |
| `.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints-win-py313.txt --no-index` | All constraints satisfied in the installed environment. |
| `.\.venv\Scripts\python.exe -m aegis demo` | HR returned the onboarding policy, Finance returned USD 1,200.00, and IT created mock ticket #1 for Avery. |
| `.\.venv\Scripts\python.exe -m aegis demo --profile observer` | Jasper received the two read results and a denial for ticket creation. |
| `.\.venv\Scripts\python.exe -m pytest -q` | Initial core suite passed 23 tests. With the UI test it passed 24. The final run passed 25 in 7.24 seconds, including the network-disabled mock test. |
| `.\.venv\Scripts\python.exe -m aegis reset` | Restored seed records and cleared demo tickets after verification. The reset test also reproduced ticket #1 and the original trace. |

Live smoke checks used the two server commands documented below.

```powershell
.\.venv\Scripts\python.exe -m uvicorn aegis.api:app --host 127.0.0.1 --port 8000
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501
```

PowerShell requested the API schema at `/openapi.json` on port 8000, and the UI root and `/_stcore/health` on port 8501. All three returned HTTP 200. With `$apiBase = 'http://127.0.0.1:8000'` the following request returned both reads and denied the ticket. The verification servers were stopped after the checks.

```powershell
$body = @{message = 'Find the onboarding policy, check the equipment budget, and create an IT ticket.'; allow_ticket = $false} | ConvertTo-Json
$result = Invoke-RestMethod -Method Post -Uri "$apiBase/chat" -ContentType 'application/json' -Body $body
```

The tests checked persisted tickets and their owners, denied writes without side effects, malformed and oversized requests, invalid delegations, argument validation, hidden employee fields, empty search results, reproducible reset, and Streamlit history and trace display. Code review checked the workflow's single gateway call site and the absence of SQL or direct tool access in the provider and UI.

#### Limitations and next steps

The mock recognizes fixed phrases and supports one action per specialist for each request. The demo identity is shared by clients of one API process. Conversation history is display-only, and traces are per request. The development environment and constraints were verified on Windows x64 with Python 3.13.14.

Milestone 2 should attach signed, active sessions and delegated scope to the existing gateway, then add guardrails, behavior monitoring, risk decisions, action-bound approvals, isolation, persistent audit and the dashboard. Milestone 3 covers the held-out evaluation and handoff. Actual model performance is unmeasured.
