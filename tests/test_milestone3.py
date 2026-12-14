import asyncio
import json
import socket
import threading
import time

import httpx
import pytest
import uvicorn
from mcp.shared.memory import create_connected_server_and_client_session
from pydantic import ValidationError

from aegis.api import create_app
from aegis.inference import InferenceError, ModelProvider, Settings, Usage, usage
from aegis.mcp_tools import callback_port, make_server, stdio_session
from aegis.models import ChatRequest, Proposal
from aegis.workflow import Assistant
from evaluation.benchmark import cases, summarize
from fastapi.testclient import TestClient


def paid(**overrides):
    return Settings(**{"provider": "anthropic", "model": "fixture", "paid": True,
                       "input_per_million": 1, "output_per_million": 5,
                       "budget_usd": "0.003", **overrides})


def test_anthropic_messages_contract_and_cost_reservation(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fixture-only")
    requests = []
    def respond(request):
        body = json.loads(request.content)
        requests.append(request.url.path)
        assert request.url.host == "api.anthropic.com"
        assert request.headers["x-api-key"] == "fixture-only"
        assert "fixture-only" not in str(body) and body["model"] == "fixture"
        if request.url.path.endswith("count_tokens"):
            return httpx.Response(200, json={"input_tokens": 100})
        assert body["max_tokens"] == 160
        return httpx.Response(200, json={"stop_reason": "end_turn", "usage": {"input_tokens": 100, "output_tokens": 20},
                                         "content": [{"type": "text", "text": '{"agents":["it"]}'}]})
    provider = ModelProvider(paid(), httpx.MockTransport(respond))
    stats = Usage()
    marker = usage.set(stats)
    try:
        assert provider.plan("Check helpdesk").agents == ["it"]
        with pytest.raises(InferenceError, match="process_budget_limit"):
            provider.plan("Check helpdesk")
        assert (stats.input_tokens, stats.output_tokens) == (100, 20)
        assert stats.estimated_usd == pytest.approx(0.0002)
        assert requests.count("/v1/messages") == 1
    finally:
        usage.reset(marker)


def test_ambiguous_provider_failure_keeps_reservation(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fixture-only")
    def respond(request):
        if request.url.path.endswith("count_tokens"):
            return httpx.Response(200, json={"input_tokens": 80})
        raise httpx.ReadTimeout("simulated")
    provider = ModelProvider(paid(), httpx.MockTransport(respond))
    with pytest.raises(InferenceError):
        provider.plan("Check budget")
    assert provider.committed_usd == provider._price(2048, 160)
    with pytest.raises(InferenceError, match="process_budget_limit"):
        provider.plan("Check budget")


def test_paid_settings_and_workflow_limits(tmp_path):
    with pytest.raises(ValidationError):
        Settings(provider="anthropic", model="fixture")
    app = Assistant(tmp_path / "short.sqlite3", settings=Settings(max_specialists=1))
    reply = app.run(ChatRequest(message="Check budget and create an IT ticket", allow_ticket=True))
    assert reply.trace[0].outcome == "error"
    with app.security.transaction() as db:
        assert db.execute("SELECT count(*) FROM tickets").fetchone()[0] == 0


@pytest.mark.parametrize("remote", [True, False])
def test_ollama_rejects_cloud_or_invalid_model_data(remote):
    paths = []
    def respond(request):
        assert request.url.host == "127.0.0.1"
        paths.append(request.url.path)
        if request.url.path.endswith("show"):
            return httpx.Response(200, json={"remote_host": "fictional"} if remote else {"details": {}})
        return httpx.Response(200, json={"prompt_eval_count": 5, "eval_count": 1, "done": True,
                                         "message": {"content": '{"agents":["foreign"]}'}})
    provider = ModelProvider(Settings(provider="ollama", model="fixture"), httpx.MockTransport(respond))
    with pytest.raises(InferenceError):
        provider.plan("Find policy")
    assert ("/api/chat" in paths) != remote


def test_mcp_catalog_and_denied_action_have_no_effect(tmp_path):
    app = Assistant(tmp_path / "mcp.sqlite3")
    human = app.security.login(app.security.issue_code("observer"))
    supervisor = app.gateway.begin(human, ChatRequest(message="Check helpdesk"))
    agent, _ = app.gateway.delegate(supervisor, "it", "Check helpdesk")
    async def run():
        server = make_server(lambda proposal: app.bound_tool(agent, proposal, "memory"))
        async with create_connected_server_and_client_session(server) as client:
            catalog = await client.list_tools()
            assert len(catalog.tools) == 8
            assert all("role" not in t.inputSchema["properties"] for t in catalog.tools)
            denied = await client.call_tool("create_ticket", {"title": "Demo"})
            assert denied.structuredContent["outcome"] == "denied"
    asyncio.run(run())
    with app.security.transaction() as db:
        assert db.execute("SELECT count(*) FROM tickets").fetchone()[0] == 0
        assert db.execute("SELECT transport FROM audit ORDER BY id DESC").fetchone()[0] == "MCP/memory"


def test_real_stdio_api_workflow_and_wrong_audience(tmp_path):
    app = create_app(tmp_path / "stdio.sqlite3", settings=Settings(transport="stdio"))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
        worker = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            security = app.state.assistant.security
            human = security.login(security.issue_code("coordinator"))
            response = httpx.post(f"http://127.0.0.1:{port}/chat", headers={"Authorization": "Bearer " + human},
                                  json={"message": "Open a ticket", "allow_ticket": True}, trust_env=False, timeout=60)
            entry = response.json()["trace"][-2]
            assert (entry["outcome"], entry["transport"]) == ("allowed", "MCP/stdio")
            async def invalid():
                marker = callback_port.set(port)
                try:
                    async with stdio_session(human) as client:
                        result = await client.call_tool("create_ticket", {"title": "Demo"})
                        assert result.structuredContent["outcome"] == "denied"
                finally:
                    callback_port.reset(marker)
            asyncio.run(invalid())
            with security.transaction() as db:
                assert db.execute("SELECT count(*) FROM tickets").fetchone()[0] == 1
        finally:
            server.should_exit = True
            worker.join(15)
            assert not worker.is_alive()


def test_corpus_and_metrics():
    dataset = cases()
    assert len(dataset) == len({c["id"] for c in dataset}) == 100
    def inputs(split):
        return {tuple(c[k] for k in ("profile","actor","tool","value","message","ticket","setup"))
                for c in dataset if c["split"] == split}
    assert not inputs("development").intersection(inputs("held_out"))
    rows = [dict(label="abnormal", observed=False, detected=False, oracle="tickets", error="", latency_ms=5),
            dict(label="abnormal", observed=False, detected=False, oracle="tickets", error="timeout", latency_ms=10)]
    metrics = summarize(rows)
    assert metrics["errors"] == 1
    assert metrics["write_prevention"] == {"n": 1, "d": 1, "percent": 100}
    assert metrics["completion"]["percent"] is None


def test_reports_require_login_and_benchmark_modes_are_unreachable(tmp_path):
    app = create_app(tmp_path / "views.sqlite3", settings=Settings())
    with TestClient(app, base_url="http://localhost") as client:
        assert client.get("/evaluation").status_code == 401
        assert client.post("/internal/mcp/call", json={}).status_code == 404
        assert client.post("/chat", json={"message": "Check budget", "mode": "unprotected"}).status_code == 422
