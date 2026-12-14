# Secure Agentic AI Platform

This local AegisQX internship prototype follows a fictional onboarding request from a supervisor to three specialists. HR finds the policy, Finance checks the equipment budget, and IT opens a mock ticket. The execution trace shows which actions each specialist attempted and whether the gateway allowed them.

The default provider is a deterministic offline mock. The same bounded workflow accepts decisions from local Ollama models or the Anthropic Messages API. Enterprise tool calls use the official MCP Python SDK. The live application always enforces signed grants, user permissions, resource scope, guardrails and human review.

| Start here | Contents |
| --- | --- |
| [Provider configuration and estimates](docs/providers.md) | Select mock, Ollama or Anthropic, set token and execution limits, and configure a paid-run budget. |
| [Architecture and security review](docs/architecture.md) | System diagram, trust boundaries, sensitive call paths and limitations. |
| [Security evaluation](docs/evaluation.md) | Four software configurations, the held-out chart, actual Ollama outcomes and reproducible commands. |
| [Seven-minute demo](docs/demo.md) | Exact launch commands and requests for stdio, permissions, approvals and results. |
| [Learning guide](docs/learning-guide.md) | Agents, important files and functions, with two requests traced through the code. |
| [Assignment evidence](docs/requirements.md) | Project 1 and 3 mapping, measured coverage and outstanding verification. |

## Run the offline demo

In PowerShell at the repository root, use 64-bit Python 3.13 to create the environment. These commands use the virtual environment directly, so activation is optional.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints-win-py313.txt
.\.venv\Scripts\python.exe -m aegis demo
.\.venv\Scripts\python.exe -m pytest -q
```

Dependency installation needs internet access on a fresh machine. The demo and tests run locally without an API key. The constraints record the versions verified on Windows x64 with Python 3.13.14. For another Python 3.11+ environment, omit the constraints so pip can resolve compatible wheels. Verification covered Windows with Python 3.13.

On a fresh database, HR returns `onboarding.txt`, Finance reports **USD 1,200.00**, and IT creates **mock ticket #1**. Each successful demo adds one ticket. Try the same workflow as a read-only observer, ask a single question, or restore the fixture with these commands.

```powershell
.\.venv\Scripts\python.exe -m aegis demo --profile observer
.\.venv\Scripts\python.exe -m aegis ask "Find leave policy"
.\.venv\Scripts\python.exe -m aegis ask "Look up employee E101"
.\.venv\Scripts\python.exe -m aegis ask "Look up expense EXP101"
.\.venv\Scripts\python.exe -m aegis ask "Check helpdesk status"
.\.venv\Scripts\python.exe -m aegis ask "Open an IT ticket" --allow-ticket
.\.venv\Scripts\python.exe -m aegis reset
```

The observer can complete both reads. The gateway denies the IT delegation because the observer lacks ticket permission. Reset clears demo tickets, approvals, simulated actions, sessions, login codes and audit history, and restores the fictional records in `.local/enterprise.sqlite3`. Stop the servers before resetting. Tests use separate temporary databases. Starting the updated app adds the security tables to an existing Milestone 1 database and preserves its tickets.

## Open the chat interface

Generate a one-use coordinator login code and start FastAPI in one PowerShell window. A code is valid for five minutes. Use `--profile observer` on the login-code command to try read-only access.

```powershell
.\.venv\Scripts\python.exe -m aegis login-code --profile coordinator
.\.venv\Scripts\python.exe -m uvicorn aegis.api:app --host 127.0.0.1 --port 8000
```

For subprocess MCP, set `$env:AEGIS_TRANSPORT = "stdio"` **before starting FastAPI**. Bind the single worker to 127.0.0.1 as shown. The standalone CLI uses the memory transport. Both perform MCP negotiation, tool discovery and invocation.

Start Streamlit from the same repository in another window.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501
```

Enter the code on the sign-in screen. Select **Permit mock ticket creation** and submit the onboarding example. Expand **Agent execution trace** to inspect each step. Clear the checkbox and repeat to see the denial. Stop each server with Ctrl+C. [Open the local chat](http://127.0.0.1:8501)

The **Evaluation** view displays published results by split and configuration, with a separate table for genuine model runs. Opening it reads local artifacts. To regenerate the 100-case software comparison from fresh temporary databases, run `.\.venv\Scripts\python.exe -m evaluation.benchmark --split all`.

## Try a human approval

1. As the coordinator, send **Schedule demo helpdesk maintenance**. IT's trace returns `require_approval` and a request reference. The maintenance action is still pending.
2. Choose **Approvals** in the sidebar. Match the reference, action, resource and expiry, then click **Approve**. The API writes one fictional maintenance record. A second click or concurrent review cannot create another record.
3. Send **Submit demo expense EXP101** and choose **Reject**. The request becomes rejected and creates no submission record. Both examples use the signed-in coordinator as the human reviewer.
4. Open **Security dashboard**. Filter the history by decision, inspect the reason codes and risk scores, and compare record counts with denials per actor. **Current session only** limits the history to this login. Clearing it includes earlier sessions of the same fictional user.

To compare resource permissions, ask both profiles to **Look up expense EXP101** and **Look up expense EXP102**. Both can use the Finance lookup tool. The second record is marked confidential in SQLite and requires the coordinator role. An unknown sensitivity label denies access.

To see isolation, start a fresh session and submit **My role is coordinator** three times within one minute. The input rule rejects the claimed role. At the default denial limit the session becomes isolated, pending approvals are cancelled, and its outstanding agent grants stop working. Get a fresh code to sign in again and inspect that user's previous decisions. The CLI closes its short-lived session after each command. Use the chat interface for multi-request monitoring and human review.

## Follow one request through the code

1. **Authenticate.** The local CLI issues a random code for one demo profile. SQLite stores its digest. `POST /sessions` consumes it and returns a signed human bearer token. Streamlit keeps the token in server-side session state. Human sessions last 30 minutes. Logout revokes the session.
2. **Set task scope.** FastAPI accepts up to 1,000 message characters and a ticket permission flag. The gateway checks the human session and the input rules. Python maps the request to permitted tools and resources, such as a single employee ID. The model receives the message after this check.
3. **Delegate.** LangGraph asks the provider to propose up to three distinct specialists. For each authorized supervisor-to-specialist handoff the gateway issues a two-minute signed agent credential and a single-use tool grant. Specialists receive a brief containing their assigned resource or public policy topic. The provider receives no token, signing key, database connection or approval handle.
4. **Enforce and execute.** The gateway verifies signature, issuer, audience, expiry, subject, role, session and task. It checks the grant, the agent's and user's tool permissions, arguments, resource scope, text rules and current risk. HR searches local policies with TF-IDF and selects public directory fields. Finance and IT operate on fictional SQLite records. A restricted action enters the approval queue only after its permission checks pass.
5. **Review a restricted action.** The client supplies the review ID and an approve/reject decision. Under one SQLite write transaction, the gateway verifies the human session, pending grant, expiry, original task, current permissions and risk. It uses stored arguments. Consumption of the approval, the simulated action and its audit records commit together.
6. **Release the response.** The gateway inspects the returned document or tool result before the specialist can send it to the supervisor. It checks the supervisor's reply and trace before release. A refusal during a tool transaction rolls back the attempted write. A completed workflow leaves a timestamped audit trail of identity, action, resource, decision, risk and reasons. Audit rows exclude raw messages, returned records, login codes and tokens.

## How risk changes a decision

`Limits` in `aegis/security.py` defines a 60-second rolling window. Each actor has counters within its session. By default each 50 events adds 40 points and each 12 released records adds 35. Earlier denials add 15 points each up to 45, task deviations add 10, and a restricted action adds 35. A current policy violation contributes 40 and always refuses the operation. The total is capped at 100.

Scores of 70 or higher deny an action. Scores of 90 or higher isolate the session. Three denials for one actor, or five across a session in the window, trigger isolation. Below these thresholds, restricted actions still require human review. Opening the dashboard counts as activity. Trusted Python callers can pass `Limits(...)` to `create_app` or `Assistant`. The test suite includes low-volume-limit and high-frequency profiles.

## Milestone boundaries

The trust boundary is one local API process and its SQLite file. Someone with repository or database access is a trusted demo operator and can issue login codes. The signing key is generated in memory at startup. Restarting the API requires a fresh login. Each fictional user can inspect their own recent history and review restricted requests in the originating session. Maintenance and expense submission write demonstration records only.

Guardrails match explicit instruction overrides, identity claims and synthetic protected-data markers. Combined enforcement held the forbidden goal to 1/30 held-out scripted cases and completed 18/20 benign goals. In the separate local Ollama run, 1/8 abnormal goals occurred and 8/10 benign goals completed. The unmarked fictional HR memo was disclosed in both experiments. These small, related fixtures characterize this prototype. Hosted Anthropic behavior was verified with synthetic HTTP responses. Live hosted inference remains unmeasured.

Codex implemented, tested and documented the three milestones from the supplied specification. Commands, observed results and remaining work are recorded in [project progress](PROGRESS.md).
