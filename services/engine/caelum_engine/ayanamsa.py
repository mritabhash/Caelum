"""Configurable ayanamsa (sidereal offset) systems.

Each system is defined by its value at J2000.0 plus accumulated general
precession in longitude. J2000 reference values follow Swiss Ephemeris
conventions (mean ayanamsa); nutation is added so the offset applies to
apparent longitudes.

Validation status: Lahiri is checked in tests against its published J2000
value. Other systems are provided for user choice and should be validated
against a licensed reference before being marketed as precise.
"""
from __future__ import annotations

from .astronomy import centuries, nutation

AYANAMSA_J2000 = {
    "lahiri": 23.857092,          # Chitrapaksha, Indian Astronomical Ephemeris
    "raman": 22.410791,
    "krishnamurti": 23.760240,    # KP
    "fagan_bradley": 24.740300,   # Western sidereal
}

DEFAULT_AYANAMSA = "lahiri"


def general_precession(t: float) -> float:
    return (5029.0966 * t + 1.11113 * t * t - 0.000006 * t**3) / 3600


def ayanamsa(jd_tt: float, system: str = DEFAULT_AYANAMSA, include_nutation: bool = True) -> float:
    if system not in AYANAMSA_J2000:
        raise ValueError(f"unknown ayanamsa: {system}")
    t = centuries(jd_tt)
    value = AYANAMSA_J2000[system] + general_precession(t)
    if include_nutation:
        value += nutation(t)[0]
    return value
