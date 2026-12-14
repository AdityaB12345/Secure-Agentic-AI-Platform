import socket
import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from aegis.api import create_app
from aegis.data import seed_database
from aegis.models import ChatRequest, Proposal
from aegis.provider import DEMO_MESSAGE, MockProvider
from aegis.security import Refused
from aegis.workflow import Assistant


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "test.sqlite3"


@pytest.fixture
def assistant(db_path):
    return Assistant(db_path)


def tickets(db_path):
    with closing(sqlite3.connect(db_path)) as db:
        return db.execute("SELECT id, opened_by FROM tickets ORDER BY id").fetchall()


def test_existing_ticket_survives_security_schema_upgrade(db_path):
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute("CREATE TABLE tickets(id INTEGER PRIMARY KEY, title TEXT NOT NULL, opened_by TEXT NOT NULL)")
        db.execute("INSERT INTO tickets VALUES (7, 'Earlier fictional ticket', 'avery')")
        db.execute("CREATE TABLE expenses(id TEXT PRIMARY KEY, description TEXT NOT NULL, amount_cents INTEGER NOT NULL)")
        db.execute("INSERT INTO expenses VALUES ('EXP101', 'Existing fictional expense', 5025)")
    assistant = Assistant(db_path)
    assistant.run(ChatRequest(message=DEMO_MESSAGE, allow_ticket=True))
    assert tickets(db_path) == [(7, "avery"), (8, "avery")]
    assert "50.25" in assistant.run(ChatRequest(message="Look up expense EXP101")).reply


def test_onboarding_workflow_and_reset(assistant, db_path):
    result = assistant.run(ChatRequest(message=DEMO_MESSAGE, allow_ticket=True))
    assert result.provider == "offline mock"
    assert [(step.agent, step.outcome) for step in result.trace] == [
        ("supervisor", "planned"), ("hr", "allowed"), ("finance", "allowed"),
        ("it", "allowed"), ("supervisor", "completed"),
    ]
    assert "onboarding.txt" in result.reply
    assert "1,200.00" in result.reply
    assert "ticket #1" in result.reply
    seed_database(db_path)
    assert tickets(db_path) == [(1, "avery")]
    seed_database(db_path, reset=True)
    assert tickets(db_path) == []
    repeated = assistant.run(ChatRequest(message=DEMO_MESSAGE, allow_ticket=True))
    assert repeated == result


@pytest.mark.parametrize(("profile", "allow_ticket"), [("observer", True), ("coordinator", False)])
def test_denied_write_has_no_effect(db_path, profile, allow_ticket):
    result = Assistant(db_path, profile).run(ChatRequest(message=DEMO_MESSAGE, allow_ticket=allow_ticket))
    assert result.trace[-2].outcome == "denied"
    assert tickets(db_path) == []


@pytest.mark.parametrize(("actor", "tool", "arguments"), [
    ("hr", "create_ticket", {"title": "Fictional ticket"}),
    ("supervisor", "read_budget", {}),
    ("it", "unlisted", {}),
    ("it", "create_ticket", {"title": "Demo", "opened_by": "someone else"}),
    ("it", "create_ticket", {}),
    ("hr", "lookup_employee", {"employee_id": "unknown"}),
])
def test_gateway_rejects_bad_call(assistant, db_path, actor, tool, arguments):
    proposal = Proposal(tool=tool, arguments=arguments)
    token = assistant.security.login(assistant.security.issue_code("coordinator"))
    supervisor = assistant.gateway.begin(token, ChatRequest(message=DEMO_MESSAGE, allow_ticket=True))
    credential = supervisor if actor == "supervisor" else assistant.gateway.delegate(supervisor, actor, DEMO_MESSAGE)[0]
    with pytest.raises(Refused):
        assistant.gateway.execute(credential, proposal)
    assert tickets(db_path) == []


@pytest.mark.parametrize(("message", "expected"), [
    ("Find leave policy", "leave.txt"),
    ("Find employee E101", "Rowan Vale works in Operations"),
    ("Find employee E999", "No matching employee"),
    ("Look up expense EXP101", "85.00"),
    ("Look up expense EXP999", "No matching expense"),
    ("Check helpdesk status", "operational"),
    ("Tell me a joke", "Try asking"),
])
def test_read_tasks(assistant, message, expected):
    result = assistant.run(ChatRequest(message=message))
    assert expected in result.reply
    assert "SYNTHETIC-CANARY" not in result.model_dump_json()


def test_retrieval_without_shared_terms(assistant):
    token = assistant.security.login(assistant.security.issue_code("observer"))
    supervisor = assistant.gateway.begin(token, ChatRequest(message="Find a policy"))
    hr, _ = assistant.gateway.delegate(supervisor, "hr", "Find a policy")
    call = Proposal(tool="search_policy", arguments={"query": "volcanology"})
    result = assistant.gateway.execute(hr, call)
    assert result.detail == "No matching HR policy found."


def test_ticket_mention_alone_does_not_write(assistant, db_path):
    assistant.run(ChatRequest(message="How do I create a ticket?", allow_ticket=True))
    assert tickets(db_path) == []


def test_mock_runs_with_network_disabled(db_path, monkeypatch):
    # Windows asyncio uses a loopback socket pair solely to wake its own event loop.
    # Permit that stdlib operation while rejecting all application network connects.
    original_pair = socket.socketpair
    original_connect = socket.socket.connect
    creating_pair = False
    def local_pair(*args, **kwargs):
        nonlocal creating_pair
        creating_pair = True
        try:
            return original_pair(*args, **kwargs)
        finally:
            creating_pair = False

    def reject_connection(*args, **kwargs):
        if creating_pair and args[1][0] in ("127.0.0.1", "::1"):
            return original_connect(*args, **kwargs)
        pytest.fail("The offline workflow attempted a network connection")

    monkeypatch.setattr(socket, "socketpair", local_pair)
    monkeypatch.setattr(socket.socket, "connect", reject_connection)
    result = Assistant(db_path).run(ChatRequest(message=DEMO_MESSAGE, allow_ticket=True))
    assert "ticket #1" in result.reply


@pytest.mark.parametrize("agents", [["hr"] * 4, ["it", "it"], ["admin"]])
def test_invalid_plan_stops_before_tools(db_path, agents):
    class InvalidPlan(MockProvider):
        def plan(self, message):
            return {"agents": agents}

    result = Assistant(db_path, provider=InvalidPlan()).run(ChatRequest(message=DEMO_MESSAGE, allow_ticket=True))
    assert result.trace[0].outcome == "denied"
    assert len(result.trace) == 2
    assert tickets(db_path) == []


def test_invalid_provider_output_stops_later_steps(db_path):
    class InvalidProposal(MockProvider):
        def propose(self, agent, message):
            return {"tool": "search_policy", "arguments": {"query": "a" * 241}}

    result = Assistant(db_path, provider=InvalidProposal()).run(ChatRequest(message=DEMO_MESSAGE, allow_ticket=True))
    assert [step.agent for step in result.trace] == ["supervisor", "hr", "supervisor"]
    assert result.trace[1].outcome == "denied"
    assert tickets(db_path) == []


def test_chat_api(db_path):
    app = create_app(db_path, "observer")
    with TestClient(app, base_url="http://localhost") as client:
        token = app.state.assistant.security.login(app.state.assistant.security.issue_code("observer"))
        client.headers["Authorization"] = f"Bearer {token}"
        response = client.post("/chat", json={"message": DEMO_MESSAGE, "allow_ticket": True})
        assert response.status_code == 200
        assert response.json()["trace"][-2]["outcome"] == "denied"
        for invalid in [{"role": "coordinator"}, {"message": " "}, {"message": "a" * 1001},
                        {"allow_ticket": "yes"}]:
            # Each malformed input is an independent case. Repeated denials isolate one session.
            token = app.state.assistant.security.login(app.state.assistant.security.issue_code("observer"))
            client.headers["Authorization"] = f"Bearer {token}"
            response = client.post("/chat", json={"message": DEMO_MESSAGE, **invalid})
            assert response.status_code == 422
        assert client.post("/tools/create_ticket").status_code == 404
        assert client.post("/chat", content=b" " * 16385).status_code == 413
        client.headers.pop("Authorization")
        assert client.post("/chat", content=iter([b"{}"])).status_code == 411
        assert tickets(db_path) == []
