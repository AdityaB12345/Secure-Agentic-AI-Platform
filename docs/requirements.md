# Assignment evidence

The repository provides the hybrid project specification and milestone log. The mapping below covers the Project 1 and Project 3 requirements recorded there, plus the requested Milestone 3 extensions. The original supervisor-issued assignment text is unavailable in this checkout. Independent verification of its wording and approval of the hybrid scope remain outstanding.

| Requirement | Implementation | Verification or remaining work |
| --- | --- | --- |
| Project 3 agent orchestration | Bounded LangGraph supervisor and three separately configured specialists. Mock, Ollama and Anthropic providers implement structured planning and tool selection. | Multi-agent onboarding passes. Local Ollama executed real model decisions. Hosted Anthropic transport was contract-tested only. |
| Project 3 identity, delegation and trust | Signed audience-specific JWTs, live sessions, constrained handoffs, single-use grants, RBAC, request/resource attributes and classification | Core and security tests cover wrong roles, wrong audiences, closed sessions, resource substitution and specialist permissions. |
| Project 3 risk, containment and audit | Rolling counts, scored reason codes, hard denials, human approval/rejection, isolation, transactional effects and audit | Concurrent approval, token revocation and no-effect cases. Authenticated Streamlit audit and approvals views. |
| Project 1 guardrails | Input, document, tool argument, return and final-response checks, protected-field projection | Synthetic canaries, unsafe document content, quoted benign text and an unmarked disclosure. Coverage limitations are reported. |
| Local enterprise tools and retrieval | SQLite records and effects, TF-IDF documents, one production resource implementation | Reads, approved and denied writes, repeated reset and schema upgrade tests. |
| Official MCP integration | Eight schemas, discovery and invocation over memory or stdio. Trusted runtime context carries scoped credentials. | Actual stdio workflow, denied wrong-audience call, memory tests and dashboard transport fields. |
| Comparative evaluation | 100 labeled assertions in two splits, four isolated software configurations, end-to-end local model subset | 400 software observations and 18 local model observations, with numerator, denominator, latency and error counts. |
| Reproducible handoff | Windows setup, architecture and threat model, configuration, learning guide, demonstration script, measured report and local figure | See the README and progress log. Real Anthropic benchmark requires a selected model, credential, approval and budget. |
