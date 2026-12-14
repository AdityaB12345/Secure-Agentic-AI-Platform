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


class Login(StrictModel):
    code: ShortText


class Review(StrictModel):
    decision: Literal["approve", "reject"]


def bearer(request: Request) -> str:
    method, _, token = request.headers.get("authorization", "").partition(" ")
    return token if method.lower() == "bearer" and len(token) <= 4096 else ""


def create_app(db_path: Path = DEFAULT_DB, profile: str = "coordinator", limits: Limits = Limits()) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.assistant = Assistant(db_path, profile, limits=limits)
        yield

    app = FastAPI(title="AegisQX offline mock", lifespan=lifespan, docs_url=None, redoc_url=None)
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
        return app.state.assistant.run_authenticated(body, bearer(request))

    @app.get("/dashboard")
    def dashboard(request: Request):
        return app.state.assistant.security.dashboard(bearer(request))

    @app.post("/approvals/{review_id}")
    def review(review_id: UUID, body: Review, request: Request):
        return app.state.assistant.gateway.review(bearer(request), review_id.hex, body.decision == "approve")

    return app


app = create_app()
