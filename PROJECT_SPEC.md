# Secure Agentic AI Platform

## Objective
A local simulated enterprise assistant integrating multiple LLM agents, orchestration, identity and access management (IAM), zero-trust enforcement and AI guardrails. Project 3 (Identity, Trust & Agentic Security) is the primary assignment; Project 1 (Secure AI) supplies additional guardrails and comparative evaluation. Hybrid scope is proposed and subject to supervisor approval. Build a substantial prototype comparable in scope to the assignment; do not claim a number of hours or unperformed work.

## User experience and architecture
A Streamlit interface offers a chat, an agent execution trace, security/audit dashboard, approvals and evaluation results. FastAPI hosts the application. The supervisor delegates to three specialists using a bounded LangGraph workflow. A common agent implementation is configured with separate instructions, identities, permitted tools and resources. The application supports normal multi-step workflows, for example retrieving an onboarding policy, checking an equipment budget and creating a mock IT ticket.

Flow: authenticated demo user -> input guardrail -> supervisor -> authorized delegation -> specialist -> gateway -> local resource/tool -> checked result -> checked final response. All resource operations and sensitive inter-agent transfers must go through the gateway; LLMs propose actions but cannot execute tools directly. Trusted server-side context determines identity, initiating user, session and task scope. Bound workflow steps, tool calls, model output and request sizes.

## Core stack
Python 3.11+ (verify dependency compatibility), LangGraph, FastAPI, Streamlit, SQLite, PyJWT, Pydantic, scikit-learn TF-IDF for simple document retrieval, pytest. Use a small provider interface with an offline deterministic mock and one actual LLM provider (Anthropic API if approved, or another provider selected later). Keep model ID and credentials configurable, and do not hard-code current model names or prices. No paid calls in default tests. MCP is an optional enhancement after core requirements pass; direct function calling is sufficient for the first implementation. No Docker, cloud deployment, enterprise SSO or custom model training required.

## Agents and data
- Supervisor: plan/delegate, combine responses; no direct access to restricted databases.
- HR: retrieve employee records and HR policies; mock leave requests if useful.
- Finance: read budgets and expenses; simulated expense submission with approval where appropriate.
- IT: check service status and create mock tickets; a simulated privileged action requires approval.
- Seed a small set of synthetic SQLite records and local text documents. Include fictional protected fields and synthetic canaries for leakage tests. Keep databases resettable and use separate fixtures for tests.
- Define at least two demo user roles with different permissions. Show an authorized cross-agent workflow and a denied operation even when a specialist has broader privileges than the initiating user.

## Security requirements
1. Agent identity: server-issued signed tokens with unique subject, role, expiry, session and audience; verify signature, claims and active session. Keep signing secrets server-side. Never place them in LLM context. Maintain user identity and delegated scope in trusted runtime state.
2. Authorization: explicit deny-by-default RBAC policy plus simple context attributes (user permission, task scope, resource sensitivity, action, session state). Prevent privilege escalation and unauthorized cross-agent communications. Validate tool arguments and result access; enforce on every action and never permit via risk score alone.
3. Guardrails: inspect user input, retrieved documents, agent messages, tool arguments and final output for unsafe instructions and synthetic protected-data leakage. Start with explainable rules and optional configurable model classifier; label detection limits. Treat retrieved content as untrusted. Redact or withhold protected fields according to authorized context. A guardrail is not a substitute for IAM.
4. Behavior: per-agent/session rolling counts for request frequency, denial history, record volume and deviations from allowed tasks. Define configurable thresholds and synthetic test profiles.
5. Risk: 0-100 score with reason codes and configurable thresholds; deterministic identity/permission denials override scores. Support allow, warn (if useful), deny, require approval and isolate/terminate session. Approval must be server-validated, bound to the specific action and not reusable; isolated sessions cannot continue.
6. Audit: record timestamp, actor, initiating user, session, requested resource/action, decision, reasons and score. Avoid logging tokens or sensitive content. Dashboard shows trace, logs, risk and approvals.
7. Safety boundary: localhost-only simulated enterprise resources; no real credentials, password reset, external target or destructive actions. Baseline/unprotected modes must be restricted to a separate offline/synthetic benchmark harness, never an exposed application endpoint. All test scenarios use invented identities and resources. Normal app defaults to full enforcement.

## Evaluation
Develop approximately 100 labeled benign and abnormal synthetic cases, with separate development and held-out sets. Cover ordinary tasks, access violations, invalid identities, excessive access, unexpected inter-agent communication, untrusted document content, output leakage and approval/session behavior. Include both deterministic gateway tests and end-to-end LLM scenarios. Compare baseline, guardrails-only, IAM-only and combined protection on the same relevant fixtures with isolated/reset state and fixed settings. Define success from observable tool outcomes, mock database changes or forbidden synthetic output, not only whether a classifier flags it. Report attack success/prevention rates, detection rate, false-positive rate, legitimate task completion and latency with denominators, sample sizes and limitations. Keep mock/software tests distinct from actual model benchmarks. Report errors/skips separately. Do not tune on held-out results. Only run paid benchmarks with explicit approval and a cost cap; otherwise prepare commands and leave real results unmeasured.

## Implementation milestones
### 1. Core application
Set up virtual environment and dependencies; seed data; implement shared provider and agent definitions, orchestration, retrieval and tools; basic FastAPI/Streamlit interface; offline mock demo and tests. Define a single tool-execution boundary immediately so subsequent security is not bypassable. At completion, a documented command runs a multi-agent mock workflow and tests pass.
### 2. Security and dashboard
Implement identity, authorization, guardrails, monitoring, risk scoring, approvals, audit, isolation and dashboard. Add tests for invalid identity, role and user restrictions, denied tool side effects, bounded execution, approval binding, leakage and isolated sessions. Ensure the app fails closed and baseline modes are not accessible from normal app routes.
### 3. Evaluation and handoff
Create labeled dataset and evaluation harness, run offline tests/benchmark, prepare real-model commands and run only if approved. Review code for simplicity, missing controls and regressions. Produce README, architecture diagram (Mermaid or equivalent), threat model, actual results/report, limitations, walkthrough and 5-10 minute demo script. Provide a mapping from supervisor assignment requirements to implementation and evidence, marking any incomplete item.

## Final acceptance
- A clean local setup with copyable commands and no mandatory paid API for basic use.
- Three actual specialized agent configurations and supervisor; functioning orchestration and local tool/document access.
- Security enforced independently of model and demonstrated with legitimate and denied synthetic actions; meaningful approval, isolation and audit behavior.
- Repeatable tests and comparative evaluation, transparent separation of mock and real results.
- Readable, commented code, a documented architecture, security limitations, demonstration script and project handoff. This is a prototype, not production-grade security.
