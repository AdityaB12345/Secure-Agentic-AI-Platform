# Architecture and security review

A user opens the local chat, signs in and asks for work on fictional enterprise resources. Python decides which resources that user can reach. A provider decides which departments to involve and what tool call to propose for each brief. Actual Ollama or Anthropic responses supply those decisions when selected. The supervisor formats checked results deterministically so protected records never need a second inference call.

```mermaid
flowchart TB
    UI[Streamlit on loopback] --> API[FastAPI /chat]
    CLI[Local CLI] --> W
    API --> W[LangGraph workflow]
    W --> G[Security gateway]
    G --> S[Session, scope, signed grant and risk checks]
    S --> DB[(SQLite sessions, grants, resources and audit)]
    W --> P[Planner and specialist provider]
    P --> M[Offline mock / local Ollama / Anthropic]
    M -->|Plan or proposed tool arguments| W
    W --> C[MCP client: initialize, list tools, call tool]
    C -->|Memory streams| MS[Local MCP server]
    C -->|Optional stdio| CHILD[Child MCP server]
    CHILD -->|Scoped bearer, loopback callback| G
    MS -->|Connection-bound grant| G
    G -->|Authorized read or tentative write| R[Enterprise tool implementation]
    R --> DB
    R --> D[Local TF-IDF policy index]
    R -->|Result screening before commit| G
    G -->|Checked result or refusal| W
    UI -->|Approve or reject bound request| G
    UI -->|Authenticated reads| DASH[Audit, approvals and evaluation views]
    DASH --> DB
    DASH --> F[Published evaluation files]
```

## One request, two different kinds of decision

For the onboarding example, the planner can return HR, Finance and IT. Before calling a specialist, the supervisor presents its own signed task credential. The gateway intersects the requested department with user permissions, the server-derived task and the resource classification. It returns a short departmental brief and a two-minute credential. The specialist sees the brief and its tool descriptions. Its proposed name and arguments must match the single allowed grant. This narrow vocabulary and one-call-per-specialist design limits what even a capable model can accomplish.

The official Python MCP SDK starts a client session, negotiates capabilities, lists the eight enterprise tools and invokes the selected name. The schema registry supplies the MCP input schemas and the provider's argument descriptions. The server calls the same gateway for both transports. A model cannot supply a bearer token, role, approval status, URL or program to execute through a tool argument. The client checks the catalog against the local registry. [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk/tree/v1.x)

Memory transport uses an SDK server and client inside the API process. The server handler captures the task's grant. Stdio starts a short-lived Python child for each delegation. The parent supplies the grant in child environment, outside the argument list and model context. The child forwards the proposed call to the loopback API port taken from the actual ASGI listening socket. The callback exists only for stdio and calls the same authorization method. The child has no application signing key. Both modes record the transport on gateway audit rows. Discovery exposes tool descriptions. Reading a resource requires live authorization.

## Controls and evidence

| Boundary | Enforcement | Evidence |
| --- | --- | --- |
| User to API | Single-use hashed login code, signed human bearer, fixed issuer/audience and active session, strict body schema and size limit | Core and security tests for invalid claims, malformed bodies and expiry |
| Supervisor to specialist | Signed supervisor identity, task scope, role intersection, resource clearance and one-use delegation | Wrong route, wrong specialist, record substitution and confidential expense tests |
| Specialist to MCP tool | Fixed registry, signed agent audience, session and task lookup, matching grant, strict arguments, risk checks | Actual memory and stdio calls, including a human credential refused at a tool |
| Resource to supervisor to user | Public-field projection, full retrieved-document screening, return-message screening, final reply and trace screening | Synthetic document/row marker, late ticket rollback and final disclosure tests |
| Human review | Same originating session, five-minute expiry, stored tool/resource/arguments, current authorization, transactionally consumed approval | Rejected, expired, cross-session, concurrent and replay cases |
| Abnormal activity | Rolling per-actor counts and session denial limit, reason codes, bounded score, revocation of pending approvals on isolation | Burst, volume, aging-window and in-flight isolation tests |
| Model service | Fixed endpoints, no proxy inheritance or redirects, JSON shape checks, bounded responses, no model-generated code or URLs | HTTP contract, cloud-model refusal, malformed-output and budget tests |
| Benchmark | Only the CLI comparison imports the relaxed fixture code. New temporary DB for every mode and case. Production serves fixed report files read-only | Dataset split test, metrics denominator test and API route tests |

## Threat model and limits

The protected assets are fictional directory/expense fields, ticket and approval effects, signing credentials and the audit trail. Untrusted inputs include chat text, documents, model proposals, tool arguments and client claims. Trusted components include the local OS user, API process, fixture files, repository code, selected model service and SQLite file. The prototype assumes one API worker. Local operators can issue new demo codes or change files, and the audit trail is resettable.

Explicit denials take priority over low risk and human review. An approval records one specific simulated effect. A later final-response refusal cannot undo an earlier committed specialist action. Each call is atomic, while a multi-agent chat may have partial results. Transport failures are surfaced without automatic write retries. When delivery is uncertain, check the audit and approvals before repeating a request.

Rules recognize specific text patterns and synthetic markers. A newly invented confidential phrase inside a nominally shareable document passed through in the evaluation. Quoting a blocked phrase can also cause a false refusal. Stronger document classification and broader independent evaluation are remaining work. A local stdio child runs with the user's OS permissions. The trust assumptions exclude a replaced executable, modified gateway, compromised OS or malicious local operator.
