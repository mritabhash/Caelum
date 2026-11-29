"""Relationship compatibility, computed separately per tradition.

* Vedic: Ashtakoota (Guna Milan, 36 points) from both Moons.
* Western: synastry aspects and composite (midpoint) chart.
"""
from __future__ import annotations

from . import astronomy as astro
from .chart import find_aspects
from .zodiac import NAKSHATRAS, SIGN_LORD, SIGN_NAMES_EN, SIGNS, sign_index

# --- Varna (1)
VARNA_RANK = {3: 4, 7: 4, 11: 4, 0: 3, 4: 3, 8: 3, 1: 2, 5: 2, 9: 2, 2: 1, 6: 1, 10: 1}
VARNA_NAME = {4: "Brahmin", 3: "Kshatriya", 2: "Vaishya", 1: "Shudra"}


def _vashya_group(sid_lon: float) -> str:
    s = sign_index(sid_lon)
    within = sid_lon % 30
    if s in (0, 1):
        return "chatushpada"
    if s == 8:
        return "manava" if within < 15 else "chatushpada"
    if s == 9:
        return "chatushpada" if within < 15 else "jalachara"
    if s in (2, 5, 6, 10):
        return "manava"
    if s in (3, 11):
        return "jalachara"
    if s == 4:
        return "vanachara"
    return "keeta"  # scorpio


VASHYA_TABLE = {
    "chatushpada": {"chatushpada": 2, "manava": 1, "jalachara": 1, "vanachara": 0.5, "keeta": 1},
    "manava": {"chatushpada": 1, "manava": 2, "jalachara": 0.5, "vanachara": 0, "keeta": 1},
    "jalachara": {"chatushpada": 1, "manava": 0.5, "jalachara": 2, "vanachara": 1, "keeta": 1},
    "vanachara": {"chatushpada": 0.5, "manava": 0, "jalachara": 1, "vanachara": 2, "keeta": 0},
    "keeta": {"chatushpada": 1, "manava": 1, "jalachara": 1, "vanachara": 0, "keeta": 2},
}

YONI = ("horse", "elephant", "sheep", "serpent", "serpent", "dog", "cat", "sheep", "cat", "rat", "rat", "cow",
        "buffalo", "tiger", "buffalo", "tiger", "deer", "deer", "dog", "monkey", "mongoose", "monkey", "lion",
        "horse", "lion", "cow", "elephant")
YONI_ENEMIES = {frozenset(p) for p in (("horse", "buffalo"), ("elephant", "lion"), ("sheep", "monkey"),
                                       ("serpent", "mongoose"), ("dog", "deer"), ("cat", "rat"), ("cow", "tiger"))}

FRIENDS = {
    "sun": ({"moon", "mars", "jupiter"}, {"mercury"}, {"venus", "saturn"}),
    "moon": ({"sun", "mercury"}, {"mars", "jupiter", "venus", "saturn"}, set()),
    "mars": ({"sun", "moon", "jupiter"}, {"venus", "saturn"}, {"mercury"}),
    "mercury": ({"sun", "venus"}, {"mars", "jupiter", "saturn"}, {"moon"}),
    "jupiter": ({"sun", "moon", "mars"}, {"saturn"}, {"mercury", "venus"}),
    "venus": ({"mercury", "saturn"}, {"mars", "jupiter"}, {"sun", "moon"}),
    "saturn": ({"mercury", "venus"}, {"jupiter"}, {"sun", "moon", "mars"}),
}


def _relation(a: str, b: str) -> str:
    f, n, _e = FRIENDS[a]
    return "friend" if b in f else "neutral" if b in n else "enemy"


GANA = {}
for _i in (0, 4, 6, 7, 12, 14, 16, 21, 26):
    GANA[_i] = "deva"
for _i in (1, 3, 5, 10, 11, 19, 20, 24, 25):
    GANA[_i] = "manushya"
for _i in (2, 8, 9, 13, 15, 17, 18, 22, 23):
    GANA[_i] = "rakshasa"
GANA_TABLE = {"deva": {"deva": 6, "manushya": 6, "rakshasa": 1},
              "manushya": {"deva": 5, "manushya": 6, "rakshasa": 0},
              "rakshasa": {"deva": 1, "manushya": 0, "rakshasa": 6}}

NADI = {}
for _i in (0, 5, 6, 11, 12, 17, 18, 23, 24):
    NADI[_i] = "adi"
for _i in (1, 4, 7, 10, 13, 16, 19, 22, 25):
    NADI[_i] = "madhya"
for _i in (2, 3, 8, 9, 14, 15, 20, 21, 26):
    NADI[_i] = "antya"


def ashtakoota(person_a_moon_sid: float, person_b_moon_sid: float) -> dict:
    """Guna Milan. Traditionally person A is the groom and person B the bride;
    the platform labels them neutrally and the asymmetric kootas (Varna, Gana,
    Tara direction) are reported for both orderings where it matters."""
    a, b = person_a_moon_sid, person_b_moon_sid
    sa, sb = sign_index(a), sign_index(b)
    na, nb = int(a // (360 / 27)) % 27, int(b // (360 / 27)) % 27

    varna = 1.0 if VARNA_RANK[sa] >= VARNA_RANK[sb] else 0.0
    vashya = float(VASHYA_TABLE[_vashya_group(a)][_vashya_group(b)])

    def tara_ok(frm: int, to: int) -> bool:
        r = ((to - frm) % 27 + 1) % 9
        return r not in (3, 5, 7)

    tara = (1.5 if tara_ok(nb, na) else 0) + (1.5 if tara_ok(na, nb) else 0)

    ya, yb = YONI[na], YONI[nb]
    yoni = 4.0 if ya == yb else 0.0 if frozenset((ya, yb)) in YONI_ENEMIES else 2.0

    la, lb = SIGN_LORD[sa], SIGN_LORD[sb]
    if la == lb:
        maitri = 5.0
    else:
        r1, r2 = _relation(la, lb), _relation(lb, la)
        pair = sorted((r1, r2))
        maitri = {("friend", "friend"): 5, ("friend", "neutral"): 4, ("neutral", "neutral"): 3,
                  ("enemy", "friend"): 1, ("enemy", "neutral"): 0.5, ("enemy", "enemy"): 0}[tuple(pair)]  # type: ignore[index]

    gana = float(GANA_TABLE[GANA[na]][GANA[nb]])

    dist = (sa - sb) % 12 + 1
    bhakoot = 0.0 if dist in (2, 12, 5, 9, 6, 8) else 7.0

    nadi = 0.0 if NADI[na] == NADI[nb] else 8.0

    kootas = [
        {"key": "varna", "max": 1, "score": varna, "detail": f"{VARNA_NAME[VARNA_RANK[sa]]} / {VARNA_NAME[VARNA_RANK[sb]]}"},
        {"key": "vashya", "max": 2, "score": vashya, "detail": f"{_vashya_group(a)} / {_vashya_group(b)}"},
        {"key": "tara", "max": 3, "score": tara, "detail": f"{NAKSHATRAS[na]} / {NAKSHATRAS[nb]}"},
        {"key": "yoni", "max": 4, "score": yoni, "detail": f"{ya} / {yb}"},
        {"key": "graha_maitri", "max": 5, "score": float(maitri), "detail": f"{la} / {lb}"},
        {"key": "gana", "max": 6, "score": gana, "detail": f"{GANA[na]} / {GANA[nb]}"},
        {"key": "bhakoot", "max": 7, "score": bhakoot, "detail": f"{SIGN_NAMES_EN[sa]} / {SIGN_NAMES_EN[sb]}"},
        {"key": "nadi", "max": 8, "score": nadi, "detail": f"{NADI[na]} / {NADI[nb]}"},
    ]
    total = sum(k["score"] for k in kootas)
    return {
        "system": "ashtakoota",
        "total": total,
        "max": 36,
        "kootas": kootas,
        "doshas": {"nadi_dosha": nadi == 0, "bhakoot_dosha": bhakoot == 0},
        "conventions": "Yoni uses a simplified scale (same 4, sworn enemies 0, otherwise 2). Vashya and Gana follow a common North Indian table; lineages differ.",
        "note": "Guna Milan is a traditional matching method. A score describes traditional compatibility themes, not the future of a relationship.",
    }


def synastry(chart_a: dict, chart_b: dict) -> dict:
    if chart_a["system"] != "western" or chart_b["system"] != "western":
        raise ValueError("synastry requires two Western charts")
    pa = [p for p in chart_a["planets"] if p["key"] != "south_node"]
    pb = [p for p in chart_b["planets"] if p["key"] != "south_node"]
    generational = {"uranus", "neptune", "pluto", "north_node"}
    aspects = [a for a in find_aspects(pa, pb, orbs={"conjunction": 6, "opposition": 6, "square": 5, "trine": 5,
                                                     "sextile": 4, "quincunx": 2})
               if not (a["a"] in generational and a["b"] in generational)]
    composite = []
    for x, y in zip(pa, pb):
        diff = astro.norm180(y["longitude"] - x["longitude"])
        mid = astro.norm360(x["longitude"] + diff / 2)
        composite.append({"key": x["key"], "longitude": round(mid, 4), "sign": SIGNS[sign_index(mid)]})
    harmonious = sum(1 for a in aspects if a["aspect"] in ("trine", "sextile"))
    challenging = sum(1 for a in aspects if a["aspect"] in ("square", "opposition", "quincunx"))
    return {"system": "western_synastry", "aspects": aspects, "composite": composite,
            "summary": {"harmonious": harmonious, "challenging": challenging,
                        "conjunctions": sum(1 for a in aspects if a["aspect"] == "conjunction")}}
