"""Compact, token-efficient chart summaries for model context. Values are
copied from engine output only."""
from __future__ import annotations


def compact_chart(chart: dict | None) -> dict | None:
    if not chart:
        return None
    if chart["system"] == "western":
        return {
            "system": "western", "zodiac": "tropical",
            "house_system": chart["options"].get("house_system"),
            "big_three": chart["big_three"],
            "planets": [{k: p.get(k) for k in ("key", "sign", "dms", "house", "retrograde")} for p in chart["planets"]],
            "angles": {k: {"sign": v["sign"], "dms": v["dms"]} for k, v in (chart.get("angles") or {}).items()} or None,
            "houses_brief": [{"house": c["house"], "sign": c["sign"]} for c in (chart.get("houses") or {}).get("cusps", [])],
            "aspects": chart["aspects"][:12],
            "balance": chart["balance"],
            "reliability": chart["reliability"],
        }
    return {
        "system": "vedic", "zodiac": "sidereal",
        "ayanamsa": chart["options"]["ayanamsa"],
        "lagna": {k: chart["lagna"][k] for k in ("sign", "rashi", "dms", "lord")} if chart.get("lagna") else None,
        "moon_sign": chart["moon_sign"],
        "janma_nakshatra": {k: chart["janma_nakshatra"][k] for k in ("name", "pada", "lord")},
        "grahas": [{"key": g["key"], "sign": g["sign"], "rashi": g["rashi"], "dms": g["dms"], "house": g.get("house"),
                    "nakshatra": g["nakshatra"]["name"], "pada": g["nakshatra"]["pada"], "dignity": g["dignity"],
                    "retrograde": g["retrograde"]} for g in chart["grahas"]],
        "bhavas": chart.get("bhavas"),
        "current_dasha": chart.get("current_dasha"),
        "manglik": {k: chart["manglik"][k] for k in ("is_manglik", "reference", "mars_house_from")},
        "panchang_at_birth": {k: chart["panchang"][k]["name"] for k in ("tithi", "nakshatra", "yoga", "karana", "vara")},
        "reliability": chart["reliability"],
    }
