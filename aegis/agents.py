"""Server-owned specialist definitions and permissions for invented demo users."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Agent:
    name: str
    instructions: str
    tools: frozenset[str]


SUPERVISOR = Agent("supervisor", "Delegate work and summarize returned results.", frozenset())
HR = Agent("hr", "Find shareable HR policies and public employee directory fields.",
           frozenset({"search_policy", "lookup_employee"}))
FINANCE = Agent("finance", "Read the equipment budget and fictional expense records.",
                frozenset({"read_budget", "lookup_expense", "submit_expense"}))
IT = Agent("it", "Check helpdesk status or open one fictional support ticket.",
           frozenset({"service_status", "create_ticket", "schedule_maintenance"}))
SPECIALISTS = {agent.name: agent for agent in (HR, FINANCE, IT)}

READ_TOOLS = frozenset({"search_policy", "lookup_employee", "read_budget", "lookup_expense", "service_status"})


@dataclass(frozen=True)
class DemoUser:
    name: str
    role: str
    tools: frozenset[str]


PROFILES = {
    "coordinator": DemoUser("avery", "coordinator", READ_TOOLS | {"create_ticket", "schedule_maintenance", "submit_expense"}),
    "observer": DemoUser("jasper", "observer", READ_TOOLS),
}
