"""Providers propose structured data. They receive no database handle or tools."""

import re
from typing import Protocol

from .agents import Agent, FINANCE, HR, IT
from .models import Plan, Proposal
from .policy import CREATE_TICKET

DEMO_MESSAGE = "Find the onboarding policy, check the equipment budget, and create an IT ticket."


class Provider(Protocol):
    label: str

    def plan(self, message: str) -> Plan: ...

    def propose(self, agent: Agent, message: str) -> Proposal: ...


class MockProvider:
    """Deterministic keyword routing with at most one action per specialist."""

    label = "offline mock"

    def plan(self, message: str) -> Plan:
        topics = {
            HR.name: r"\b(policy|policies|onboarding|leave|employee|directory)\b",
            FINANCE.name: r"\b(budgets?|expense)\b",
        }
        agents = [name for name, words in topics.items() if re.search(words, message, re.I)]
        if CREATE_TICKET.search(message) or re.search(r"\b(helpdesk|service)\b", message, re.I):
            agents.append(IT.name)
        return Plan(agents=agents)

    def propose(self, agent: Agent, message: str) -> Proposal:
        if agent == HR:
            if re.search(r"\b(employee|directory)\b", message, re.I):
                employee = re.search(r"\bE\d{3}\b", message, re.I)
                arguments = {"employee_id": employee[0].upper()} if employee else {}
                return Proposal(tool="lookup_employee", arguments=arguments)
            return Proposal(tool="search_policy", arguments={"query": message[:240]})
        if agent == FINANCE:
            if message.lower() == "submit demo expense exp101":
                return Proposal(tool="submit_expense", arguments={"expense_id": "EXP101"})
            if re.search(r"\bexpense\b", message, re.I):
                expense = re.search(r"\bEXP\d{3}\b", message, re.I)
                arguments = {"expense_id": expense[0].upper()} if expense else {}
                return Proposal(tool="lookup_expense", arguments=arguments)
            return Proposal(tool="read_budget", arguments={})
        if agent == IT:
            if message.lower() == "schedule demo helpdesk maintenance":
                return Proposal(tool="schedule_maintenance", arguments={"service": "helpdesk"})
            if CREATE_TICKET.search(message):
                title = "Prepare onboarding equipment" if "onboarding" in message.lower() else "Demo IT support request"
                return Proposal(tool="create_ticket", arguments={"title": title})
            return Proposal(tool="service_status", arguments={})
        raise ValueError("Unknown specialist")
