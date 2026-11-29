"""House systems: Placidus, Whole Sign, Equal (from Ascendant).

Placidus is undefined above the polar circles for some times of day; in that
case we fall back to Equal houses and say so in `warnings`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .astronomy import DEG, atan2d, cosd, norm360, sind

HOUSE_SYSTEMS = ("placidus", "whole_sign", "equal")


@dataclass
class HouseResult:
    system: str
    cusps: list[float]  # 12 cusp longitudes, house 1 first
    warnings: list[str] = field(default_factory=list)


def _ra_to_ecliptic(ra: float, eps: float) -> float:
    return norm360(atan2d(sind(ra), cosd(ra) * cosd(eps)))


def _placidus_cusp(ramc: float, lat: float, eps: float, fraction: float, above: bool) -> float | None:
    """Iterate a Placidus intermediate cusp.

    above=True  : RA = RAMC + fraction * SDA         (houses 11, 12)
    above=False : RA = RAMC + 180 - fraction * SNA   (houses 2, 3)
    """
    lam = norm360(ramc + (30 if above else 150))
    for _ in range(60):
        dec = math.asin(sind(eps) * sind(lam)) / DEG
        x = math.tan(lat * DEG) * math.tan(dec * DEG)
        if abs(x) >= 1:
            return None
        ad = math.asin(x) / DEG
        if above:
            ra = ramc + fraction * (90 + ad)
        else:
            ra = ramc + 180 - fraction * (90 - ad)
        new = _ra_to_ecliptic(norm360(ra), eps)
        diff = abs(((new - lam + 180) % 360) - 180)
        lam = new
        if diff < 1e-9:
            break
    return lam


def compute_houses(system: str, asc: float, mc: float, ramc: float, lat: float, eps: float) -> HouseResult:
    if system == "whole_sign":
        start = math.floor(asc / 30) * 30
        return HouseResult(system, [norm360(start + 30 * i) for i in range(12)])
    if system == "equal":
        return HouseResult(system, [norm360(asc + 30 * i) for i in range(12)])
    if system != "placidus":
        raise ValueError(f"unsupported house system: {system}")

    c11 = _placidus_cusp(ramc, lat, eps, 1 / 3, True)
    c12 = _placidus_cusp(ramc, lat, eps, 2 / 3, True)
    c2 = _placidus_cusp(ramc, lat, eps, 2 / 3, False)
    c3 = _placidus_cusp(ramc, lat, eps, 1 / 3, False)
    if None in (c11, c12, c2, c3) or abs(lat) > 66.0:
        res = compute_houses("equal", asc, mc, ramc, lat, eps)
        res.warnings.append("Placidus houses are undefined at this latitude and time; Equal houses used instead.")
        return res
    cusps = [asc, c2, c3, norm360(mc + 180), norm360(c11 + 180), norm360(c12 + 180),
             norm360(asc + 180), norm360(c2 + 180), norm360(c3 + 180), mc, c11, c12]
    return HouseResult(system, [norm360(c) for c in cusps])  # type: ignore[arg-type]


def house_of(longitude: float, cusps: list[float]) -> int:
    """1-based house containing the longitude, for any cusp list."""
    for i in range(12):
        start, end = cusps[i], cusps[(i + 1) % 12]
        span = (end - start) % 360
        if (longitude - start) % 360 < span:
            return i + 1
    return 12
