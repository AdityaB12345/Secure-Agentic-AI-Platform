from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
Prompt = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, revalidate_instances="always")


class ChatRequest(StrictModel):
    message: Prompt
    allow_ticket: bool = False


class Plan(StrictModel):
    agents: list[Literal["hr", "finance", "it"]] = Field(max_length=3)


class Proposal(StrictModel):
    tool: ShortText
    arguments: dict[ShortText, ShortText] = Field(max_length=2)


class TraceEntry(StrictModel):
    agent: str
    action: str
    outcome: Literal["planned", "allowed", "denied", "completed", "require_approval", "isolated", "error"]
    detail: str
    transport: str = ""


class ChatResult(StrictModel):
    provider: ShortText
    user: str
    role: str
    reply: str
    trace: list[TraceEntry]
    usage: dict[str, int | float] = Field(default_factory=dict)
