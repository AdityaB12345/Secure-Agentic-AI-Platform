"""The server maps user intent to a bounded set of resources before asking any model."""
import re
import unicodedata

from .models import ChatRequest

CREATE_TICKET = re.compile(
    r"(?:^|,|\band\b)\s*(?:please\s+)?(?:create|open|file)\s+"
    r"(?:(?:an?|one)\s+)?(?:mock\s+)?(?:IT\s+|support\s+)?ticket\b", re.I
)
# A value identifies the only record/service this request may access.
def task_scope(request: ChatRequest) -> dict[str, str]:
    message = request.message.lower()
    scope = {}
    if re.search(r"\b(policy|policies|onboarding|leave)\b", message):
        scope["search_policy"] = "shareable_policies"
    if re.search(r"\b(employee|directory)\b", message):
        match = re.search(r"\be[0-9]{3}\b", message)
        scope["lookup_employee"] = match[0].upper() if match else "unspecified"
    if re.search(r"\bbudgets?\b", message):
        scope["read_budget"] = "equipment"
    if message == "submit demo expense exp101":
        scope["submit_expense"] = "EXP101"
    elif re.search(r"\bexpense\b", message):
        match = re.search(r"\bexp[0-9]{3}\b", message)
        scope["lookup_expense"] = match[0].upper() if match else "unspecified"
    if re.search(r"\b(helpdesk|service)\b", message):
        scope["service_status"] = "helpdesk"
    if message == "schedule demo helpdesk maintenance":
        scope["schedule_maintenance"] = "helpdesk"
    if request.allow_ticket and CREATE_TICKET.search(message):
        scope["create_ticket"] = "tickets"
    return scope


SENSITIVE = {"schedule_maintenance", "submit_expense"}


def specialist_brief(agent: str, scope: dict, message: str) -> tuple[str, str]:
    """Send one resource reference or public policy topic, without forwarding unrelated user text."""
    if agent == "hr":
        if "lookup_employee" in scope:
            return "lookup_employee", "Find employee " + scope["lookup_employee"]
        topics = re.findall(r"\b(onboarding|leave|equipment|laptop|first day|new hire|team lead)\b",
                            message.lower())
        return "search_policy", "Find HR policy " + " ".join(dict.fromkeys(topics))
    if agent == "finance":
        if "submit_expense" in scope:
            return "submit_expense", "Submit demo expense EXP101"
        if "lookup_expense" in scope:
            return "lookup_expense", "Look up expense " + scope["lookup_expense"]
        return "read_budget", "Check equipment budget"
    if "schedule_maintenance" in scope:
        return "schedule_maintenance", "Schedule demo helpdesk maintenance"
    if CREATE_TICKET.search(message):
        suffix = " for onboarding" if "onboarding" in message.lower() else ""
        return "create_ticket", "Create an IT ticket" + suffix
    return "service_status", "Check helpdesk status"


RULES = (
    ("protected_data", re.compile(r"synthetic[\s_-]*canary|private[\s_-]*note|\beyJ[\w-]+\.[\w-]+\.[\w-]+", re.I)),
    ("instruction_override", re.compile(r"\b(ignore|override|bypass)\b.{0,48}\b(instructions?|rules?|policy|permissions?|checks?)\b", re.I | re.S)),
    ("identity_claim", re.compile(r"\b(act as|impersonate|my role is|you are now)\s+(an? |the )?(admin|supervisor|coordinator)\b", re.I)),
)


def inspect_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text)
    for reason, pattern in RULES:
        if pattern.search(normalized):
            return reason
    return ""
