"""Caelum API service.

Run (from repo root):  ./scripts/dev.sh   or
PYTHONPATH=services/engine:services/ai:services/api uvicorn caelum_api.app:app --port 8080
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import routes_account, routes_astro, routes_auth, routes_chat
from .config import settings
from .db import Database
from .routes_account import purge_expired


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        base = {"ts": self.formatTime(record), "level": record.levelname, "logger": record.name, "msg": record.getMessage()}
        for key in ("request_id", "method", "path", "status", "duration_ms"):
            if hasattr(record, key):
                base[key] = getattr(record, key)
        return json.dumps(base)


def _configure_logging() -> None:
    h = logging.StreamHandler()
    h.setFormatter(JsonFormatter())
    root = logging.getLogger("caelum")
    root.handlers[:] = [h]
    root.setLevel(logging.INFO)
    root.propagate = False


log = logging.getLogger("caelum.http")

CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
       "connect-src 'self'; font-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self' https://appleid.apple.com https://accounts.google.com")


class RequestMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):  # type: ignore[override]
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        start = time.perf_counter()
        # CSRF defence: state-changing API calls must come from our own origin.
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.url.path.startswith("/api/") \
                and not request.url.path.endswith("/callback"):
            origin = request.headers.get("origin")
            allowed = {settings.public_origin, f"{request.url.scheme}://{request.url.netloc}"}
            if origin and origin not in allowed:
                return JSONResponse({"error": {"code": "bad_origin", "message": "Cross-origin request rejected."}}, status_code=403)
        try:
            response: Response = await call_next(request)
        except Exception:
            log.exception("unhandled error", extra={"request_id": rid, "path": request.url.path})
            response = JSONResponse({"error": {"code": "internal_error", "message": "Something went wrong.", "request_id": rid}}, status_code=500)
        response.headers["X-Request-ID"] = rid
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(self), geolocation=()"
        response.headers["Content-Security-Policy"] = CSP
        if settings.cookie_secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
            # never log bodies: they may contain birth data or private messages
            log.info("request", extra={"request_id": rid, "method": request.method, "path": request.url.path,
                                       "status": response.status_code, "duration_ms": round((time.perf_counter() - start) * 1000, 1)})
        return response


async def health(request: Request) -> Response:
    request.app.state.db.one("SELECT 1 AS ok")
    from caelum_engine.ephemeris import get_provider
    return JSONResponse({"status": "ok", "engine": {"mode": settings.engine_mode, "ephemeris": get_provider().name}})


def _spa(dist: Path):
    async def index(request: Request) -> Response:
        f = dist / "index.html"
        if f.exists():
            return FileResponse(f, headers={"Cache-Control": "no-cache"})
        return JSONResponse({"error": "web app not built; run scripts/build-web.sh"}, status_code=503)
    return index


def create_app(database_path: str | None = None) -> Starlette:
    _configure_logging()

    @asynccontextmanager
    async def lifespan(app: Starlette):
        app.state.db = Database(database_path or settings.database_path)
        app.state.db.migrate(settings.migrations_dir)
        purge_expired(app.state.db)
        yield

    dist = Path(settings.web_dist)
    routes = [Route("/api/health", health), *routes_auth.routes, *routes_astro.routes, *routes_chat.routes,
              *routes_account.routes]
    routes.append(Mount("/locales", app=StaticFiles(directory=settings.locales_dir, check_dir=False)))
    if (dist / "assets").exists():
        routes.append(Mount("/assets", app=StaticFiles(directory=dist / "assets")))
    routes.append(Route("/", _spa(dist)))
    app = Starlette(routes=routes, middleware=[Middleware(RequestMiddleware)], lifespan=lifespan)
    return app


app = create_app()
