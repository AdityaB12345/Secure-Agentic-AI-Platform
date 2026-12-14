import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .data import DEFAULT_DB
from .models import ChatRequest, ChatResult, ShortText, StrictModel
from .security import Event, Identity, Limits, Refused, record
from .workflow import Assistant
from .inference import Settings
from .models import Proposal
from .mcp_tools import callback_port


class Login(StrictModel):
    code: ShortText


class Review(StrictModel):
    decision: Literal["approve", "reject"]


def bearer(request: Request) -> str:
    method, _, token = request.headers.get("authorization", "").partition(" ")
    return token if method.lower() == "bearer" and len(token) <= 4096 else ""


def create_app(db_path: Path = DEFAULT_DB, profile: str = "coordinator", limits: Limits = Limits(),
               settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.environment()
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.assistant = Assistant(db_path, profile, limits=limits, settings=settings)
        yield

    app = FastAPI(title="AegisQX local enterprise assistant", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.exception_handler(Refused)
    async def refused(request, error):
        return JSONResponse({"detail": error.event.reasons}, status_code=error.status)

    def invalid_request(request, status, reason):
        security = app.state.assistant.security
        try:
            with security.transaction() as db:
                token = bearer(request)
                if token:
                    human = security.identity(db, token, "human")
                    security.check(db, human, "validate", "http_request", reason)
                else:
                    record(db, Event(Identity(), "validate", "http_request", "denied", reason, 40))
        except Refused as error:
            if error.event.decision == "isolated":
                return JSONResponse({"detail": "session_isolated"}, status_code=403)
        return JSONResponse({"detail": reason}, status_code=status)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, error):
        return invalid_request(request, 422, "invalid_request")

    @app.middleware("http")
    async def limit_body(request: Request, call_next):
        if request.method == "POST":
            size = request.headers.get("content-length", "")
            if "transfer-encoding" in request.headers or not size.isascii() or not size.isdecimal():
                return invalid_request(request, 411, "fixed_length_required")
            if len(size) > 5 or int(size) > 16384:
                return invalid_request(request, 413, "body_too_large")
        return await call_next(request)

    @app.post("/sessions")
    def login(body: Login):
        return {"token": app.state.assistant.security.login(body.code)}

    @app.delete("/sessions/current")
    def logout(request: Request):
        app.state.assistant.security.logout(bearer(request))
        return {"status": "closed"}

    @app.post("/chat", response_model=ChatResult)
    def chat(body: ChatRequest, request: Request):
        socket_address = request.scope.get("server")
        port = socket_address[1] if socket_address and socket_address[0] == "127.0.0.1" else None
        marker = callback_port.set(port)
        try:
            return app.state.assistant.run_authenticated(body, bearer(request))
        finally:
            callback_port.reset(marker)

    @app.get("/dashboard")
    def dashboard(request: Request):
        report = app.state.assistant.security.dashboard(bearer(request))
        return {**report, "provider": app.state.assistant.provider.label, "mcp": settings.transport}

    @app.get("/evaluation")
    def evaluation(request: Request):
        security = app.state.assistant.security
        with security.transaction() as db:
            human = security.identity(db, bearer(request), "human")
            security.check(db, human, "evaluation", "published_metrics")
        root = Path(__file__).resolve().parents[1] / "evaluation" / "results"
        artifacts = {"software": root / "all" / "summary.json", "ollama": root / "ollama.json",
                     "anthropic": root / "anthropic.json"}
        return {name: json.loads(path.read_text(encoding="utf-8")) for name, path in artifacts.items()
                if path.is_file()}

    if settings.transport == "stdio":
        @app.post("/internal/mcp/call")
        async def mcp_call(body: Proposal, request: Request):
            # Separate from the sync chat worker pool while that pool waits for stdio.
            import asyncio
            return await asyncio.to_thread(app.state.assistant.bound_tool, bearer(request), body, "stdio")

    @app.post("/approvals/{review_id}")
    def review(review_id: UUID, body: Review, request: Request):
        return app.state.assistant.gateway.review(bearer(request), review_id.hex, body.decision == "approve")

    return app


app = create_app()
