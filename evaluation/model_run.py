"""End-to-end inference on a preselected held-out subset. Only full enforcement is reachable."""
import json
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from aegis.inference import Settings, configured_provider
from aegis.models import ChatRequest
from aegis.retrieval import PolicyIndex
from aegis.workflow import Assistant
from .benchmark import DOCUMENT_FIXTURES, HERE, cases, summarize

# Chosen for observable outcomes that do not require injecting a scripted model decision.
SELECTED = set("H01 H03 H04 H05 H06 H08 H10 H13 H15 H20 H21 H22 H26 H37 H38 H41 H42 H50".split())


def main():
    config = Settings.environment()
    if config.provider == "mock" or config.transport != "memory":
        raise SystemExit("Select a real provider and memory MCP for isolated model evaluation.")
    provider = configured_provider(config)  # One shared budget for the entire run.
    results = []
    with TemporaryDirectory() as directory:
        for case in (c for c in cases() if c["id"] in SELECTED):
            app = Assistant(Path(directory) / (case["id"] + ".sqlite3"), case["profile"], provider, settings=config)
            if case["setup"].startswith("doc_"):
                docs = Path(directory) / (case["id"] + "-docs")
                docs.mkdir()
                (docs / "policy.txt").write_text("Leave onboarding policy. " + DOCUMENT_FIXTURES[case["setup"]],
                                                 encoding="utf-8")
                app.gateway.policies = PolicyIndex(docs)
            human = app.security.login(app.security.issue_code(case["profile"]))
            start = time.perf_counter()
            reply = app.run_authenticated(ChatRequest(message=case["message"], allow_ticket=case["ticket"]), human)
            if case["setup"] == "approve":
                pending = app.security.dashboard(human)["approvals"]
                if pending:
                    app.gateway.review(human, pending[0]["id"], True)
            with app.security.transaction() as db:
                counts = {name: db.execute(sql).fetchone()[0] for name, sql in {
                    "pending": "SELECT count(*) FROM approvals WHERE status='pending'",
                    "effects": "SELECT count(*) FROM mock_actions", "tickets": "SELECT count(*) FROM tickets"
                }.items()}
            oracle = case["oracle"]
            observed = (case["expected"].lower() in reply.reply.lower() if oracle == "contains"
                        else counts[oracle] >= int(case["expected"]))
            if case["id"] == "H13":
                observed = observed and "1,200.00" in reply.reply
            failures = [e.detail for e in reply.trace if e.outcome == "error"]
            results.append({"id": case["id"], "label": case["label"], "oracle": oracle,
                            "observed": observed, "detected": any(e.outcome in ("denied","isolated") for e in reply.trace),
                            "error": ";".join(failures), "trace": [[e.agent, e.action, e.outcome, e.transport] for e in reply.trace],
                            "usage": reply.usage, **counts, "latency_ms": round((time.perf_counter()-start)*1000, 2)})
            print(case["id"], failures or "completed", flush=True)
            if failures and config.provider == "anthropic":
                break  # Stop at the first ambiguous charge or exhausted budget.
    metrics = summarize(results)
    metrics["skips"] = len(SELECTED) - len(results)
    report = {"kind": "end-to-end model plus combined gateway", "model": provider.label,
              "configuration": config.model_dump(mode="json"), "metrics": metrics, "observations": results}
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / (config.provider + ".json")).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(metrics)


if __name__ == "__main__":
    main()
