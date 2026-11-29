"""Reference data shared by the Western and Vedic modules.

Names are stable identifiers (English keys). Display names are resolved by
the i18n layer, never hardcoded in the UI.
"""
from __future__ import annotations

SIGNS = ("aries", "taurus", "gemini", "cancer", "leo", "virgo",
         "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces")

SIGN_NAMES_EN = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
                 "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")

RASHI_NAMES = ("Mesha", "Vrishabha", "Mithuna", "Karka", "Simha", "Kanya",
               "Tula", "Vrishchika", "Dhanu", "Makara", "Kumbha", "Meena")

SIGN_ELEMENT = ("fire", "earth", "air", "water") * 3
SIGN_MODALITY = ("cardinal", "fixed", "mutable") * 4

# Traditional (Vedic) rulers, by sign index
SIGN_LORD = ("mars", "venus", "mercury", "moon", "sun", "mercury",
             "venus", "mars", "jupiter", "saturn", "saturn", "jupiter")

NAKSHATRAS = (
    "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra", "Punarvasu", "Pushya",
    "Ashlesha", "Magha", "Purva Phalguni", "Uttara Phalguni", "Hasta", "Chitra", "Swati",
    "Vishakha", "Anuradha", "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana",
    "Dhanishta", "Shatabhisha", "Purva Bhadrapada", "Uttara Bhadrapada", "Revati",
)

NAKSHATRA_SPAN = 360.0 / 27.0
PADA_SPAN = NAKSHATRA_SPAN / 4.0

DASHA_ORDER = ("ketu", "venus", "sun", "moon", "mars", "rahu", "jupiter", "saturn", "mercury")
DASHA_YEARS = {"ketu": 7, "venus": 20, "sun": 6, "moon": 10, "mars": 7,
               "rahu": 18, "jupiter": 16, "saturn": 19, "mercury": 17}


def nakshatra_lord(index: int) -> str:
    return DASHA_ORDER[index % 9]


PLANET_NAMES_EN = {
    "sun": "Sun", "moon": "Moon", "mercury": "Mercury", "venus": "Venus", "mars": "Mars",
    "jupiter": "Jupiter", "saturn": "Saturn", "uranus": "Uranus", "neptune": "Neptune",
    "pluto": "Pluto", "rahu": "Rahu", "ketu": "Ketu", "north_node": "North Node",
    "south_node": "South Node",
}

GRAHA_SANSKRIT = {"sun": "Surya", "moon": "Chandra", "mars": "Mangala", "mercury": "Budha",
                  "jupiter": "Guru", "venus": "Shukra", "saturn": "Shani", "rahu": "Rahu", "ketu": "Ketu"}

EXALTATION_SIGN = {"sun": 0, "moon": 1, "mars": 9, "mercury": 5, "jupiter": 3, "venus": 11, "saturn": 6}
DEBILITATION_SIGN = {k: (v + 6) % 12 for k, v in EXALTATION_SIGN.items()}
OWN_SIGNS = {"sun": (4,), "moon": (3,), "mars": (0, 7), "mercury": (2, 5),
             "jupiter": (8, 11), "venus": (1, 6), "saturn": (9, 10)}


def sign_index(longitude: float) -> int:
    return int(longitude // 30) % 12


def format_dms(longitude: float) -> str:
    within = longitude % 30
    d = int(within)
    m_float = (within - d) * 60
    m = int(m_float)
    s = int(round((m_float - m) * 60))
    if s == 60:
        s, m = 0, m + 1
    if m == 60:
        m, d = 0, d + 1
    return f"{d}°{m:02d}′{s:02d}″"
