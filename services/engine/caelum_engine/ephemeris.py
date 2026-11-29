"""Ephemeris provider abstraction.

The engine never asks a language model for positions. All positions come
from an EphemerisProvider. The default is the built-in analytic provider;
Swiss Ephemeris (pyswisseph) can be added by implementing the same protocol.
"""
from __future__ import annotations

from typing import Protocol

from . import astronomy as astro
from .astronomy import BodyPosition


class EphemerisProvider(Protocol):
    name: str
    accuracy_note: str

    def position(self, body: str, jd_tt: float) -> BodyPosition: ...


class AnalyticEphemeris:
    name = "caelum-analytic-1"
    accuracy_note = (
        "Sun ~0.01 deg, Moon ~10 arcsec, Mercury-Mars < 1 arcmin, Jupiter/Saturn up to ~10 arcmin, "
        "elements valid 1800-2050 (degraded outside)."
    )

    def position(self, body: str, jd_tt: float) -> BodyPosition:
        return astro.body_position(body, jd_tt)


class SwissEphemeris:  # pragma: no cover - optional dependency
    """Adapter for pyswisseph. Requires `pip install pyswisseph` and ephemeris files.

    Licensing: Swiss Ephemeris is dual-licensed AGPL-3.0 / commercial (Astrodienst).
    A closed-source commercial product needs the commercial licence.
    """

    name = "swiss-ephemeris"
    accuracy_note = "Swiss Ephemeris (JPL DE431-based), sub-arcsecond."

    _IDS = {"sun": 0, "moon": 1, "mercury": 2, "venus": 3, "mars": 4, "jupiter": 5,
            "saturn": 6, "uranus": 7, "neptune": 8, "pluto": 9, "mean_node": 10, "true_node": 11}

    def __init__(self, ephe_path: str | None = None) -> None:
        import swisseph as swe  # type: ignore

        self._swe = swe
        if ephe_path:
            swe.set_ephe_path(ephe_path)

    def position(self, body: str, jd_tt: float) -> BodyPosition:
        flags = self._swe.FLG_SWIEPH | self._swe.FLG_SPEED
        (lon, lat, dist, slon, _slat, _sdist), _ = self._swe.calc(jd_tt, self._IDS[body], flags)
        return BodyPosition(body, lon, lat, slon, dist)


_PROVIDER: EphemerisProvider = AnalyticEphemeris()


def get_provider() -> EphemerisProvider:
    return _PROVIDER


def set_provider(provider: EphemerisProvider) -> None:
    global _PROVIDER
    _PROVIDER = provider
