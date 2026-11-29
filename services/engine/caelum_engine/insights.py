"""Deterministic daily insights built from real transits (no language model).

Output is structured (keys + parameters) so the client can localise it, plus
an English rendering. Wording is reflective and non-deterministic in tone:
it describes themes, never guaranteed outcomes.
"""
from __future__ import annotations

from datetime import datetime

from .chart import transits
from .zodiac import PLANET_NAMES_EN, SIGN_NAMES_EN, SIGNS

HOUSE_THEMES = {
    1: "self-presentation and how you meet the day",
    2: "resources, values and what feels steady",
    3: "conversations, errands and learning",
    4: "home, roots and private life",
    5: "creativity, play and romance",
    6: "routines, work rhythms and wellbeing habits",
    7: "partnerships and one-to-one connections",
    8: "shared resources, intimacy and letting go",
    9: "perspective, travel and big ideas",
    10: "vocation, reputation and long-term aims",
    11: "friends, community and hopes",
    12: "rest, reflection and what happens behind the scenes",
}

ASPECT_TONES = {
    "conjunction": "brings {t} and your natal {n} together, concentrating their themes",
    "trine": "lets {t} flow easily with your natal {n}",
    "sextile": "opens a small opportunity between {t} and your natal {n}",
    "square": "creates friction between {t} and your natal {n} that can push useful change",
    "opposition": "asks you to balance {t} with your natal {n}",
    "quincunx": "asks for an adjustment between {t} and your natal {n}",
}

PHASE_LINES = {
    "new_moon": "A New Moon favours setting quiet intentions.",
    "waxing_crescent": "The waxing crescent suits first steps.",
    "first_quarter": "The first-quarter Moon rewards decisive effort.",
    "waxing_gibbous": "The waxing gibbous Moon is good for refining.",
    "full_moon": "A Full Moon tends to bring things into view.",
    "waning_gibbous": "The waning gibbous Moon suits sharing what you've learned.",
    "last_quarter": "The last-quarter Moon is a time to release what no longer fits.",
    "waning_crescent": "The waning crescent invites rest before the next cycle.",
}

FAST = {"moon", "sun", "mercury", "venus", "mars"}


def daily_insight(natal: dict, moment: datetime) -> dict:
    tr = transits(natal, moment)
    moon = next(p for p in tr["positions"] if p["key"] == "moon")
    phase = tr["moon_phase"]["phase"]
    parts: list[str] = []
    data: dict = {"moon_sign": moon["sign"], "phase": phase, "system": natal["system"]}

    house = moon.get("natal_house") or moon.get("house_from_lagna") or moon.get("house_from_moon")
    house_basis = "natal_house" if moon.get("natal_house") else "lagna" if moon.get("house_from_lagna") else "moon"
    data["moon_house"] = house
    data["house_basis"] = house_basis

    if house:
        parts.append(f"The Moon moves through {SIGN_NAMES_EN[SIGNS.index(moon['sign'])]} in your "
                     f"{_ordinal(house)} house, putting the emphasis on {HOUSE_THEMES[house]}.")
    else:
        parts.append(f"The Moon is in {SIGN_NAMES_EN[SIGNS.index(moon['sign'])]} today.")

    top = None
    if natal["system"] == "western":
        candidates = [a for a in tr.get("aspects_to_natal", []) if a["transiting"] in FAST and a["transiting"] != "moon"]
        candidates += [a for a in tr.get("aspects_to_natal", []) if a["transiting"] == "moon"]
        if candidates:
            top = candidates[0]
            tone = ASPECT_TONES[top["aspect"]].format(t=PLANET_NAMES_EN[top["transiting"]],
                                                      n=PLANET_NAMES_EN.get(top["natal"], top["natal"].title()))
            parts.append(f"Today's strongest transit {tone}.")
            data["top_transit"] = top
    else:
        ss = tr.get("sade_sati", {})
        if ss.get("active"):
            parts.append("Saturn is moving through the signs around your natal Moon (Sade Sati), a traditional time for patience and steady responsibility.")
        data["sade_sati"] = ss.get("active", False)

    parts.append(PHASE_LINES[phase])
    retro = [p["key"] for p in tr["positions"] if p.get("retrograde") and p["key"] in ("mercury", "venus", "mars")]
    if retro:
        names = " and ".join(PLANET_NAMES_EN[r] for r in retro)
        parts.append(f"{names} {'is' if len(retro) == 1 else 'are'} retrograde, which traditionally favours review over new launches.")
        data["retrograde"] = retro

    return {"date": moment.date().isoformat(), "text": " ".join(parts), "data": data,
            "basis": "Calculated from today's planetary positions against your chart.",
            "disclaimer": "Astrology is an interpretive tradition, not a scientific prediction."}


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
