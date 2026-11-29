"""Validation against published reference values (Meeus examples, known
astronomical events, IANA timezone history) and structural invariants."""
from datetime import datetime, timezone

import pytest

from caelum_engine import astronomy as astro
from caelum_engine.api import compute
from caelum_engine.ayanamsa import ayanamsa
from caelum_engine.chart import BirthInput, ChartOptions, vedic_chart, western_chart
from caelum_engine.compat import ashtakoota
from caelum_engine.events import upcoming_events
from caelum_engine.timeplace import geocoder, resolve_local_time
from caelum_engine.vedic import nakshatra_info, navamsa_sign, tithi
from caelum_engine.zodiac import sign_index

ARCSEC = 1 / 3600


def utc(*a):
    return datetime(*a, tzinfo=timezone.utc)


def tt(*a):
    return astro.jd_tt_from_ut(astro.julian_day(utc(*a)))


# --------------------------------------------------------------- Meeus reference examples
def test_meeus_47a_moon():
    lon, lat = astro.moon_geocentric(astro.centuries(2448724.5))
    assert lon == pytest.approx(133.162655, abs=5 * ARCSEC)
    assert lat == pytest.approx(-3.229126, abs=10 * ARCSEC)


def test_meeus_25a_sun():
    lon, _, r = astro.sun_apparent(astro.centuries(2448908.5))
    assert lon == pytest.approx(199.90988, abs=0.01)
    assert r == pytest.approx(0.99766, abs=1e-4)


def test_meeus_33a_venus():
    lon, lat, _ = astro.planet_apparent("venus", astro.centuries(2448976.5))
    assert lon == pytest.approx(313.08102, abs=30 * ARCSEC)
    assert lat == pytest.approx(-2.08474, abs=30 * ARCSEC)


def test_meeus_12a_sidereal_time():
    assert astro.gmst_deg(2446895.5) == pytest.approx(197.693195, abs=1e-5)


def test_julian_day_j2000():
    assert astro.julian_day(utc(2000, 1, 1, 12)) == pytest.approx(2451545.0)


# --------------------------------------------------------------- known events
def test_great_conjunction_2020():
    t = astro.centuries(tt(2020, 12, 21, 18, 20))
    jup = astro.planet_apparent("jupiter", t)[0]
    sat = astro.planet_apparent("saturn", t)[0]
    assert jup == pytest.approx(300.48, abs=0.1)
    assert abs(jup - sat) < 0.2


def test_march_equinox_2024():
    before = astro.sun_apparent(astro.centuries(tt(2024, 3, 20, 2, 40)))[0]
    after = astro.sun_apparent(astro.centuries(tt(2024, 3, 20, 3, 30)))[0]
    assert sign_index(before) == 11 and sign_index(after) == 0


def test_makar_sankranti_2024_lahiri():
    # Sidereal Sun entered Capricorn on 15 Jan 2024 around 02:54 IST (21:24 UTC on the 14th)
    for when, expected in ((utc(2024, 1, 14, 18, 0), 8), (utc(2024, 1, 15, 1, 0), 9)):
        jd = astro.jd_tt_from_ut(astro.julian_day(when))
        sid = astro.norm360(astro.sun_apparent(astro.centuries(jd))[0] - ayanamsa(jd, "lahiri"))
        assert sign_index(sid) == expected


def test_full_moon_april_2024_found():
    ev = upcoming_events(utc(2024, 4, 20), 7)
    full = [e for e in ev if e.get("phase") == "full_moon"]
    assert full and full[0]["at"].startswith("2024-04-23T23:")


def test_lahiri_definition_epoch():
    # Lahiri ayanamsa is ~23 deg 15' around 21 March 1956
    assert ayanamsa(tt(1956, 3, 21), "lahiri") == pytest.approx(23.25, abs=0.02)


# --------------------------------------------------------------- time and place
def test_historical_timezone_india_war_time():
    r = resolve_local_time("1943-06-01", "10:00", "Asia/Kolkata")
    assert r.utc_offset_hours == 6.5


def test_dst_gap_flagged():
    r = resolve_local_time("2024-03-10", "02:30", "America/New_York")
    assert any("did not exist" in n for n in r.notes)


def test_dst_overlap_flagged():
    r = resolve_local_time("2024-11-03", "01:30", "America/New_York")
    assert any("occurred twice" in n for n in r.notes)


def test_geocoder_offline():
    res = geocoder().search("kolk")
    assert res and res[0].timezone == "Asia/Kolkata"
    assert geocoder().search("sao paulo")[0].country == "Brazil"


# --------------------------------------------------------------- Vedic invariants
def test_nakshatra_and_navamsa_boundaries():
    assert nakshatra_info(0.0)["name"] == "Ashwini"
    assert nakshatra_info(13.34)["name"] == "Bharani"
    assert nakshatra_info(359.9)["name"] == "Revati" and nakshatra_info(359.9)["pada"] == 4
    assert navamsa_sign(0.5) == 0          # Aries -> Aries (movable)
    assert navamsa_sign(30.5) == 9         # Taurus -> starts at Capricorn (fixed)
    assert navamsa_sign(60.5) == 6         # Gemini -> starts at Libra (dual)


def test_tithi():
    assert tithi(0, 160)["name"] == "Chaturdashi"
    assert tithi(0, 179)["name"] == "Purnima"
    assert tithi(0, 180.5)["paksha"] == "krishna"
    assert tithi(0, 359)["name"] == "Amavasya"


BIRTH = BirthInput("1990-08-15", "06:30", 22.5726, 88.3639, "Asia/Kolkata")


def test_vimshottari_structure():
    v = vedic_chart(BIRTH)
    mds = v["dasha"]["mahadashas"]
    assert len(mds) == 9 and sum(m["years"] for m in mds) == 120
    first = mds[0]
    assert first["start"] <= v["birth"]["utc_time"] <= first["end"]
    for m in mds:
        assert m["antardashas"][0]["lord"] == m["lord"]
        assert m["antardashas"][0]["start"] == m["start"]
        assert m["antardashas"][-1]["end"][:16] == m["end"][:16]


def test_vedic_whole_sign_houses():
    v = vedic_chart(BIRTH)
    lagna = v["lagna"]["sign_index"]
    for g in v["grahas"]:
        assert g["house"] == (g["sign_index"] - lagna) % 12 + 1
    rahu = next(g for g in v["grahas"] if g["key"] == "rahu")["longitude"]
    ketu = next(g for g in v["grahas"] if g["key"] == "ketu")["longitude"]
    assert abs(astro.norm180(rahu - ketu)) == pytest.approx(180, abs=1e-6)


def test_sidereal_offset_matches_ayanamsa():
    w, v = western_chart(BIRTH), vedic_chart(BIRTH)
    ws = next(p for p in w["planets"] if p["key"] == "sun")["longitude"]
    vs = next(g for g in v["grahas"] if g["key"] == "sun")["longitude"]
    assert astro.norm360(ws - vs) == pytest.approx(v["options"]["ayanamsa_value"], abs=1e-4)


def test_ashtakoota_bounds_and_nadi():
    same = ashtakoota(45.0, 45.0)
    assert same["doshas"]["nadi_dosha"] is True
    for a in range(0, 360, 17):
        for b in range(0, 360, 23):
            r = ashtakoota(float(a), float(b))
            assert 0 <= r["total"] <= 36
            assert r["total"] == sum(k["score"] for k in r["kootas"])


# --------------------------------------------------------------- Western / houses
@pytest.mark.parametrize("system", ["placidus", "equal", "whole_sign"])
def test_house_systems(system):
    w = western_chart(BIRTH, ChartOptions(house_system=system))
    cusps = [c["longitude"] for c in w["houses"]["cusps"]]
    asc = w["angles"]["ascendant"]["longitude"]
    if system == "placidus":
        assert cusps[0] == pytest.approx(asc)
        assert cusps[9] == pytest.approx(w["angles"]["midheaven"]["longitude"])
    if system == "equal":
        assert all(astro.norm360(cusps[i + 1] - cusps[i]) == pytest.approx(30) for i in range(11))
    if system == "whole_sign":
        assert cusps[0] % 30 == pytest.approx(0)
    spans = [astro.norm360(cusps[(i + 1) % 12] - cusps[i]) for i in range(12)]
    assert sum(spans) == pytest.approx(360)


def test_placidus_polar_fallback():
    w = western_chart(BirthInput("1990-06-21", "12:00", 69.6492, 18.9553, "Europe/Oslo"))
    assert w["houses"]["system"] == "equal"
    assert w["reliability"]["warnings"]


def test_ascendant_on_eastern_horizon():
    # The ascendant must have zero altitude-like property: Sun at sunrise ~ ascendant longitude
    sr = astro.find_sun_event(astro.julian_day(utc(2024, 6, 1, 18)), 22.5726, 88.3639, True)
    asc = astro.ascendant_mc(sr, 22.5726, 88.3639)[0]
    sun = astro.sun_apparent(astro.centuries(astro.jd_tt_from_ut(sr)))[0]
    assert abs(astro.norm180(asc - sun)) < 1.5  # refraction/semi-diameter offset


def test_unknown_time_marks_unavailable():
    w = western_chart(BirthInput("1990-08-15", None, 22.5726, 88.3639, "Asia/Kolkata"))
    assert w["angles"] is None and w["houses"] is None and "houses" in w["reliability"]["unavailable"]
    v = vedic_chart(BirthInput("1990-08-15", None, 22.5726, 88.3639, "Asia/Kolkata"))
    assert v["lagna"] is None and "lagna" in v["reliability"]["unavailable"]


def test_approximate_time_warns_when_rising_sign_uncertain():
    b = BirthInput("1990-08-15", "06:30", 22.5726, 88.3639, "Asia/Kolkata", "approximate", 120)
    assert any("rising sign" in w for w in western_chart(b)["reliability"]["warnings"])


def test_retrograde_detection_mercury_2024():
    # Mercury was retrograde 2024-04-01 .. 2024-04-25
    from caelum_engine.ephemeris import get_provider
    assert get_provider().position("mercury", tt(2024, 4, 10)).retrograde
    assert not get_provider().position("mercury", tt(2024, 5, 10)).retrograde


# --------------------------------------------------------------- dispatcher
def test_compute_dispatcher_validates():
    with pytest.raises(Exception):
        compute("chart", {"system": "western", "birth": {"date": "1990-13-99", "latitude": 0, "longitude": 0, "timezone": "UTC"}})
    out = compute("chart", {"system": "vedic", "birth": {"date": "1990-08-15", "time": "06:30", "latitude": 22.57,
                                                          "longitude": 88.36, "timezone": "Asia/Kolkata"}})
    assert out["system"] == "vedic"
