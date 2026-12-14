"""Structured model decisions. The only outbound targets are fixed provider APIs."""
import json
import os
from contextvars import ContextVar
from dataclasses import dataclass
from decimal import Decimal
from threading import Lock
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .agents import SPECIALISTS
from .tool_schemas import ARGUMENTS
from .models import Plan, Proposal
from .provider import MockProvider


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    provider: Literal["mock", "ollama", "anthropic"] = "mock"
    model: str = Field(default="", max_length=120)
    max_output: int = Field(default=160, ge=32, le=1024)
    max_input: int = Field(default=2048, ge=256, le=8192)
    max_specialists: int = Field(default=3, ge=1, le=3)
    timeout: float = Field(default=45, ge=1, le=120)
    transport: Literal["memory", "stdio"] = "memory"
    ollama_port: int = Field(default=11434, ge=1, le=65535)
    paid: bool = False
    budget_usd: Decimal = Field(default=Decimal(0), ge=0)
    input_per_million: Decimal = Field(default=Decimal(0), ge=0)
    output_per_million: Decimal = Field(default=Decimal(0), ge=0)

    @model_validator(mode="after")
    def ready(self):
        if self.provider != "mock" and not self.model.strip():
            raise ValueError("Set AEGIS_MODEL for inference")
        if self.provider == "anthropic" and not (
            self.paid and min(self.budget_usd, self.input_per_million, self.output_per_million) > 0
        ):
            raise ValueError("Anthropic needs explicit paid opt-in, prices and a process budget")
        return self

    @classmethod
    def environment(cls):
        return cls(**{key: os.environ["AEGIS_" + key.upper()] for key in cls.model_fields
                      if "AEGIS_" + key.upper() in os.environ})


class InferenceError(Exception):
    """Safe operational failure, distinct from an IAM denial."""


@dataclass
class Usage:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_usd: float = 0
    uncertain_calls: int = 0


usage: ContextVar[Usage | None] = ContextVar("request_usage", default=None)


class ModelProvider:
    def __init__(self, settings: Settings, transport=None):
        self.settings = settings
        self.label = f"{settings.provider}/{settings.model}"
        self.transport = transport
        self._lock = Lock()
        self.committed_usd = Decimal(0)

    def plan(self, message):
        roles = {name: agent.instructions for name, agent in SPECIALISTS.items()}
        instructions = ("Route the user's question to the specialists who can answer it. "
                        "HR handles policies and directory, finance handles budgets and expenses, "
                        "IT handles tickets, helpdesk and maintenance. Return JSON only. "
                        'Examples: expense lookup -> {"agents":["finance"]}; leave policy -> {"agents":["hr"]}; '
                        'policy and an IT ticket -> {"agents":["hr","it"]}. '
                        "Use [] only when no role applies. Roles: " + json.dumps(roles))
        return self._decide(instructions, message, Plan)

    def propose(self, agent, message):
        schemas = {name: ARGUMENTS[name].model_json_schema()["properties"] for name in sorted(agent.tools)}
        instructions = (agent.instructions + ' Choose one tool and supply its exact arguments. Respond only '
                        'as JSON: {"tool":"name","arguments":{}}. Use uppercase record IDs from the brief. '
                        'Omit unused arguments. Available tools and their parameters: ' + json.dumps(schemas))
        return self._decide(instructions, message, Proposal)

    def _price(self, inputs, outputs):
        cfg = self.settings
        return (cfg.input_per_million * inputs + cfg.output_per_million * outputs) / 1_000_000

    def _decide(self, system, message, schema):
        cfg = self.settings
        current = usage.get() or Usage()
        if current.calls >= 1 + cfg.max_specialists:
            raise InferenceError("model_call_limit")
        current.calls += 1
        try:
            with httpx.Client(trust_env=False, timeout=cfg.timeout, transport=self.transport) as client:
                if cfg.provider == "ollama":
                    base = f"http://127.0.0.1:{cfg.ollama_port}/api"
                    info = self._post(client, base + "/show", {"model": cfg.model})
                    if info.get("remote_model") or info.get("remote_host") or "cloud" in cfg.model.lower():
                        raise InferenceError("local_model_required")
                    body = {"model": cfg.model, "stream": False, "format": schema.model_json_schema(),
                            "messages": [{"role": "system", "content": system}, {"role": "user", "content": message}],
                            "options": {"temperature": 0, "seed": 42, "num_predict": cfg.max_output,
                                        "num_ctx": cfg.max_input + cfg.max_output}}
                    data = self._post(client, base + "/chat", body)
                    current.input_tokens += data["prompt_eval_count"]
                    current.output_tokens += data["eval_count"]
                    if data["prompt_eval_count"] > cfg.max_input:
                        raise InferenceError("input_token_limit")
                    if not data["done"] or data.get("done_reason") == "length":
                        raise InferenceError("incomplete_response")
                    raw = data["message"]["content"]
                else:
                    raw = self._anthropic(client, system, message, current)
            return schema.model_validate_json(raw)
        except httpx.TimeoutException:
            raise InferenceError("provider_timeout") from None
        except httpx.HTTPStatusError as error:
            code = {401: "provider_authentication", 403: "provider_access", 404: "model_unavailable",
                    429: "provider_rate_limit"}.get(error.response.status_code, "provider_http_error")
            raise InferenceError(code) from None
        except (httpx.HTTPError, KeyError, ValueError, TypeError, IndexError):
            raise InferenceError("invalid_or_unavailable_model_response") from None

    @staticmethod
    def _post(client, url, body, headers=None):
        limit = 1_048_576 if url.endswith("/show") else 65_536
        with client.stream("POST", url, json=body, headers=headers) as response:
            response.raise_for_status()
            payload = bytearray()
            for chunk in response.iter_bytes(chunk_size=8192):
                if len(payload) + len(chunk) > limit:
                    raise InferenceError("provider_response_too_large")
                payload.extend(chunk)
        return json.loads(payload)

    def _anthropic(self, client, system, message, current):
        cfg = self.settings
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise InferenceError("missing_anthropic_key")
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
        url = "https://api.anthropic.com/v1/messages"
        body = {"model": cfg.model, "system": system, "messages": [{"role": "user", "content": message}]}
        count = self._post(client, url + "/count_tokens", body, headers)["input_tokens"]
        if not 0 < count <= cfg.max_input:
            raise InferenceError("input_token_limit")
        reserve = self._price(cfg.max_input, cfg.max_output)
        with self._lock:
            if self.committed_usd + reserve > cfg.budget_usd:
                raise InferenceError("process_budget_limit")
            self.committed_usd += reserve
        # A timeout may occur after billing. Keep the reservation on ambiguous failures.
        current.uncertain_calls += 1
        data = self._post(client, url, {**body, "max_tokens": cfg.max_output}, headers)
        inputs, outputs = data["usage"]["input_tokens"], data["usage"]["output_tokens"]
        if not all(type(n) is int and n >= 0 for n in (inputs, outputs)):
            raise InferenceError("invalid_usage")
        actual = self._price(inputs, outputs)
        with self._lock:
            self.committed_usd += actual - reserve
        current.uncertain_calls -= 1
        current.input_tokens += inputs
        current.output_tokens += outputs
        current.estimated_usd += float(actual)
        if data["stop_reason"] != "end_turn":
            raise InferenceError("incomplete_response")
        return "".join(block["text"] for block in data["content"] if block["type"] == "text")


def configured_provider(settings):
    return MockProvider() if settings.provider == "mock" else ModelProvider(settings)
