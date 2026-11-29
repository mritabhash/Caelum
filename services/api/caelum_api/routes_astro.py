from __future__ import annotations

from datetime import date
from functools import lru_cache
from typing import Literal
from zoneinfo import available_timezones

from pydantic import BaseModel, Field, field_validator, model_validator
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from .db import new_id, now_iso
from .engine_client import EngineError, birth_payload, engine
from .http import ApiError, db, endpoint, parse, rate_limit, require_user

MAX_PROFILES = 25


@lru_cache(maxsize=1)
def _zones() -> frozenset[str]:
    return frozenset(available_timezones())


class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    relation: Literal["self", "partner", "family", "friend", "other"] = "self"
    birth_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    birth_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    time_accuracy: Literal["exact", "approximate", "unknown"] = "exact"
    uncertainty_minutes: int = Field(default=0, ge=0, le=720)
    place_label: str | None = Field(default=None, max_length=200)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    timezone: str
    is_primary: bool = False

    @field_validator("birth_date")
    @classmethod
    def _date(cls, v: str) -> str:
        d = date.fromisoformat(v)
        if d.year < 1800 or d > date.today():
            raise ValueError("birth date must be between 1800 and today")
        return v

    @field_validator("birth_time")
    @classmethod
    def _time(cls, v: str | None) -> str | None:
        if v is not None:
            h, m = map(int, v.split(":"))
            if h > 23 or m > 59:
                raise ValueError("invalid time")
        return v

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str) -> str:
        if v not in _zones():
            raise ValueError("unknown IANA timezone")
        return v

    @model_validator(mode="after")
    def _consistency(self) -> "ProfileIn":
        if self.time_accuracy == "unknown":
            self.birth_time = None
            self.uncertainty_minutes = 0
        elif self.birth_time is None:
            raise ValueError("birth_time is required unless time_accuracy is 'unknown'")
        if self.time_accuracy == "exact":
            self.uncertainty_minutes = 0
        return self


def _public_profile(p: dict) -> dict:
    p = dict(p)
    p["is_primary"] = bool(p["is_primary"])
    p.pop("user_id", None)
    return p


def owned_profile(request: Request, user: dict, profile_id: str) -> dict:
    p = db(request).one("SELECT * FROM birth_profiles WHERE id = ? AND user_id = ?", (profile_id, user["id"]))
    if not p:
        raise ApiError(404, "not_found", "Profile not found.")
    return p


@endpoint
async def list_profiles(request: Request) -> Response:
    user = require_user(request)
    rows = db(request).all("SELECT * FROM birth_profiles WHERE user_id = ? ORDER BY is_primary DESC, created_at", (user["id"],))
    return JSONResponse({"profiles": [_public_profile(r) for r in rows]})


@endpoint
async def create_profile(request: Request) -> Response:
    user = require_user(request)
    body = await parse(request, ProfileIn)
    d = db(request)
    count = d.one("SELECT COUNT(*) AS n FROM birth_profiles WHERE user_id = ?", (user["id"],))
    if count and count["n"] >= MAX_PROFILES:
        raise ApiError(409, "limit_reached", f"You can save up to {MAX_PROFILES} profiles.")
    first = not count or count["n"] == 0
    pid = new_id()
    with d.transaction():
        if body.is_primary or first:
            d.execute("UPDATE birth_profiles SET is_primary = 0 WHERE user_id = ?", (user["id"],))
        d.insert("birth_profiles", {"id": pid, "user_id": user["id"], **body.model_dump(exclude={"is_primary"}),
                                    "is_primary": body.is_primary or first, "created_at": now_iso(), "updated_at": now_iso()})
    return JSONResponse({"profile": _public_profile(owned_profile(request, user, pid))}, status_code=201)


@endpoint
async def profile_detail(request: Request) -> Response:
    user = require_user(request)
    pid = request.path_params["id"]
    p = owned_profile(request, user, pid)
    d = db(request)
    if request.method == "DELETE":
        d.execute("DELETE FROM birth_profiles WHERE id = ?", (pid,))
        if p["is_primary"]:
            nxt = d.one("SELECT id FROM birth_profiles WHERE user_id = ? ORDER BY created_at LIMIT 1", (user["id"],))
            if nxt:
                d.execute("UPDATE birth_profiles SET is_primary = 1 WHERE id = ?", (nxt["id"],))
        return JSONResponse({"deleted": True})
    if request.method == "PUT":
        body = await parse(request, ProfileIn)
        with d.transaction():
            if body.is_primary:
                d.execute("UPDATE birth_profiles SET is_primary = 0 WHERE user_id = ?", (user["id"],))
            data = body.model_dump(exclude={"is_primary"})
            sets = ", ".join(f"{k} = ?" for k in data)
            d.execute(f"UPDATE birth_profiles SET {sets}, is_primary = ?, updated_at = ? WHERE id = ?",
                      [*data.values(), int(body.is_primary or p["is_primary"]), now_iso(), pid])
        p = owned_profile(request, user, pid)
    return JSONResponse({"profile": _public_profile(p)})


def _prefs(request: Request, user: dict) -> dict:
    return db(request).one("SELECT * FROM user_preferences WHERE user_id = ?", (user["id"],)) or {}


def _options(request: Request, user: dict) -> tuple[str, dict]:
    prefs = _prefs(request, user)
    q = request.query_params
    system = q.get("system") or prefs.get("tradition", "western")
    if system not in ("western", "vedic"):
        raise ApiError(422, "validation_error", "system must be western or vedic")
    return system, {"house_system": q.get("house_system") or prefs.get("house_system", "placidus"),
                    "ayanamsa": q.get("ayanamsa") or prefs.get("ayanamsa", "lahiri")}


async def _engine(op: str, payload: dict) -> dict:
    try:
        return await engine.call(op, payload)
    except EngineError as exc:
        raise ApiError(422, "calculation_error", str(exc)) from exc


@endpoint
async def profile_chart(request: Request) -> Response:
    user = require_user(request)
    p = owned_profile(request, user, request.path_params["id"])
    system, opts = _options(request, user)
    return JSONResponse(await _engine("chart", {"system": system, "birth": birth_payload(p), "options": opts}))


@endpoint
async def profile_insight(request: Request) -> Response:
    user = require_user(request)
    p = owned_profile(request, user, request.path_params["id"])
    system, opts = _options(request, user)
    return JSONResponse(await _engine("insight", {"system": system, "birth": birth_payload(p), "options": opts}))


@endpoint
async def profile_transits(request: Request) -> Response:
    user = require_user(request)
    p = owned_profile(request, user, request.path_params["id"])
    system, opts = _options(request, user)
    return JSONResponse(await _engine("transits", {"system": system, "birth": birth_payload(p), "options": opts,
                                                   "moment": request.query_params.get("moment")}))


@endpoint
async def sky(request: Request) -> Response:
    system = request.query_params.get("system", "western")
    if system not in ("western", "vedic"):
        raise ApiError(422, "validation_error", "system must be western or vedic")
    return JSONResponse(await _engine("sky", {"system": system, "ayanamsa": request.query_params.get("ayanamsa", "lahiri")}))


@endpoint
async def events(request: Request) -> Response:
    try:
        days = int(request.query_params.get("days", 30))
    except ValueError as exc:
        raise ApiError(422, "validation_error", "days must be an integer") from exc
    return JSONResponse(await _engine("events", {"days": days, "system": request.query_params.get("system", "western"),
                                                 "ayanamsa": request.query_params.get("ayanamsa", "lahiri")}))


class CompatIn(BaseModel):
    profile_a: str
    profile_b: str
    system: Literal["western", "vedic"] = "vedic"


@endpoint
async def compatibility(request: Request) -> Response:
    user = require_user(request)
    body = await parse(request, CompatIn)
    if body.profile_a == body.profile_b:
        raise ApiError(422, "validation_error", "Choose two different profiles.")
    a = owned_profile(request, user, body.profile_a)
    b = owned_profile(request, user, body.profile_b)
    _, opts = _options(request, user)
    result = await _engine("compatibility", {"system": body.system, "person_a": birth_payload(a), "person_b": birth_payload(b), "options": opts})
    result["people"] = {"person_a": a["name"], "person_b": b["name"]}
    return JSONResponse(result)


@endpoint
async def geo_search(request: Request) -> Response:
    rate_limit(request, "geo", 60, 60)
    q = request.query_params.get("q", "")[:80]
    return JSONResponse({"results": engine.geocode(q), "provider": "offline-gazetteer",
                         "manual_entry_supported": True})


@endpoint
async def timezones(request: Request) -> Response:
    return JSONResponse({"timezones": sorted(z for z in _zones() if "/" in z and not z.startswith(("Etc/", "SystemV/")))})


routes = [
    Route("/api/profiles", list_profiles, methods=["GET"]),
    Route("/api/profiles", create_profile, methods=["POST"]),
    Route("/api/profiles/{id}", profile_detail, methods=["GET", "PUT", "DELETE"]),
    Route("/api/profiles/{id}/chart", profile_chart),
    Route("/api/profiles/{id}/insight", profile_insight),
    Route("/api/profiles/{id}/transits", profile_transits),
    Route("/api/sky", sky),
    Route("/api/events", events),
    Route("/api/compatibility", compatibility, methods=["POST"]),
    Route("/api/geo/search", geo_search),
    Route("/api/geo/timezones", timezones),
]

