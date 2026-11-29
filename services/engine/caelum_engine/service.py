"""Standalone HTTP service for the calculation engine (independently deployable).

Run:  uvicorn caelum_engine.service:app --port 8001
"""
from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field, ValidationError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from .api import compute
from .timeplace import InvalidTimezone, geocoder


class BirthModel(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}(:\d{2})?$")
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    timezone: str
    time_accuracy: str = "exact"
    uncertainty_minutes: int = Field(default=0, ge=0, le=720)
    place_label: str | None = None


async def _body(request: Request) -> dict:
    try:
        return await request.json()
    except Exception as exc:  # noqa: BLE001
        raise ValueError("invalid JSON body") from exc


async def op(request: Request) -> JSONResponse:
    name = request.path_params["op"]
    try:
        payload = await _body(request)
        result = compute(name, payload)
    except (ValidationError, ValueError, InvalidTimezone, KeyError) as exc:
        return JSONResponse({"error": "invalid_request", "detail": str(exc)}, status_code=422)
    return JSONResponse(result)


async def geocode(request: Request) -> JSONResponse:
    q = request.query_params.get("q", "")
    return JSONResponse({"provider": geocoder().name,
                         "results": [p.__dict__ | {"label": p.label} for p in geocoder().search(q)]})


async def health(_: Request) -> JSONResponse:
    from .ephemeris import get_provider

    return JSONResponse({"status": "ok", "ephemeris": get_provider().name, "time": datetime.now(timezone.utc).isoformat()})


app = Starlette(routes=[
    Route("/health", health),
    Route("/v1/geocode", geocode),
    Route("/v1/{op}", op, methods=["POST"]),
])
