# Coding agent instructions

Read PROJECT_SPEC.md and PROGRESS.md before making changes. This repository is an educational, local-only prototype for an AegisQX internship. The project combines multi-agent orchestration, zero-trust IAM and LLM guardrails. The objective is a cohesive working prototype, not a production platform.

## Implementation standards
- Implement and run the code; do not stop at a plan or leave core functions as placeholders.
- Prefer short, straightforward Python functions, descriptive names, explicit control flow and minimal dependencies. Use comments for non-obvious logic and security decisions. Avoid unnecessary patterns and boilerplate.
- Make reasonable implementation decisions without asking unless blocked by a secret, paid action, permission or material scope change. Record important decisions in PROGRESS.md.
- Work inside this repository and its local virtual environment. Do not access unrelated files, real company data or external systems for security tests. Do not request unrestricted system access.
- Never commit credentials, local databases, raw sensitive logs or .env files. Use fictional data and mock administrative actions only. Keep Git remote private; do not push without the user's request.
- Do not use paid inference without explicit approval. The mock provider must run offline; label its results as mock, not real LLM performance. Never invent results, tests, citations or hours worked.
- Validate inputs, fail closed on authorization failures, and enforce policies in Python outside the LLM. Never trust model-supplied identity, role or approval claims. Do not use model text as executable code.
- Run relevant tests at each stage. Resolve regressions, report remaining limitations, and update PROGRESS.md with exact commands, actual outcomes and next steps. Preserve existing user changes.
- Keep setup simple on Windows PowerShell. Provide documented commands and a resettable, reproducible demo.
- Explain major components and their interactions in a beginner-friendly walkthrough. Document AI assistance accurately.
