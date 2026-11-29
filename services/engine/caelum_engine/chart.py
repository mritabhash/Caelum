"""Chart assembly for each tradition. Traditions are computed independently and
are never merged: a Western chart is tropical with its own house system; a
Vedic chart is sidereal with whole-sign houses from the Lagna.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Literal

from . import astronomy as astro
from . import vedic
from .ayanamsa import AYANAMSA_J2000, DEFAULT_AYANAMSA, ayanamsa
from .ephemeris import get_provider
from .houses import HOUSE_SYSTEMS, compute_houses, house_of
from .timeplace import resolve_local_time
from .zodiac import (RASHI_NAMES, SIGN_ELEMENT, SIGN_LORD, SIGN_MODALITY, SIGN_NAMES_EN, SIGNS, format_dms,
                     sign_index)

ENGINE_VERSION = "1.0.0"

TimeAccuracy = Literal["exact", "approximate", "unknown"]

WESTERN_BODIES = ("sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto")
VEDIC_GRAHAS = ("sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn")


@dataclass
class BirthInput:
    date: str                      # YYYY-MM-DD (local civil date)
    time: str | None               # HH:MM[:SS] local, None if unknown
    latitude: float
    longitude: float               # east positive
    timezone: str                  # IANA name
    time_accuracy: TimeAccuracy = "exact"
    uncertainty_minutes: int = 0   # for approximate times
    place_label: str | None = None

    def __post_init__(self) -> None:
        if not -90 <= self.latitude <= 90 or not -180 <= self.longitude <= 180:
            raise ValueError("latitude/longitude out of range")
        if self.time is None:
            self.time_accuracy = "unknown"


@dataclass
class ChartOptions:
    house_system: str = "placidus"
    ayanamsa: str = DEFAULT_AYANAMSA
    node_type: Literal["mean", "true"] = "mean"
    include_outer_planets_vedic: bool = False
    aspect_orbs: dict[str, float] = field(default_factory=dict)

    def validate(self) -> None:
        if self.house_system not in HOUSE_SYSTEMS:
            raise ValueError(f"house_system must be one of {HOUSE_SYSTEMS}")
        if self.ayanamsa not in AYANAMSA_J2000:
            raise ValueError(f"ayanamsa must be one of {tuple(AYANAMSA_J2000)}")


def _moment(birth: BirthInput) -> tuple[datetime, float, float, dict]:
    resolved = resolve_local_time(birth.date, birth.time, birth.timezone)
    jd_ut = astro.julian_day(resolved.utc)
    jd_tt = astro.jd_tt_from_ut(jd_ut)
    meta = {
        "local_time": resolved.local.isoformat(),
        "utc_time": resolved.utc.isoformat(),
        "utc_offset_hours": resolved.utc_offset_hours,
        "dst": resolved.dst,
        "timezone": birth.timezone,
        "julian_day_ut": round(jd_ut, 6),
        "notes": list(resolved.notes),
    }
    return resolved.utc, jd_ut, jd_tt, meta


def _sign_block(lon: float) -> dict:
    s = sign_index(lon)
    return {"longitude": round(lon, 6), "sign": SIGNS[s], "sign_index": s, "sign_name": SIGN_NAMES_EN[s],
            "degree_in_sign": round(lon % 30, 4), "dms": format_dms(lon)}


# --------------------------------------------------------------------------- aspects

ASPECTS = {"conjunction": (0, 8.0), "sextile": (60, 5.0), "square": (90, 7.0), "trine": (120, 7.0),
           "quincunx": (150, 3.0), "opposition": (180, 8.0)}
LUMINARIES = {"sun", "moon"}


def find_aspects(points_a: list[dict], points_b: list[dict] | None = None, orbs: dict[str, float] | None = None) -> list[dict]:
    """Aspects within one chart (points_b None) or between two point sets (synastry/transits)."""
    orbs = orbs or {}
    out = []
    same = points_b is None
    pb = points_a if same else points_b
    for i, a in enumerate(points_a):
        for j, b in enumerate(pb):
            if same and j <= i:
                continue
            if a.get("is_angle") and b.get("is_angle"):
                continue
            sep = abs(astro.norm180(b["longitude"] - a["longitude"]))
            for name, (angle, base_orb) in ASPECTS.items():
                orb_allow = orbs.get(name, base_orb) + (2.0 if (a["key"] in LUMINARIES or b["key"] in LUMINARIES) else 0)
                if a.get("is_angle") or b.get("is_angle"):
                    orb_allow = min(orb_allow, 5.0)
                exact = abs(sep - angle)
                if exact <= orb_allow:
                    applying = None
                    sa, sb = a.get("speed"), b.get("speed")
                    if sa is not None and sb is not None:
                        future = abs(astro.norm180((b["longitude"] + sb * 0.1) - (a["longitude"] + sa * 0.1)))
                        applying = abs(future - angle) < exact
                    out.append({"a": a["key"], "b": b["key"], "aspect": name, "angle": angle,
                                "orb": round(exact, 3), "applying": applying})
                    break
    out.sort(key=lambda x: x["orb"])
    return out


# --------------------------------------------------------------------------- reliability

def _reliability(birth: BirthInput, system: str) -> dict:
    unavailable: list[str] = []
    if birth.time_accuracy == "unknown":
        unavailable = ["ascendant", "midheaven", "houses", "house_placements", "aspects_to_angles"]
        if system == "vedic":
            unavailable += ["lagna", "bhava_placements", "navamsa_lagna", "lagna_based_manglik"]
    return {"time_accuracy": birth.time_accuracy, "uncertainty_minutes": birth.uncertainty_minutes,
            "unavailable": unavailable, "warnings": []}


def _moon_day_range_check(birth: BirthInput, ay_system: str | None) -> list[str]:
    """When the time is unknown, check whether the Moon changes sign/nakshatra that day."""
    warnings = []
    provider = get_provider()
    samples = []
    for t in ("00:00", "23:59"):
        r = resolve_local_time(birth.date, t, birth.timezone)
        jd_tt = astro.jd_tt_from_ut(astro.julian_day(r.utc))
        lon = provider.position("moon", jd_tt).longitude
        if ay_system:
            lon = astro.norm360(lon - ayanamsa(jd_tt, ay_system))
        samples.append(lon)
    if sign_index(samples[0]) != sign_index(samples[1]):
        warnings.append(
            f"Without a birth time, the Moon could be in {SIGN_NAMES_EN[sign_index(samples[0])]} or "
            f"{SIGN_NAMES_EN[sign_index(samples[1])]}; it changed sign on this day.")
    if ay_system and int(samples[0] // (360 / 27)) != int(samples[1] // (360 / 27)):
        warnings.append("The Moon changed nakshatra on this day, so the nakshatra and dasha sequence are uncertain without a birth time.")
    return warnings


def _approx_asc_check(birth: BirthInput, ay_system: str | None) -> list[str]:
    if birth.time_accuracy != "approximate" or not birth.uncertainty_minutes or not birth.time:
        return []
    base = datetime.fromisoformat(f"{birth.date}T{birth.time}")
    signs = set()
    for delta in (-birth.uncertainty_minutes, 0, birth.uncertainty_minutes):
        t = base + timedelta(minutes=delta)
        r = resolve_local_time(t.date().isoformat(), t.time().isoformat(timespec="minutes"), birth.timezone)
        jd_ut = astro.julian_day(r.utc)
        asc = astro.ascendant_mc(jd_ut, birth.latitude, birth.longitude)[0]
        if ay_system:
            asc = astro.norm360(asc - ayanamsa(astro.jd_tt_from_ut(jd_ut), ay_system))
        signs.add(SIGN_NAMES_EN[sign_index(asc)])
    if len(signs) > 1:
        return [f"Within ±{birth.uncertainty_minutes} minutes the rising sign could be any of: "
                f"{', '.join(sorted(signs))}. House-based readings are tentative."]
    return []


# --------------------------------------------------------------------------- Western

def western_chart(birth: BirthInput, options: ChartOptions | None = None) -> dict:
    options = options or ChartOptions()
    options.validate()
    utc, jd_ut, jd_tt, meta = _moment(birth)
    provider = get_provider()
    rel = _reliability(birth, "western")
    time_known = birth.time_accuracy != "unknown"

    planets = []
    for body in WESTERN_BODIES:
        p = provider.position(body, jd_tt)
        planets.append({"key": body, **_sign_block(p.longitude), "latitude": round(p.latitude, 4),
                        "speed": round(p.speed, 5), "retrograde": p.retrograde})
    node = provider.position("true_node" if options.node_type == "true" else "mean_node", jd_tt)
    planets.append({"key": "north_node", **_sign_block(node.longitude), "speed": round(node.speed, 5), "retrograde": node.retrograde})
    planets.append({"key": "south_node", **_sign_block(astro.norm360(node.longitude + 180)), "speed": round(node.speed, 5), "retrograde": node.retrograde})

    angles = None
    houses = None
    if time_known:
        asc, mc, ramc, eps = astro.ascendant_mc(jd_ut, birth.latitude, birth.longitude)
        hr = compute_houses(options.house_system, asc, mc, ramc, birth.latitude, eps)
        rel["warnings"].extend(hr.warnings)
        angles = {"ascendant": _sign_block(asc), "midheaven": _sign_block(mc),
                  "descendant": _sign_block(astro.norm360(asc + 180)), "imum_coeli": _sign_block(astro.norm360(mc + 180))}
        houses = {"system": hr.system, "cusps": [{"house": i + 1, **_sign_block(c)} for i, c in enumerate(hr.cusps)]}
        for p in planets:
            p["house"] = house_of(p["longitude"], hr.cusps)
    else:
        rel["warnings"].extend(_moon_day_range_check(birth, None))
    rel["warnings"].extend(_approx_asc_check(birth, None))

    aspect_points = [p for p in planets if p["key"] != "south_node"]
    if angles:
        aspect_points += [{"key": "ascendant", "longitude": angles["ascendant"]["longitude"], "is_angle": True},
                          {"key": "midheaven", "longitude": angles["midheaven"]["longitude"], "is_angle": True}]
    aspects = find_aspects(aspect_points, orbs=options.aspect_orbs)

    classical = [p for p in planets if p["key"] in ("sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn")]
    elements: dict[str, int] = {"fire": 0, "earth": 0, "air": 0, "water": 0}
    modalities: dict[str, int] = {"cardinal": 0, "fixed": 0, "mutable": 0}
    for p in classical:
        elements[SIGN_ELEMENT[p["sign_index"]]] += 1
        modalities[SIGN_MODALITY[p["sign_index"]]] += 1

    by_key = {p["key"]: p for p in planets}
    return {
        "system": "western",
        "zodiac": "tropical",
        "engine_version": ENGINE_VERSION,
        "ephemeris": {"provider": provider.name, "accuracy": provider.accuracy_note},
        "birth": {**meta, "latitude": birth.latitude, "longitude": birth.longitude, "place": birth.place_label},
        "options": {"house_system": options.house_system if time_known else None, "node_type": options.node_type},
        "reliability": rel,
        "big_three": {"sun": by_key["sun"]["sign"], "moon": by_key["moon"]["sign"],
                      "rising": angles["ascendant"]["sign"] if angles else None},
        "planets": planets,
        "angles": angles,
        "houses": houses,
        "aspects": aspects,
        "balance": {"elements": elements, "modalities": modalities},
    }


# --------------------------------------------------------------------------- Vedic

def vedic_chart(birth: BirthInput, options: ChartOptions | None = None) -> dict:
    options = options or ChartOptions()
    options.validate()
    utc, jd_ut, jd_tt, meta = _moment(birth)
    provider = get_provider()
    ay = ayanamsa(jd_tt, options.ayanamsa)
    rel = _reliability(birth, "vedic")
    time_known = birth.time_accuracy != "unknown"

    def sid(lon: float) -> float:
        return astro.norm360(lon - ay)

    lagna = None
    lagna_sign = None
    if time_known:
        asc_trop = astro.ascendant_mc(jd_ut, birth.latitude, birth.longitude)[0]
        lagna_lon = sid(asc_trop)
        lagna_sign = sign_index(lagna_lon)
        lagna = {**_sign_block(lagna_lon), "rashi": RASHI_NAMES[lagna_sign], "lord": SIGN_LORD[lagna_sign],
                 "nakshatra": vedic.nakshatra_info(lagna_lon), "navamsa_sign": SIGNS[vedic.navamsa_sign(lagna_lon)]}
    else:
        rel["warnings"].extend(_moon_day_range_check(birth, options.ayanamsa))
    rel["warnings"].extend(_approx_asc_check(birth, options.ayanamsa))

    bodies = list(VEDIC_GRAHAS) + (["uranus", "neptune", "pluto"] if options.include_outer_planets_vedic else [])
    grahas = []
    for body in bodies:
        p = provider.position(body, jd_tt)
        lon = sid(p.longitude)
        s = sign_index(lon)
        grahas.append({"key": body, **_sign_block(lon), "rashi": RASHI_NAMES[s], "speed": round(p.speed, 5),
                       "retrograde": p.retrograde if body not in ("sun", "moon") else False,
                       "nakshatra": vedic.nakshatra_info(lon), "navamsa_sign": SIGNS[vedic.navamsa_sign(lon)],
                       "dignity": vedic.dignity(body, s)})
    node = provider.position("true_node" if options.node_type == "true" else "mean_node", jd_tt)
    for key, lon in (("rahu", sid(node.longitude)), ("ketu", sid(node.longitude + 180))):
        s = sign_index(lon)
        grahas.append({"key": key, **_sign_block(lon), "rashi": RASHI_NAMES[s], "speed": round(node.speed, 5),
                       "retrograde": True, "nakshatra": vedic.nakshatra_info(lon),
                       "navamsa_sign": SIGNS[vedic.navamsa_sign(lon)], "dignity": None})

    by_key = {g["key"]: g for g in grahas}
    bhavas = None
    if lagna_sign is not None:
        for g in grahas:
            g["house"] = (g["sign_index"] - lagna_sign) % 12 + 1
        bhavas = [{"house": h + 1, "sign": SIGNS[(lagna_sign + h) % 12], "sign_index": (lagna_sign + h) % 12,
                   "lord": SIGN_LORD[(lagna_sign + h) % 12],
                   "occupants": [g["key"] for g in grahas if g["sign_index"] == (lagna_sign + h) % 12]}
                  for h in range(12)]

    # Rashi chart occupancy (used by both North and South Indian layouts)
    rashi_chart = [{"sign": SIGNS[s], "sign_index": s, "occupants": [g["key"] for g in grahas if g["sign_index"] == s],
                    "is_lagna": s == lagna_sign} for s in range(12)]
    navamsa_signs = {g["key"]: SIGNS.index(g["navamsa_sign"]) for g in grahas}
    nav_lagna = SIGNS.index(lagna["navamsa_sign"]) if lagna else None
    navamsa_chart = [{"sign": SIGNS[s], "sign_index": s, "occupants": [k for k, v in navamsa_signs.items() if v == s],
                      "is_lagna": s == nav_lagna} for s in range(12)]

    moon_sid = by_key["moon"]["longitude"]
    dasha = vedic.vimshottari(moon_sid, utc)

    panchang = panchang_at(utc, birth.latitude, birth.longitude, birth.timezone, options.ayanamsa)

    mng = vedic.manglik(by_key["mars"]["sign_index"], lagna_sign, by_key["moon"]["sign_index"], by_key["venus"]["sign_index"])

    return {
        "system": "vedic",
        "zodiac": "sidereal",
        "engine_version": ENGINE_VERSION,
        "ephemeris": {"provider": provider.name, "accuracy": provider.accuracy_note},
        "birth": {**meta, "latitude": birth.latitude, "longitude": birth.longitude, "place": birth.place_label},
        "options": {"ayanamsa": options.ayanamsa, "ayanamsa_value": round(ay, 6), "house_system": "whole_sign",
                    "node_type": options.node_type},
        "reliability": rel,
        "lagna": lagna,
        "moon_sign": {"sign": by_key["moon"]["sign"], "rashi": by_key["moon"]["rashi"]},
        "sun_sign_sidereal": by_key["sun"]["sign"],
        "janma_nakshatra": by_key["moon"]["nakshatra"],
        "grahas": grahas,
        "bhavas": bhavas,
        "rashi_chart": rashi_chart,
        "navamsa_chart": navamsa_chart,
        "dasha": dasha,
        "current_dasha": vedic.current_dasha(dasha, datetime.now(timezone.utc)),
        "panchang": panchang,
        "manglik": mng,
    }


def panchang_at(moment_utc: datetime, lat: float, lon: float, tz_name: str, ay_system: str = DEFAULT_AYANAMSA) -> dict:
    from zoneinfo import ZoneInfo

    provider = get_provider()
    jd_ut = astro.julian_day(moment_utc)
    jd_tt = astro.jd_tt_from_ut(jd_ut)
    ay = ayanamsa(jd_tt, ay_system)
    sun = provider.position("sun", jd_tt).longitude
    moon = provider.position("moon", jd_tt).longitude
    tz = ZoneInfo(tz_name)
    local = moment_utc.astimezone(tz)
    # find the sunrise that begins this Vedic day
    midnight = local.replace(hour=0, minute=0, second=0, microsecond=0)
    sr_jd = astro.find_sun_event(astro.julian_day(midnight.astimezone(timezone.utc)), lat, lon, True)
    vara_date = local
    sunrise_iso = sunset_iso = None
    if sr_jd is not None:
        sunrise_utc = _jd_to_datetime(sr_jd)
        sunrise_iso = sunrise_utc.astimezone(tz).isoformat(timespec="minutes")
        if moment_utc < sunrise_utc:
            vara_date = local - timedelta(days=1)
        ss_jd = astro.find_sun_event(sr_jd, lat, lon, False)
        if ss_jd is not None:
            sunset_iso = _jd_to_datetime(ss_jd).astimezone(tz).isoformat(timespec="minutes")
    moon_sid = astro.norm360(moon - ay)
    return {
        "moment": local.isoformat(timespec="minutes"),
        "tithi": vedic.tithi(sun, moon),
        "nakshatra": vedic.nakshatra_info(moon_sid),
        "yoga": vedic.yoga(astro.norm360(sun - ay), moon_sid),
        "karana": vedic.karana(sun, moon),
        "vara": vedic.vara(vara_date),
        "sunrise": sunrise_iso,
        "sunset": sunset_iso,
        "ayanamsa": ay_system,
    }


def _jd_to_datetime(jd: float) -> datetime:
    return datetime(2000, 1, 1, 12, tzinfo=timezone.utc) + timedelta(days=jd - astro.J2000)


def moon_phase(moment_utc: datetime) -> dict:
    provider = get_provider()
    jd_tt = astro.jd_tt_from_ut(astro.julian_day(moment_utc))
    sun = provider.position("sun", jd_tt).longitude
    moon = provider.position("moon", jd_tt).longitude
    elong = (moon - sun) % 360
    import math
    illum = (1 - math.cos(math.radians(elong))) / 2
    names = ["new_moon", "waxing_crescent", "first_quarter", "waxing_gibbous",
             "full_moon", "waning_gibbous", "last_quarter", "waning_crescent"]
    idx = int(((elong + 22.5) % 360) // 45)
    return {"elongation": round(elong, 3), "illumination": round(illum, 4), "phase": names[idx],
            "moon_sign": SIGNS[sign_index(moon)]}


def sky_positions(moment_utc: datetime, system: str = "western", ay_system: str = DEFAULT_AYANAMSA) -> dict:
    provider = get_provider()
    jd_tt = astro.jd_tt_from_ut(astro.julian_day(moment_utc))
    ay = ayanamsa(jd_tt, ay_system) if system == "vedic" else 0.0
    out = []
    bodies = WESTERN_BODIES if system == "western" else VEDIC_GRAHAS
    for b in bodies:
        p = provider.position(b, jd_tt)
        out.append({"key": b, **_sign_block(astro.norm360(p.longitude - ay)), "speed": round(p.speed, 5),
                    "retrograde": p.retrograde if b not in ("sun", "moon") else False})
    node = provider.position("mean_node", jd_tt)
    if system == "vedic":
        out.append({"key": "rahu", **_sign_block(astro.norm360(node.longitude - ay)), "retrograde": True})
        out.append({"key": "ketu", **_sign_block(astro.norm360(node.longitude + 180 - ay)), "retrograde": True})
    return {"moment": moment_utc.isoformat(), "system": system,
            "zodiac": "sidereal" if system == "vedic" else "tropical",
            "ayanamsa": ay_system if system == "vedic" else None, "positions": out,
            "moon_phase": moon_phase(moment_utc)}


def transits(natal: dict, moment_utc: datetime) -> dict:
    """Transiting positions against a natal chart of the same tradition."""
    system = natal["system"]
    ay_sys = natal["options"].get("ayanamsa", DEFAULT_AYANAMSA)
    sky = sky_positions(moment_utc, system, ay_sys)
    current = sky["positions"]
    result: dict = {"moment": sky["moment"], "system": system, "positions": current, "moon_phase": sky["moon_phase"]}
    if system == "western":
        natal_points = [p for p in natal["planets"] if p["key"] not in ("south_node", "north_node")]
        if natal.get("angles"):
            natal_points += [{"key": "ascendant", "longitude": natal["angles"]["ascendant"]["longitude"], "is_angle": True},
                             {"key": "midheaven", "longitude": natal["angles"]["midheaven"]["longitude"], "is_angle": True}]
        aspects = find_aspects([{**c, "key": c["key"]} for c in current], natal_points,
                               orbs={"conjunction": 3, "opposition": 3, "square": 3, "trine": 3, "sextile": 2, "quincunx": 1})
        for a in aspects:
            a["transiting"], a["natal"] = a.pop("a"), a.pop("b")
        result["aspects_to_natal"] = aspects
        if natal.get("houses"):
            cusps = [c["longitude"] for c in natal["houses"]["cusps"]]
            for c in current:
                c["natal_house"] = house_of(c["longitude"], cusps)
    else:
        lagna = natal.get("lagna")
        moon_sign = next(g for g in natal["grahas"] if g["key"] == "moon")["sign_index"]
        for c in current:
            c["house_from_moon"] = (c["sign_index"] - moon_sign) % 12 + 1
            if lagna:
                c["house_from_lagna"] = (c["sign_index"] - lagna["sign_index"]) % 12 + 1
        saturn = next(c for c in current if c["key"] == "saturn")
        h = saturn["house_from_moon"]
        result["sade_sati"] = {
            "active": h in (12, 1, 2),
            "phase": {12: "rising", 1: "peak", 2: "setting"}.get(h),
            "note": "Sade Sati is a traditional observation of Saturn's transit around the natal Moon; it describes a period of themes, not a fixed outcome.",
        }
    return result
