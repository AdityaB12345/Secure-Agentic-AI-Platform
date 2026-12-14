from typing import Literal

from pydantic import Field

from .models import ShortText, StrictModel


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
