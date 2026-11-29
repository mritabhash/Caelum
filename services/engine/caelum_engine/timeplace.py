"""Birthplace lookup and historical timezone resolution.

Geocoding uses a GeocodingProvider. The bundled offline gazetteer covers
~150 major cities worldwide so the product runs with no external service; a
network provider (e.g. Nominatim, Google Places) can be configured later.
Manual latitude/longitude/timezone entry is always accepted.

Historical offsets (including war time, DST and pre-standardisation changes)
come from the IANA tz database via zoneinfo.
"""
from __future__ import annotations

import csv
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Protocol
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True)
class Place:
    name: str
    admin: str
    country: str
    latitude: float
    longitude: float
    timezone: str

    @property
    def label(self) -> str:
        return f"{self.name}, {self.admin}, {self.country}" if self.admin and self.admin != self.name else f"{self.name}, {self.country}"


class GeocodingProvider(Protocol):
    name: str

    def search(self, query: str, limit: int = 8) -> list[Place]: ...


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


class OfflineGazetteer:
    name = "offline-gazetteer"

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or Path(__file__).with_name("places.csv")

    @lru_cache(maxsize=1)  # noqa: B019 - single instance
    def _places(self) -> tuple[Place, ...]:
        with self._path.open(encoding="utf-8") as fh:
            rows = csv.DictReader(fh, delimiter="|")
            return tuple(Place(r["name"], r["admin"], r["country"], float(r["lat"]), float(r["lon"]), r["tz"])
                         for r in rows)

    def search(self, query: str, limit: int = 8) -> list[Place]:
        q = _fold(query.strip())
        if not q:
            return []
        scored: list[tuple[int, Place]] = []
        for p in self._places():
            name, full = _fold(p.name), _fold(p.label)
            if name == q:
                score = 0
            elif name.startswith(q):
                score = 1
            elif q in full:
                score = 2
            else:
                continue
            scored.append((score, p))
        scored.sort(key=lambda s: (s[0], s[1].name))
        return [p for _, p in scored[:limit]]


_GEOCODER: GeocodingProvider = OfflineGazetteer()


def geocoder() -> GeocodingProvider:
    return _GEOCODER


class InvalidTimezone(ValueError):
    pass


@dataclass(frozen=True)
class ResolvedTime:
    local: datetime
    utc: datetime
    utc_offset_hours: float
    dst: bool
    notes: tuple[str, ...]


def resolve_local_time(date_str: str, time_str: str | None, tz_name: str) -> ResolvedTime:
    """Convert a civil birth date/time at a place to UTC using historical tz rules.

    Ambiguous times (DST fall-back) resolve to the first occurrence and are flagged.
    Non-existent times (DST spring-forward gap) are shifted forward and flagged.
    """
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise InvalidTimezone(tz_name) from exc
    naive = datetime.fromisoformat(f"{date_str}T{time_str or '12:00'}")
    notes: list[str] = []
    first = naive.replace(tzinfo=tz, fold=0)
    second = naive.replace(tzinfo=tz, fold=1)
    if first.utcoffset() != second.utcoffset():
        # either ambiguous or non-existent
        roundtrip = first.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None)
        if roundtrip != naive:
            notes.append("This local time did not exist (clocks moved forward); it was shifted to the valid time.")
            local = (first.astimezone(timezone.utc)).astimezone(tz)
        else:
            notes.append("This local time occurred twice (clocks moved back); the first occurrence was used.")
            local = first
    else:
        local = first
    off = local.utcoffset() or timedelta(0)
    dst = bool(local.dst())
    if naive.year < 1970:
        notes.append("Historical timezone rules before 1970 can be uncertain for some regions; verify the offset if precision matters.")
    return ResolvedTime(local, local.astimezone(timezone.utc), off.total_seconds() / 3600, dst, tuple(notes))
