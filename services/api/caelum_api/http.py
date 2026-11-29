"""Small request-handling helpers: auth resolution, validation and errors."""
from __future__ import annotations

import functools
import json
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, TypeVar

from pydantic import BaseModel, ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from .config import settings
from .db import Database, now_iso
from .security import limiter, token_hash

SESSION_COOKIE = "caelum_session"
M = TypeVar("M", bound=BaseModel)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: Any = None) -> None:
        self.status, self.code, self.message, self.details = status, code, message, details


def error_response(exc: ApiError) -> JSONResponse:
    body: dict[str, Any] = {"error": {"code": exc.code, "message": exc.message}}
    if exc.details is not None:
        body["error"]["details"] = exc.details
    return JSONResponse(body, status_code=exc.status)


def db(request: Request) -> Database:
    return request.app.state.db


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def parse(request: Request, model: type[M]) -> M:
    ctype = request.headers.get("content-type", "")
    if "application/json" not in ctype:
        raise ApiError(415, "unsupported_media_type", "Expected application/json")
    try:
        data = await request.json()
    except json.JSONDecodeError as exc:
        raise ApiError(400, "invalid_json", "Malformed JSON body") from exc
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise ApiError(422, "validation_error", "Some fields are invalid",
                       [{"field": ".".join(str(x) for x in e["loc"]), "message": e["msg"]} for e in exc.errors()]) from exc


def current_user(request: Request) -> dict | None:
    cached = getattr(request.state, "user", "unset")
    if cached != "unset":
        return cached
    token = request.cookies.get(SESSION_COOKIE)
    user = None
    if token:
        row = db(request).one(
            "SELECT u.*, s.expires_at AS session_expires FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?",
            (token_hash(token, settings.secret_key),))
        if row and row["session_expires"] > now_iso():
            user = row
    request.state.user = user
    return user


def require_user(request: Request) -> dict:
    user = current_user(request)
    if not user:
        raise ApiError(401, "unauthenticated", "Please sign in or continue as a guest.")
    return user


def require_role(request: Request, *roles: str) -> dict:
    user = require_user(request)
    if user["role"] not in roles:
        raise ApiError(403, "forbidden", "You do not have permission for this action.")
    return user


def rate_limit(request: Request, bucket: str, limit: int, window: float, key: str | None = None) -> None:
    if not limiter.allow(f"{bucket}:{key or client_ip(request)}", limit, window):
        raise ApiError(429, "rate_limited", "Too many requests. Please wait a moment and try again.")


Handler = Callable[[Request], Awaitable[Response]]


def endpoint(fn: Handler) -> Handler:
    @functools.wraps(fn)
    async def wrapper(request: Request) -> Response:
        try:
            return await fn(request)
        except ApiError as exc:
            return error_response(exc)
    return wrapper


def audit(request: Request, action: str, target: str | None = None, details: dict | None = None,
          actor: str | None = None) -> None:
    from .db import new_id

    user = current_user(request)
    db(request).insert("audit_log", {"id": new_id(), "actor_user_id": actor or (user["id"] if user else None),
                                     "action": action, "target": target, "details": details or {},
                                     "ip": client_ip(request), "created_at": now_iso()})


def today_utc_prefix() -> str:
    return datetime.now(timezone.utc).date().isoformat()
