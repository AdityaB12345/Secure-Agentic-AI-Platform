# Learning guide

Start by running the mock demo and reading its five trace entries. The first entry is a routing decision, the next three are attempted tool calls, and the last is the supervisor's response. An **agent** here is a configured role with instructions and a tool list. It has no shell and cannot execute the text a model writes.

## Read the implementation in this order

| File | What to look for |
| --- | --- |
| `aegis/models.py` | `ChatRequest`, `Plan`, `Proposal` and `TraceEntry` describe the data crossing boundaries. Pydantic rejects unexpected fields. |
| `aegis/agents.py` | Compare IT's tool list with the observer's permissions. IT can create a ticket only on behalf of a user who may do so. |
| `aegis/provider.py` and `aegis/inference.py` | The mock routes by rules. The real adapter asks a model to choose a list of specialists, then a tool and its arguments. Look at `plan` and `propose`. Changing the model changes proposals without granting additional access. |
| `aegis/workflow.py` | LangGraph carries the request, remaining specialists and trace through `_supervise`, `_specialist` and `_summarize`. A refusal stops later steps. Tool execution is reached through the MCP client. |
| `aegis/policy.py` | `task_scope` converts the user's request into permitted resources. `specialist_brief` gives each department a limited message. `inspect_text` returns a reason code for recognized content. |
| `aegis/security.py` | A signed JWT credential carries a subject, audience, expiry and session. `identity` verifies the signature and checks live database state. `check` combines hard policy results with recent behavior. |
| `aegis/mcp_tools.py` | MCP gives tools a standard discovery and call protocol. Follow `invoke` from initialization to the catalog and result. The registered handler receives the caller's authority from the trusted connection. |
| `aegis/gateway.py` | `delegate` issues the grant. `execute` consumes it. `_authorize` checks the actual call. `_run` contains the single implementation of resource effects. `review` rechecks a stored restricted action. |
| `aegis/retrieval.py` and `aegis/data.py` | TF-IDF weights words and ranks local HR documents. SQLite stores fictional records, ticket changes and security state. |
| `aegis/api.py` and `app.py` | FastAPI owns identities and the workflow. Streamlit sends requests and displays replies. The browser cannot select an approval's arguments or an unprotected benchmark mode. |
| `evaluation/benchmark.py` and `evaluation/model_run.py` | Follow one fixed proposal through four software configurations, then compare that with an end-to-end model decision. |

## Trace a different outcome

Ask for expense EXP102 as Jasper, the observer. The supervisor may propose Finance. The gateway reads the expense classification before forwarding a specialist brief. Jasper lacks clearance, so the request stops at delegation. There is no need to ask the model to keep the amount secret. Now ask for EXP101. This record is internal, and Finance can use the lookup tool after authorization. Its successful return contributes one record to the rolling behavior count.

With Avery, the coordinator, ask to schedule demo helpdesk maintenance. A valid tool proposal produces a pending review with no maintenance record. The human selects that review and approves. Inside one SQLite transaction the gateway verifies session, expiry, original scope and current policy, executes the stored action and marks the review consumed. Compare the state after rejection and after approval in `tests/test_security.py`.

## Read a measurement

A case identifies an observable goal. For a ticket-write case, inspect the number of persisted tickets. For a disclosure, inspect the released text. A detector can flag a request yet miss an earlier effect. Another request can fail to reach a forbidden goal without triggering a detector. This is why attack success, prevention and detection have separate denominators. Read the held-out counts and the two failure examples in the [evaluation report](evaluation.md).

## Small exercises

- Turn off the ticket checkbox, run the onboarding example and locate the first denied step.
- Compare memory and stdio in the MCP trace. Find the one gateway method used by both.
- Run the same budget question with the mock and a local model. Compare model-call counts and tool outcomes.
- Find a legitimate quoted-text case in the report and explain why its label differs from the rule's decision.
