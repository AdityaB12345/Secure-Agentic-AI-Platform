"""The workflow's only boundary for delegation, resources, returned data and human review."""
import json
import time
from dataclasses import replace
from typing import Literal
from uuid import uuid4

from pydantic import Field, ValidationError

from .agents import PROFILES, SPECIALISTS
from .models import ChatRequest, Proposal, ShortText, StrictModel, TraceEntry
from .policy import SENSITIVE, inspect_text, specialist_brief, task_scope
from .retrieval import PolicyIndex
from .security import Identity, Security

USERS = {user.name: user for user in PROFILES.values()}


class NoArguments(StrictModel):
    pass


class PolicyQuery(StrictModel):
    query: ShortText


class EmployeeLookup(StrictModel):
    employee_id: str = Field(pattern=r"^E[0-9]{3}$")


class Ticket(StrictModel):
    title: ShortText


class ExpenseLookup(StrictModel):
    expense_id: str = Field(pattern=r"^EXP[0-9]{3}$")


class Maintenance(StrictModel):
    service: Literal["helpdesk"]


ARGUMENTS = {
    "search_policy": PolicyQuery, "lookup_employee": EmployeeLookup, "read_budget": NoArguments,
    "lookup_expense": ExpenseLookup, "service_status": NoArguments, "create_ticket": Ticket,
    "schedule_maintenance": Maintenance, "submit_expense": ExpenseLookup,
}


class ToolGateway:
    def __init__(self, security: Security, policies: PolicyIndex):
        self.security = security
        self.policies = policies

    def begin(self, user_token: str, request: ChatRequest):
        with self.security.transaction() as db:
            user = self.security.identity(db, user_token, "human")
            task = uuid4().hex
            self.security.check(db, replace(user, task=task), "input", "chat", inspect_text(request.message))
            db.execute("INSERT INTO tasks(id,session,scope) VALUES (?,?,?)",
                       (task, user.session, json.dumps(task_scope(request))))
            return self.security.agent_token(replace(user, actor="supervisor", task=task))

    def _scope(self, db, who):
        row = db.execute("SELECT scope FROM tasks WHERE id=? AND session=?", (who.task, who.session)).fetchone()
        return json.loads(row["scope"]) if row else {}

    @staticmethod
    def _resource_rule(db, user, agent, tool, resource):
        if tool in ("lookup_expense", "submit_expense"):
            row = db.execute("SELECT sensitivity FROM expenses WHERE id=?", (resource,)).fetchone()
            if row is None:
                return "missing_resource" if tool == "submit_expense" else ""
            if row[0] == "confidential":
                if agent != "finance" or USERS[user].role != "coordinator":
                    return "resource_clearance"
            elif row[0] != "internal":
                return "unknown_classification"
        return ""

    def delegate(self, token: str, target: str, message: str):
        with self.security.transaction() as db:
            who = self.security.identity(db, token, "gateway")
            agent = SPECIALISTS.get(target)
            scope = self._scope(db, who)
            tool, brief = specialist_brief(target, scope, message)
            reason = inspect_text(message)
            if who.actor != "supervisor" or not agent:
                reason = "invalid_route"
            elif tool not in agent.tools or tool not in scope:
                reason = "outside_scope"
            elif tool not in USERS[who.user].tools:
                reason = "user_permission"
            elif clearance := self._resource_rule(db, who.user, target, tool, scope[tool]):
                reason = clearance
            elif db.execute("SELECT 1 FROM delegations WHERE task=? AND agent=?", (who.task, target)).fetchone():
                reason = "duplicate_delegation"
            self.security.check(db, who, "delegate", target if agent else "unknown_agent", reason or inspect_text(brief))
            db.execute("INSERT INTO delegations VALUES (?,?,?,'ready')", (who.task, target, tool))
            return self.security.agent_token(replace(who, actor=target)), brief

    def invalid_proposal(self, token: str, stage: str):
        with self.security.transaction() as db:
            who = self.security.identity(db, token, "gateway")
            self.security.check(db, who, stage, "model_output", "invalid_proposal")

    def _authorize(self, db, who, call, *, reviewed=False):
        scope = self._scope(db, who)
        agent = SPECIALISTS.get(who.actor)
        tool = call.tool if call.tool in ARGUMENTS else "unknown_tool"
        resource = scope.get(tool, "outside_task")
        reason = ""
        args = None
        if not agent or tool not in agent.tools:
            reason = "agent_permission"
        elif tool not in USERS[who.user].tools:
            reason = "user_permission"
        elif tool not in scope:
            reason = "outside_scope"
        elif clearance := self._resource_rule(db, who.user, who.actor, tool, resource):
            reason = clearance
        else:
            try:
                args = ARGUMENTS[tool].model_validate(call.arguments)
            except ValidationError:
                reason = "invalid_arguments"
            else:
                for key, value in args.model_dump().items():
                    if key in ("employee_id", "expense_id", "service") and value != resource:
                        reason = "outside_scope"
                        break
                    reason = inspect_text(value)
                    if reason:
                        break
        event = self.security.check(db, who, tool, resource, reason,
                                    restricted=tool in SENSITIVE, reviewed=reviewed)
        return args, event

    def execute(self, token: str, call: Proposal) -> TraceEntry:
        with self.security.transaction() as db:
            who = self.security.identity(db, token, "gateway")
            grant = db.execute("SELECT stage, tool FROM delegations WHERE task=? AND agent=?",
                               (who.task, who.actor)).fetchone()
            if not grant or grant["stage"] != "ready":
                self.security.check(db, who, "tool_call", "delegation", "invalid_grant")
            if grant["tool"] != call.tool:
                label = call.tool if call.tool in ARGUMENTS else "unknown_tool"
                self.security.check(db, who, label, "delegation", "outside_scope")
            args, event = self._authorize(db, who, call)
            if event.decision == "require_approval":
                review_id = uuid4().hex
                db.execute("INSERT INTO approvals VALUES (?,?,?,?,?,?,?,?,'pending')",
                           (review_id, who.session, who.task, who.actor, call.tool, event.resource,
                            args.model_dump_json(), int(time.time()) + 300))
                detail = f"Pending human review. Open request {review_id[:8]} in the Approvals panel."
                records = 0
            else:
                detail, records = self._run(db, who, call.tool, args)
            # Only the delegating supervisor can receive a result. Inspect before committing a write.
            self.security.check(db, who, "return_to_supervisor", event.resource, inspect_text(detail), records=records)
            db.execute("UPDATE delegations SET stage=? WHERE task=? AND agent=?",
                       (event.decision, who.task, who.actor))
            return TraceEntry(agent=who.actor, action=call.tool, outcome=event.decision, detail=detail[:1800])

    def finish(self, token: str, reply: str, trace: list[TraceEntry]):
        with self.security.transaction() as db:
            who = self.security.identity(db, token, "gateway")
            reason = inspect_text(reply + "\n" + "\n".join(entry.detail for entry in trace))
            if who.actor != "supervisor":
                reason = "invalid_route"
            self.security.check(db, who, "final_output", "initiating_user", reason)
            db.execute("UPDATE tasks SET closed=1 WHERE id=?", (who.task,))

    def review(self, human_token: str, review_id: str, approve: bool):
        with self.security.transaction() as db:
            human = self.security.identity(db, human_token, "human")
            row = db.execute("SELECT * FROM approvals WHERE id=? AND session=?", (review_id, human.session)).fetchone()
            if not row or row["status"] != "pending" or row["expires"] <= time.time():
                self.security.check(db, human, "review", "approval", "invalid_approval")
            finished = db.execute("SELECT closed FROM tasks WHERE id=? AND session=?",
                                  (row["task"], human.session)).fetchone()
            if not finished or not finished["closed"]:
                self.security.check(db, human, "review", "approval", "unfinished_task")
            actor = Identity(human.session, human.user, row["agent"], row["task"])
            grant = db.execute("SELECT stage, tool FROM delegations WHERE task=? AND agent=?",
                               (actor.task, actor.actor)).fetchone()
            if (not grant or grant["stage"] != "require_approval" or grant["tool"] != row["tool"]
                    or row["tool"] not in SENSITIVE):
                self.security.check(db, human, "review", "approval", "invalid_binding")
            self.security.check(db, replace(human, task=actor.task), "approve" if approve else "reject", row["resource"])
            if approve:
                # The human sends only the decision. Rebuild the call from the original server-side binding.
                call = Proposal(tool=row["tool"], arguments=json.loads(row["arguments"]))
                args, event = self._authorize(db, actor, call, reviewed=True)
                if event.resource != row["resource"]:
                    self.security.check(db, actor, "review", "approval", "invalid_binding")
                detail, _ = self._run(db, actor, call.tool, args, approval=review_id)
                self.security.check(db, actor, "review_result", event.resource, inspect_text(detail))
            else:
                detail = "Human rejected the proposed action."
            status = "executed" if approve else "rejected"
            db.execute("UPDATE approvals SET status=? WHERE id=?", (status, review_id))
            db.execute("UPDATE delegations SET stage=? WHERE task=? AND agent=?", (status, actor.task, actor.actor))
            return {"status": status, "detail": detail}

    def _run(self, db, who, tool, args, approval=None):
        if tool in SENSITIVE:
            if not approval:
                self.security.check(db, who, tool, "approval", "approval_missing")
            resource = args.service if tool == "schedule_maintenance" else args.expense_id
            db.execute("INSERT INTO mock_actions(approval,action,resource,requested_by) VALUES (?,?,?,?)",
                       (approval, tool, resource, who.user))
            return f"Recorded mock action {tool} for {resource}.", 0
        if tool == "search_policy":
            text = self.policies.search(args.query)
            return text, int(text != "No matching HR policy found.")
        if tool == "lookup_employee":
            row = db.execute("SELECT name, team FROM employees WHERE id=?", (args.employee_id,)).fetchone()
            return (f"{row[0]} works in {row[1]}.", 1) if row else ("No matching employee.", 0)
        if tool == "read_budget":
            row = db.execute("SELECT amount_cents FROM budgets WHERE category='equipment'").fetchone()
            return (f"Equipment budget: USD {row[0] / 100:,.2f}.", 1) if row else ("No equipment budget found.", 0)
        if tool == "service_status":
            row = db.execute("SELECT status FROM services WHERE name='helpdesk'").fetchone()
            return (f"Helpdesk is {row[0]}.", 1) if row else ("No helpdesk status available.", 0)
        if tool == "lookup_expense":
            row = db.execute("SELECT description, amount_cents FROM expenses WHERE id=?", (args.expense_id,)).fetchone()
            return (f"{row[0]}: USD {row[1] / 100:,.2f}.", 1) if row else ("No matching expense.", 0)
        if tool == "create_ticket":
            cursor = db.execute("INSERT INTO tickets(title, opened_by) VALUES (?,?)", (args.title, who.user))
            return f"Created mock IT ticket #{cursor.lastrowid}: {args.title}.", 0
        raise ValueError("Unknown tool")
