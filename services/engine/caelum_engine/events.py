"""Upcoming astrological events: lunations, sign ingresses and retrograde stations."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from . import astronomy as astro
from .ayanamsa import ayanamsa
from .ephemeris import get_provider
from .zodiac import SIGNS, sign_index

EVENT_BODIES = ("sun", "mercury", "venus", "mars", "jupiter", "saturn")


def _lon(body: str, when: datetime, sidereal: str | None) -> tuple[float, float]:
    jd_tt = astro.jd_tt_from_ut(astro.julian_day(when))
    p = get_provider().position(body, jd_tt)
    lon = p.longitude - (ayanamsa(jd_tt, sidereal) if sidereal else 0.0)
    return astro.norm360(lon), p.speed


def _elong(when: datetime) -> float:
    jd_tt = astro.jd_tt_from_ut(astro.julian_day(when))
    prov = get_provider()
    return (prov.position("moon", jd_tt).longitude - prov.position("sun", jd_tt).longitude) % 360


def _refine(fn, lo: datetime, hi: datetime) -> datetime:
    """Bisection on a boolean predicate that is False at lo and True at hi."""
    for _ in range(30):
        mid = lo + (hi - lo) / 2
        if fn(mid):
            hi = mid
        else:
            lo = mid
    return hi


def upcoming_events(start: datetime, days: int = 30, sidereal: str | None = None) -> list[dict]:
    start = start.astimezone(timezone.utc)
    end = start + timedelta(days=days)
    events: list[dict] = []

    # Lunations (6-hour steps)
    step = timedelta(hours=6)
    t = start
    prev = _elong(t)
    while t < end:
        nt = t + step
        cur = _elong(nt)
        for target, name in ((0.0, "new_moon"), (90.0, "first_quarter"), (180.0, "full_moon"), (270.0, "last_quarter")):
            a = (prev - target) % 360
            b = (cur - target) % 360
            if a > 300 and b < 60:
                when = _refine(lambda x, tg=target: (_elong(x) - tg) % 360 < 180, t, nt)
                moon_lon, _ = _lon("moon", when, sidereal)
                events.append({"type": "lunation", "phase": name, "at": when.isoformat(timespec="minutes"),
                               "sign": SIGNS[sign_index(moon_lon)]})
        t, prev = nt, cur

    # Ingresses and stations (daily steps)
    for body in EVENT_BODIES:
        day = timedelta(days=1)
        t = start
        plon, pspeed = _lon(body, t, sidereal)
        while t < end:
            nt = t + day
            lon, speed = _lon(body, nt, sidereal)
            if sign_index(lon) != sign_index(plon):
                s_prev = sign_index(plon)
                when = _refine(lambda x, sp=s_prev: sign_index(_lon(body, x, sidereal)[0]) != sp, t, nt)
                events.append({"type": "ingress", "body": body, "at": when.isoformat(timespec="minutes"),
                               "sign": SIGNS[sign_index(lon)], "retrograde": speed < 0})
            if body != "sun" and (pspeed < 0) != (speed < 0):
                retro_now = speed < 0
                when = _refine(lambda x, r=retro_now: (_lon(body, x, sidereal)[1] < 0) == r, t, nt)
                events.append({"type": "station", "body": body, "direction": "retrograde" if retro_now else "direct",
                               "at": when.isoformat(timespec="minutes"), "sign": SIGNS[sign_index(lon)]})
            t, plon, pspeed = nt, lon, speed

    events.sort(key=lambda e: e["at"])
    return events
