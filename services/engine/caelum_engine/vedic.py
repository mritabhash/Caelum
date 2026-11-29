"""Vedic (Jyotish) calculations: nakshatra, navamsa, Vimshottari dasha,
Panchang, Manglik analysis and dignities. All inputs are sidereal longitudes.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from .zodiac import (DASHA_ORDER, DASHA_YEARS, DEBILITATION_SIGN, EXALTATION_SIGN, NAKSHATRA_SPAN,
                     NAKSHATRAS, OWN_SIGNS, PADA_SPAN, nakshatra_lord, sign_index)

DASHA_YEAR_DAYS = 365.25


def nakshatra_info(sid_lon: float) -> dict:
    idx = int(sid_lon // NAKSHATRA_SPAN) % 27
    within = sid_lon - idx * NAKSHATRA_SPAN
    return {
        "index": idx,
        "name": NAKSHATRAS[idx],
        "pada": int(within // PADA_SPAN) + 1,
        "lord": nakshatra_lord(idx),
        "fraction_elapsed": within / NAKSHATRA_SPAN,
    }


def navamsa_sign(sid_lon: float) -> int:
    """D9 sign: 108 navamsas of 3deg20' cycling from Aries (equivalent to the
    movable/fixed/dual starting rule)."""
    return int(sid_lon * 9 // 30) % 12


def dignity(graha: str, sign: int) -> str | None:
    if EXALTATION_SIGN.get(graha) == sign:
        return "exalted"
    if DEBILITATION_SIGN.get(graha) == sign:
        return "debilitated"
    if sign in OWN_SIGNS.get(graha, ()):
        return "own_sign"
    return None


def vimshottari(moon_sid_lon: float, birth_utc: datetime, levels: int = 2) -> dict:
    nak = nakshatra_info(moon_sid_lon)
    first = nak["lord"]
    start_idx = DASHA_ORDER.index(first)
    elapsed_years = nak["fraction_elapsed"] * DASHA_YEARS[first]
    cursor = birth_utc - timedelta(days=elapsed_years * DASHA_YEAR_DAYS)
    periods = []
    for i in range(9):
        lord = DASHA_ORDER[(start_idx + i) % 9]
        years = DASHA_YEARS[lord]
        end = cursor + timedelta(days=years * DASHA_YEAR_DAYS)
        md = {"lord": lord, "start": cursor.isoformat(), "end": end.isoformat(), "years": years}
        if levels >= 2:
            subs = []
            sub_cursor = cursor
            li = DASHA_ORDER.index(lord)
            for j in range(9):
                sub_lord = DASHA_ORDER[(li + j) % 9]
                sub_years = years * DASHA_YEARS[sub_lord] / 120.0
                sub_end = sub_cursor + timedelta(days=sub_years * DASHA_YEAR_DAYS)
                subs.append({"lord": sub_lord, "start": sub_cursor.isoformat(), "end": sub_end.isoformat()})
                sub_cursor = sub_end
            md["antardashas"] = subs
        periods.append(md)
        cursor = end
    return {
        "system": "vimshottari",
        "year_length_days": DASHA_YEAR_DAYS,
        "balance_at_birth_years": round(DASHA_YEARS[first] - elapsed_years, 4),
        "moon_nakshatra": nak["name"],
        "mahadashas": periods,
    }


def current_dasha(dasha: dict, at: datetime) -> dict | None:
    iso = at.isoformat()
    for md in dasha["mahadashas"]:
        if md["start"] <= iso < md["end"]:
            ad = next((a for a in md.get("antardashas", []) if a["start"] <= iso < a["end"]), None)
            return {"mahadasha": md["lord"], "mahadasha_end": md["end"],
                    "antardasha": ad["lord"] if ad else None, "antardasha_end": ad["end"] if ad else None}
    return None


TITHI_NAMES = ("Pratipada", "Dwitiya", "Tritiya", "Chaturthi", "Panchami", "Shashthi", "Saptami",
               "Ashtami", "Navami", "Dashami", "Ekadashi", "Dwadashi", "Trayodashi", "Chaturdashi")
YOGA_NAMES = ("Vishkambha", "Priti", "Ayushman", "Saubhagya", "Shobhana", "Atiganda", "Sukarma",
              "Dhriti", "Shula", "Ganda", "Vriddhi", "Dhruva", "Vyaghata", "Harshana", "Vajra",
              "Siddhi", "Vyatipata", "Variyana", "Parigha", "Shiva", "Siddha", "Sadhya", "Shubha",
              "Shukla", "Brahma", "Indra", "Vaidhriti")
KARANA_MOVABLE = ("Bava", "Balava", "Kaulava", "Taitila", "Gara", "Vanija", "Vishti")
VARA_NAMES = ("Somavara", "Mangalavara", "Budhavara", "Guruvara", "Shukravara", "Shanivara", "Ravivara")
VARA_LORDS = ("moon", "mars", "mercury", "jupiter", "venus", "saturn", "sun")


def tithi(sun_lon: float, moon_lon: float) -> dict:
    diff = (moon_lon - sun_lon) % 360
    n = int(diff // 12)  # 0..29
    paksha = "shukla" if n < 15 else "krishna"
    k = n % 15
    if k == 14:
        name = "Purnima" if paksha == "shukla" else "Amavasya"
    else:
        name = TITHI_NAMES[k]
    return {"number": n + 1, "name": name, "paksha": paksha, "fraction_elapsed": (diff % 12) / 12}


def yoga(sun_sid: float, moon_sid: float) -> dict:
    total = (sun_sid + moon_sid) % 360
    n = int(total // NAKSHATRA_SPAN)
    return {"number": n + 1, "name": YOGA_NAMES[n]}


def karana(sun_lon: float, moon_lon: float) -> dict:
    k = int(((moon_lon - sun_lon) % 360) // 6)  # 0..59
    if k == 0:
        name = "Kimstughna"
    elif k <= 56:
        name = KARANA_MOVABLE[(k - 1) % 7]
    else:
        name = ("Shakuni", "Chatushpada", "Naga")[k - 57]
    return {"number": k + 1, "name": name}


def vara(local_date_at_sunrise: datetime) -> dict:
    wd = local_date_at_sunrise.weekday()  # Monday=0
    return {"name": VARA_NAMES[wd], "lord": VARA_LORDS[wd]}


MANGLIK_HOUSES = (1, 2, 4, 7, 8, 12)


def manglik(mars_sign: int, lagna_sign: int | None, moon_sign: int, venus_sign: int) -> dict:
    def house_from(ref: int) -> int:
        return (mars_sign - ref) % 12 + 1

    refs = {"moon": moon_sign, "venus": venus_sign}
    if lagna_sign is not None:
        refs = {"lagna": lagna_sign, **refs}
    found = {k: house_from(v) for k, v in refs.items()}
    present = {k: h in MANGLIK_HOUSES for k, h in found.items()}
    mitigations = []
    if mars_sign in (0, 7):
        mitigations.append("Mars in its own sign (Aries or Scorpio) is regarded by many traditions as reducing the dosha.")
    if mars_sign == 9:
        mitigations.append("Mars exalted in Capricorn is regarded by many traditions as reducing the dosha.")
    primary = "lagna" if "lagna" in present else "moon"
    return {
        "mars_house_from": found,
        "dosha_from": present,
        "is_manglik": present[primary],
        "reference": primary,
        "mitigating_factors": mitigations,
        "note": "Manglik conventions and cancellation rules differ between lineages. This is a traditional indicator, not a prediction.",
    }


__all__ = ["nakshatra_info", "navamsa_sign", "dignity", "vimshottari", "current_dasha", "tithi", "yoga",
           "karana", "vara", "manglik", "sign_index"]
