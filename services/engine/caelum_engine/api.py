"""Transport-neutral operation dispatcher. Used in-process by the API service
and over HTTP by service.py, so both paths return identical results."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from .chart import BirthInput, ChartOptions, panchang_at, sky_positions, transits, vedic_chart, western_chart
from .compat import ashtakoota, synastry
from .events import upcoming_events
from .insights import daily_insight


def _birth(d: dict) -> BirthInput:
    allowed = {"date", "time", "latitude", "longitude", "timezone", "time_accuracy", "uncertainty_minutes", "place_label"}
    return BirthInput(**{k: v for k, v in d.items() if k in allowed})


def _options(d: dict | None) -> ChartOptions:
    d = d or {}
    allowed = {"house_system", "ayanamsa", "node_type", "include_outer_planets_vedic"}
    return ChartOptions(**{k: v for k, v in d.items() if k in allowed and v is not None})


def _moment(d: dict) -> datetime:
    raw = d.get("moment")
    if not raw:
        return datetime.now(timezone.utc)
    m = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    return m if m.tzinfo else m.replace(tzinfo=timezone.utc)


def chart(p: dict) -> dict:
    system = p.get("system", "western")
    b, o = _birth(p["birth"]), _options(p.get("options"))
    if system == "western":
        return western_chart(b, o)
    if system == "vedic":
        return vedic_chart(b, o)
    raise ValueError("system must be 'western' or 'vedic'")


def op_transits(p: dict) -> dict:
    return transits(chart(p), _moment(p))


def op_insight(p: dict) -> dict:
    return daily_insight(chart(p), _moment(p))


def op_sky(p: dict) -> dict:
    return sky_positions(_moment(p), p.get("system", "western"), p.get("ayanamsa", "lahiri"))


def op_panchang(p: dict) -> dict:
    return panchang_at(_moment(p), float(p["latitude"]), float(p["longitude"]), p["timezone"], p.get("ayanamsa", "lahiri"))


def op_events(p: dict) -> dict:
    days = max(1, min(int(p.get("days", 30)), 90))
    sid = p.get("ayanamsa") if p.get("system") == "vedic" else None
    return {"events": upcoming_events(_moment(p), days, sid), "zodiac": "sidereal" if sid else "tropical"}


def op_compatibility(p: dict) -> dict:
    a, b = p["person_a"], p["person_b"]
    system = p.get("system", "vedic")
    o = _options(p.get("options"))
    if system == "vedic":
        ca, cb = vedic_chart(_birth(a), o), vedic_chart(_birth(b), o)
        moon = lambda c: next(g for g in c["grahas"] if g["key"] == "moon")["longitude"]  # noqa: E731
        return {"system": "vedic", "ashtakoota": ashtakoota(moon(ca), moon(cb)),
                "manglik": {"person_a": ca["manglik"], "person_b": cb["manglik"]},
                "reliability": {"person_a": ca["reliability"], "person_b": cb["reliability"]}}
    if system == "western":
        ca, cb = western_chart(_birth(a), o), western_chart(_birth(b), o)
        return {"system": "western", **synastry(ca, cb),
                "reliability": {"person_a": ca["reliability"], "person_b": cb["reliability"]}}
    raise ValueError("system must be 'western' or 'vedic'")


OPS: dict[str, Callable[[dict], Any]] = {
    "chart": chart, "transits": op_transits, "insight": op_insight, "sky": op_sky,
    "panchang": op_panchang, "events": op_events, "compatibility": op_compatibility,
}


def compute(op: str, payload: dict) -> Any:
    if op not in OPS:
        raise KeyError(f"unknown operation {op}")
    if "birth" in payload:
        from .service import BirthModel

        BirthModel.model_validate(payload["birth"])
    return OPS[op](payload)
