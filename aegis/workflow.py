from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import ValidationError

from .agents import PROFILES, SPECIALISTS
from .data import DEFAULT_DB, POLICIES, seed_database
from .gateway import ToolGateway, USERS
from .models import ChatRequest, ChatResult, Plan, Proposal, TraceEntry
from .provider import MockProvider, Provider
from .retrieval import PolicyIndex
from .security import Limits, Refused, Security


class State(TypedDict, total=False):
    request: ChatRequest
    supervisor: str
    remaining: list[str]
    trace: list[TraceEntry]
    reply: str


def refusal(error: Refused, actor: str, action: str):
    return TraceEntry(agent=actor, action=action, outcome=error.event.decision,
                      detail=f"Request withheld ({error.event.reasons}).")


class Assistant:
    def __init__(self, db_path: Path = DEFAULT_DB, profile: str = "coordinator",
                 provider: Provider | None = None, limits: Limits = Limits()):
        self.user = PROFILES[profile]
        self.provider = provider if provider is not None else MockProvider()
        seed_database(db_path)
        self.security = Security(db_path, limits)
        self.gateway = ToolGateway(self.security, PolicyIndex(POLICIES))
        graph = StateGraph(State)
        graph.add_node("supervise", self._supervise)
        graph.add_node("specialist", self._specialist)
        graph.add_node("summarize", self._summarize)
        graph.add_edge(START, "supervise")
        for node in ("supervise", "specialist"):
            graph.add_conditional_edges(node, self._next, ["specialist", "summarize"])
        graph.add_edge("summarize", END)
        self.graph = graph.compile()

    @staticmethod
    def _next(state: State) -> str:
        return "specialist" if state["remaining"] else "summarize"

    def _supervise(self, state: State) -> dict:
        try:
            plan = Plan.model_validate(self.provider.plan(state["request"].message))
            if len(plan.agents) != len(set(plan.agents)):
                raise ValueError("Repeated specialist")
        except ValueError:
            try:
                self.gateway.invalid_proposal(state["supervisor"], "plan")
            except Refused as error:
                return {"remaining": [], "trace": [refusal(error, "supervisor", "plan")]}
        detail = ", ".join(plan.agents) or "No matching specialist."
        entry = TraceEntry(agent="supervisor", action="delegate", outcome="planned", detail=detail)
        return {"remaining": plan.agents, "trace": [entry]}

    def _specialist(self, state: State) -> dict:
        actor, *remaining = state["remaining"]
        message = state["request"].message
        try:
            token, brief = self.gateway.delegate(state["supervisor"], actor, message)
            try:
                proposal = Proposal.model_validate(self.provider.propose(SPECIALISTS[actor], brief))
            except ValidationError:
                self.gateway.invalid_proposal(token, "propose")
            entry = self.gateway.execute(token, proposal)
        except Refused as error:
            entry = refusal(error, actor, error.event.action)
        if entry.outcome != "allowed":
            remaining = []
        return {"remaining": remaining, "trace": [*state["trace"], entry]}

    def _summarize(self, state: State) -> dict:
        entries = state["trace"]
        lines = [f"{e.agent.upper()} ({e.outcome}): {e.detail}" for e in entries if e.outcome != "planned"]
        reply = "\n\n".join(lines) or "Try asking about an HR policy, employee, budget, helpdesk, or ticket."
        if entries[-1].outcome == "isolated":
            # No more processing or release of earlier resource results after isolation.
            return {"reply": entries[-1].detail, "trace": [entries[-1]]}
        self.gateway.finish(state["supervisor"], reply, entries)
        done = TraceEntry(agent="supervisor", action="summarize", outcome="completed",
                          detail="Returned the workflow result.")
        return {"reply": reply, "trace": [*entries, done]}

    def run_authenticated(self, request: ChatRequest, token: str) -> ChatResult:
        with self.security.transaction() as db:
            user = USERS[self.security.identity(db, token, "human").user]
        with tracing_context(enabled=False):
            try:
                supervisor = self.gateway.begin(token, request)
                state = self.graph.invoke({"request": request, "supervisor": supervisor},
                                          config={"recursion_limit": 8})
                reply, trace = state["reply"], state["trace"]
            except Refused as error:
                entry = refusal(error, error.event.identity.actor, error.event.action)
                reply, trace = entry.detail, [entry]
        return ChatResult(provider=self.provider.label, user=user.name, role=user.role, reply=reply, trace=trace)

    def run(self, request: ChatRequest) -> ChatResult:
        """Trusted local CLI entry point. HTTP callers must present their own session."""
        token = self.security.login(self.security.issue_code(self.user.role))
        try:
            return self.run_authenticated(request, token)
        finally:
            try:
                self.security.logout(token)
            except Refused:
                pass  # An isolated or expired session is already unusable.
