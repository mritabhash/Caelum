"""Deterministic astronomical core.

Built-in ephemeris ("caelum-analytic"):
  * Sun      - Meeus, Astronomical Algorithms (2nd ed.) ch. 25 (~0.01 deg)
  * Moon     - Meeus ch. 47 (ELP-2000/82 truncated, ~10 arcsec in longitude)
  * Planets  - JPL "Approximate Positions of the Planets" (Standish), Keplerian
               elements valid 1800-2050, with light-time and aberration.
               Typical geocentric error: inner planets < 1', Jupiter/Saturn
               up to ~10'.
  * Nodes    - Meeus mean node, with true-node correction terms.

These accuracies are sufficient for sign, nakshatra and house placement in
almost all cases. For professional-grade precision, plug in Swiss Ephemeris
through the EphemerisProvider interface in ephemeris.py (note its AGPL /
commercial dual licence).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone

DEG = math.pi / 180.0
J2000 = 2451545.0


def norm360(x: float) -> float:
    x = math.fmod(x, 360.0)
    return x + 360.0 if x < 0 else x


def norm180(x: float) -> float:
    x = norm360(x)
    return x - 360.0 if x > 180.0 else x


def sind(x: float) -> float:
    return math.sin(x * DEG)


def cosd(x: float) -> float:
    return math.cos(x * DEG)


def atan2d(y: float, x: float) -> float:
    return math.atan2(y, x) / DEG


# --------------------------------------------------------------------------- time

def julian_day(dt_utc: datetime) -> float:
    """Julian Day (UT) for an aware datetime."""
    if dt_utc.tzinfo is None:
        raise ValueError("datetime must be timezone-aware")
    d = dt_utc.astimezone(timezone.utc)
    y, m = d.year, d.month
    day = d.day + (d.hour + (d.minute + (d.second + d.microsecond / 1e6) / 60.0) / 60.0) / 24.0
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4  # Gregorian calendar
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + day + b - 1524.5


def delta_t_seconds(year: float) -> float:
    """Espenak & Meeus (2006) polynomial approximation of TT-UT."""
    y = year
    if y < 1800:
        t = (y - 1700) / 100
        return 8.83 + 16.03 * t - 59.285 * t**2 + 133.36 * t**3 - 205.09 * t**4  # rough
    if y < 1860:
        t = y - 1800
        return (13.72 - 0.332447 * t + 0.0068612 * t**2 + 0.0041116 * t**3 - 0.00037436 * t**4
                + 0.0000121272 * t**5 - 0.0000001699 * t**6 + 0.000000000875 * t**7)
    if y < 1900:
        t = y - 1860
        return 7.62 + 0.5737 * t - 0.251754 * t**2 + 0.01680668 * t**3 - 0.0004473624 * t**4 + t**5 / 233174
    if y < 1920:
        t = y - 1900
        return -2.79 + 1.494119 * t - 0.0598939 * t**2 + 0.0061966 * t**3 - 0.000197 * t**4
    if y < 1941:
        t = y - 1920
        return 21.20 + 0.84493 * t - 0.076100 * t**2 + 0.0020936 * t**3
    if y < 1961:
        t = y - 1950
        return 29.07 + 0.407 * t - t**2 / 233 + t**3 / 2547
    if y < 1986:
        t = y - 1975
        return 45.45 + 1.067 * t - t**2 / 260 - t**3 / 718
    if y < 2005:
        t = y - 2000
        return 63.86 + 0.3345 * t - 0.060374 * t**2 + 0.0017275 * t**3 + 0.000651814 * t**4 + 0.00002373599 * t**5
    if y < 2050:
        t = y - 2000
        return 62.92 + 0.32217 * t + 0.005589 * t**2
    if y < 2150:
        return -20 + 32 * ((y - 1820) / 100) ** 2 - 0.5628 * (2150 - y)
    u = (y - 1820) / 100
    return -20 + 32 * u * u


def jd_tt_from_ut(jd_ut: float) -> float:
    year = 2000.0 + (jd_ut - J2000) / 365.25
    return jd_ut + delta_t_seconds(year) / 86400.0


def centuries(jd_tt: float) -> float:
    return (jd_tt - J2000) / 36525.0


# --------------------------------------------------------------------------- nutation / obliquity

def nutation(t: float) -> tuple[float, float]:
    """(delta_psi, delta_eps) in degrees, Meeus ch. 22 low-precision (0.5")."""
    omega = 125.04452 - 1934.136261 * t
    l_sun = 280.4665 + 36000.7698 * t
    l_moon = 218.3165 + 481267.8813 * t
    dpsi = (-17.20 * sind(omega) - 1.32 * sind(2 * l_sun) - 0.23 * sind(2 * l_moon) + 0.21 * sind(2 * omega)) / 3600
    deps = (9.20 * cosd(omega) + 0.57 * cosd(2 * l_sun) + 0.10 * cosd(2 * l_moon) - 0.09 * cosd(2 * omega)) / 3600
    return dpsi, deps


def mean_obliquity(t: float) -> float:
    return 23.0 + 26.0 / 60 + (21.448 - 46.8150 * t - 0.00059 * t * t + 0.001813 * t**3) / 3600


def true_obliquity(t: float) -> float:
    return mean_obliquity(t) + nutation(t)[1]


# --------------------------------------------------------------------------- sidereal time

def gmst_deg(jd_ut: float) -> float:
    t = (jd_ut - J2000) / 36525.0
    return norm360(280.46061837 + 360.98564736629 * (jd_ut - J2000) + 0.000387933 * t * t - t**3 / 38710000)


def gast_deg(jd_ut: float) -> float:
    t = centuries(jd_tt_from_ut(jd_ut))
    dpsi, _ = nutation(t)
    return norm360(gmst_deg(jd_ut) + dpsi * cosd(true_obliquity(t)))


# --------------------------------------------------------------------------- Sun

def sun_apparent(t: float) -> tuple[float, float, float]:
    """Apparent geocentric ecliptic longitude (deg), latitude (0) and distance (AU)."""
    l0 = 280.46646 + 36000.76983 * t + 0.0003032 * t * t
    m = 357.52911 + 35999.05029 * t - 0.0001537 * t * t
    e = 0.016708634 - 0.000042037 * t - 0.0000001267 * t * t
    c = ((1.914602 - 0.004817 * t - 0.000014 * t * t) * sind(m)
         + (0.019993 - 0.000101 * t) * sind(2 * m) + 0.000289 * sind(3 * m))
    true_long = l0 + c
    nu = m + c
    r = 1.000001018 * (1 - e * e) / (1 + e * cosd(nu))
    omega = 125.04 - 1934.136 * t
    apparent = true_long - 0.00569 - 0.00478 * sind(omega)
    return norm360(apparent), 0.0, r


# --------------------------------------------------------------------------- Moon (Meeus ch. 47)

# D, M, M', F, coefficient for sum-l (1e-6 deg)
_MOON_LR = [
    (0, 0, 1, 0, 6288774), (2, 0, -1, 0, 1274027), (2, 0, 0, 0, 658314), (0, 0, 2, 0, 213618),
    (0, 1, 0, 0, -185116), (0, 0, 0, 2, -114332), (2, 0, -2, 0, 58793), (2, -1, -1, 0, 57066),
    (2, 0, 1, 0, 53322), (2, -1, 0, 0, 45758), (0, 1, -1, 0, -40923), (1, 0, 0, 0, -34720),
    (0, 1, 1, 0, -30383), (2, 0, 0, -2, 15327), (0, 0, 1, 2, -12528), (0, 0, 1, -2, 10980),
    (4, 0, -1, 0, 10675), (0, 0, 3, 0, 10034), (4, 0, -2, 0, 8548), (2, 1, -1, 0, -7888),
    (2, 1, 0, 0, -6766), (1, 0, -1, 0, -5163), (1, 1, 0, 0, 4987), (2, -1, 1, 0, 4036),
    (2, 0, 2, 0, 3994), (4, 0, 0, 0, 3861), (2, 0, -3, 0, 3665), (0, 1, -2, 0, -2689),
    (2, 0, -1, 2, -2602), (2, -1, -2, 0, 2390), (1, 0, 1, 0, -2348), (2, -2, 0, 0, 2236),
    (0, 1, 2, 0, -2120), (0, 2, 0, 0, -2069), (2, -2, -1, 0, 2048), (2, 0, 1, -2, -1773),
    (2, 0, 0, 2, -1595), (4, -1, -1, 0, 1215), (0, 0, 2, 2, -1110), (3, 0, -1, 0, -892),
    (2, 1, 1, 0, -810), (4, -1, -2, 0, 759), (0, 2, -1, 0, -713), (2, 2, -1, 0, -700),
    (2, 1, -2, 0, 691), (2, -1, 0, -2, 596), (4, 0, 1, 0, 549), (0, 0, 4, 0, 537),
    (4, -1, 0, 0, 520), (1, 0, -2, 0, -487), (2, 1, 0, -2, -399), (0, 0, 2, -2, -381),
    (1, 1, 1, 0, 351), (3, 0, -2, 0, -340), (4, 0, -3, 0, 330), (2, -1, 2, 0, 327),
    (0, 2, 1, 0, -323), (1, 1, -1, 0, 299), (2, 0, 3, 0, 294),
]

_MOON_B = [
    (0, 0, 0, 1, 5128122), (0, 0, 1, 1, 280602), (0, 0, 1, -1, 277693), (2, 0, 0, -1, 173237),
    (2, 0, -1, 1, 55413), (2, 0, -1, -1, 46271), (2, 0, 0, 1, 32573), (0, 0, 2, 1, 17198),
    (2, 0, 1, -1, 9266), (0, 0, 2, -1, 8822), (2, -1, 0, -1, 8216), (2, 0, -2, -1, 4324),
    (2, 0, 1, 1, 4200), (2, 1, 0, -1, -3359), (2, -1, -1, 1, 2463), (2, -1, 0, 1, 2211),
    (2, -1, -1, -1, 2065), (0, 1, -1, -1, -1870), (4, 0, -1, -1, 1828), (0, 1, 0, 1, -1794),
    (0, 0, 0, 3, -1749), (0, 1, -1, 1, -1565), (1, 0, 0, 1, -1491), (0, 1, 1, 1, -1475),
    (0, 1, 1, -1, -1410), (0, 1, 0, -1, -1344), (1, 0, 0, -1, -1335), (0, 0, 3, 1, 1107),
    (4, 0, 0, -1, 1021), (4, 0, -1, 1, 833),
]


def moon_fundamentals(t: float) -> tuple[float, float, float, float, float]:
    lp = 218.3164477 + 481267.88123421 * t - 0.0015786 * t * t + t**3 / 538841 - t**4 / 65194000
    d = 297.8501921 + 445267.1114034 * t - 0.0018819 * t * t + t**3 / 545868 - t**4 / 113065000
    m = 357.5291092 + 35999.0502909 * t - 0.0001536 * t * t + t**3 / 24490000
    mp = 134.9633964 + 477198.8675055 * t + 0.0087414 * t * t + t**3 / 69699 - t**4 / 14712000
    f = 93.2720950 + 483202.0175233 * t - 0.0036539 * t * t - t**3 / 3526000 + t**4 / 863310000
    return lp, d, m, mp, f


def moon_geocentric(t: float) -> tuple[float, float]:
    """Geocentric ecliptic longitude/latitude, mean equinox of date (no nutation)."""
    lp, d, m, mp, f = moon_fundamentals(t)
    e = 1 - 0.002516 * t - 0.0000074 * t * t
    a1 = 119.75 + 131.849 * t
    a2 = 53.09 + 479264.290 * t
    a3 = 313.45 + 481266.484 * t
    sl = 0.0
    for cd, cm, cmp, cf, coef in _MOON_LR:
        term = coef * sind(cd * d + cm * m + cmp * mp + cf * f)
        if abs(cm) == 1:
            term *= e
        elif abs(cm) == 2:
            term *= e * e
        sl += term
    sb = 0.0
    for cd, cm, cmp, cf, coef in _MOON_B:
        term = coef * sind(cd * d + cm * m + cmp * mp + cf * f)
        if abs(cm) == 1:
            term *= e
        elif abs(cm) == 2:
            term *= e * e
        sb += term
    sl += 3958 * sind(a1) + 1962 * sind(lp - f) + 318 * sind(a2)
    sb += (-2235 * sind(lp) + 382 * sind(a3) + 175 * sind(a1 - f) + 175 * sind(a1 + f)
           + 127 * sind(lp - mp) - 115 * sind(lp + mp))
    return norm360(lp + sl / 1e6), sb / 1e6


def moon_apparent(t: float) -> tuple[float, float]:
    lon, lat = moon_geocentric(t)
    return norm360(lon + nutation(t)[0]), lat


def lunar_node(t: float, true_node: bool = False) -> float:
    """Ascending node longitude (Rahu), apparent (nutation included)."""
    omega = 125.0445479 - 1934.1362891 * t + 0.0020754 * t * t + t**3 / 467441 - t**4 / 60616000
    if true_node:
        _, d, m, mp, f = moon_fundamentals(t)
        omega += (-1.4979 * sind(2 * (d - f)) - 0.1500 * sind(m) - 0.1226 * sind(2 * d)
                  + 0.1176 * sind(2 * f) - 0.0801 * sind(2 * (mp - f)))
    return norm360(omega + nutation(t)[0])


# --------------------------------------------------------------------------- planets (Standish)

# a, e, I, L, long.peri, long.node  and their rates per Julian century (J2000 ecliptic)
_ELEMENTS = {
    "mercury": ((0.38709927, 0.20563593, 7.00497902, 252.25032350, 77.45779628, 48.33076593),
                (0.00000037, 0.00001906, -0.00594749, 149472.67411175, 0.16047689, -0.12534081)),
    "venus": ((0.72333566, 0.00677672, 3.39467605, 181.97909950, 131.60246718, 76.67984255),
              (0.00000390, -0.00004107, -0.00078890, 58517.81538729, 0.00268329, -0.27769418)),
    "earth": ((1.00000261, 0.01671123, -0.00001531, 100.46457166, 102.93768193, 0.0),
              (0.00000562, -0.00004392, -0.01294668, 35999.37244981, 0.32327364, 0.0)),
    "mars": ((1.52371034, 0.09339410, 1.84969142, -4.55343205, -23.94362959, 49.55953891),
             (0.00001847, 0.00007882, -0.00813131, 19140.30268499, 0.44441088, -0.29257343)),
    "jupiter": ((5.20288700, 0.04838624, 1.30439695, 34.39644051, 14.72847983, 100.47390909),
                (-0.00011607, -0.00013253, -0.00183714, 3034.74612775, 0.21252668, 0.20469106)),
    "saturn": ((9.53667594, 0.05386179, 2.48599187, 49.95424423, 92.59887831, 113.66242448),
               (-0.00125060, -0.00050991, 0.00193609, 1222.49362201, -0.41897216, -0.28867794)),
    "uranus": ((19.18916464, 0.04725744, 0.77263783, 313.23810451, 170.95427630, 74.01692503),
               (-0.00196176, -0.00004397, -0.00242939, 428.48202785, 0.40805281, 0.04240589)),
    "neptune": ((30.06992276, 0.00859048, 1.77004347, -55.12002969, 44.96476227, 131.78422574),
                (0.00026291, 0.00005105, 0.00035372, 218.45945325, -0.32241464, -0.00508664)),
    "pluto": ((39.48211675, 0.24882730, 17.14001206, 238.92903833, 224.06891629, 110.30393684),
              (-0.00031596, 0.00005170, 0.00004818, 145.20780515, -0.04062942, -0.01183482)),
}


def _solve_kepler(m_deg: float, e: float) -> float:
    m = norm180(m_deg) * DEG
    big_e = m + e * math.sin(m)
    for _ in range(30):
        delta = (big_e - e * math.sin(big_e) - m) / (1 - e * math.cos(big_e))
        big_e -= delta
        if abs(delta) < 1e-12:
            break
    return big_e


def heliocentric_j2000(body: str, t: float) -> tuple[float, float, float]:
    """Heliocentric ecliptic rectangular coordinates (AU), J2000 ecliptic/equinox."""
    base, rate = _ELEMENTS[body]
    a, e, inc, mean_l, peri, node = (b + r * t for b, r in zip(base, rate))
    omega = peri - node
    big_e = _solve_kepler(mean_l - peri, e)
    xp = a * (math.cos(big_e) - e)
    yp = a * math.sqrt(1 - e * e) * math.sin(big_e)
    co, so = cosd(omega), sind(omega)
    cn, sn = cosd(node), sind(node)
    ci, si = cosd(inc), sind(inc)
    x = (co * cn - so * sn * ci) * xp + (-so * cn - co * sn * ci) * yp
    y = (co * sn + so * cn * ci) * xp + (-so * sn + co * cn * ci) * yp
    z = (so * si) * xp + (co * si) * yp
    return x, y, z


def precess_ecliptic_from_j2000(lon: float, lat: float, t: float) -> tuple[float, float]:
    """Rigorous ecliptic precession J2000 -> ecliptic/equinox of date (Meeus 21.5-21.7)."""
    eta = (47.0029 - 0.03302 * t + 0.000060 * t * t) * t / 3600
    pi_ = 174.876384 + (-869.8089 * t + 0.03536 * t * t) / 3600
    p = (5029.0966 * t + 1.11113 * t * t - 0.000006 * t**3) / 3600
    a_ = cosd(eta) * cosd(lat) * sind(pi_ - lon) - sind(eta) * sind(lat)
    b_ = cosd(lat) * cosd(pi_ - lon)
    c_ = cosd(eta) * sind(lat) + sind(eta) * cosd(lat) * sind(pi_ - lon)
    new_lon = p + pi_ - atan2d(a_, b_)
    return norm360(new_lon), math.asin(max(-1.0, min(1.0, c_))) / DEG


LIGHT_DAYS_PER_AU = 0.0057755183


def planet_apparent(body: str, t: float) -> tuple[float, float, float]:
    """Apparent geocentric ecliptic longitude, latitude (deg, equinox of date) and distance (AU)."""
    ex, ey, ez = heliocentric_j2000("earth", t)
    tau = 0.0
    x = y = z = 0.0
    for _ in range(3):  # light-time iteration
        px, py, pz = heliocentric_j2000(body, t - tau / 36525.0)
        x, y, z = px - ex, py - ey, pz - ez
        dist = math.sqrt(x * x + y * y + z * z)
        tau = LIGHT_DAYS_PER_AU * dist
    lon0 = norm360(atan2d(y, x))
    lat0 = atan2d(z, math.sqrt(x * x + y * y))
    lon, lat = precess_ecliptic_from_j2000(lon0, lat0, t)
    # annual aberration (Meeus 23.2)
    sun_lon, _, _ = sun_apparent(t)
    kappa = 20.49552 / 3600
    e = 0.016708634 - 0.000042037 * t
    peri = 102.93735 + 1.71946 * t
    clat = max(cosd(lat), 1e-9)
    dlon = (-kappa * cosd(sun_lon - lon) + e * kappa * cosd(peri - lon)) / clat
    dlat = -kappa * sind(lat) * (sind(sun_lon - lon) - e * sind(peri - lon))
    dpsi, _ = nutation(t)
    return norm360(lon + dlon + dpsi), lat + dlat, math.sqrt(x * x + y * y + z * z)


# --------------------------------------------------------------------------- unified body API

BODIES = ("sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto")


@dataclass(frozen=True)
class BodyPosition:
    body: str
    longitude: float  # tropical, apparent, degrees
    latitude: float
    speed: float  # degrees / day
    distance_au: float | None

    @property
    def retrograde(self) -> bool:
        return self.speed < 0


def _raw_longitude(body: str, t: float) -> tuple[float, float, float | None]:
    if body == "sun":
        lon, lat, r = sun_apparent(t)
        return lon, lat, r
    if body == "moon":
        lon, lat = moon_apparent(t)
        return lon, lat, None
    if body == "mean_node":
        return lunar_node(t, False), 0.0, None
    if body == "true_node":
        return lunar_node(t, True), 0.0, None
    return planet_apparent(body, t)


def body_position(body: str, jd_tt: float) -> BodyPosition:
    t = centuries(jd_tt)
    lon, lat, dist = _raw_longitude(body, t)
    h = 0.25  # days
    l1, _, _ = _raw_longitude(body, centuries(jd_tt - h))
    l2, _, _ = _raw_longitude(body, centuries(jd_tt + h))
    speed = norm180(l2 - l1) / (2 * h)
    return BodyPosition(body, lon, lat, speed, dist)


# --------------------------------------------------------------------------- horizon / angles

def ascendant_mc(jd_ut: float, lat: float, lon_east: float) -> tuple[float, float, float, float]:
    """Return (ascendant, MC, RAMC, obliquity) in degrees."""
    t = centuries(jd_tt_from_ut(jd_ut))
    eps = true_obliquity(t)
    ramc = norm360(gast_deg(jd_ut) + lon_east)
    mc = norm360(atan2d(sind(ramc), cosd(ramc) * cosd(eps)))
    asc = norm360(atan2d(cosd(ramc), -(sind(ramc) * cosd(eps) + math.tan(lat * DEG) * sind(eps))))
    return asc, mc, ramc, eps


def ecliptic_to_equatorial(lon: float, lat: float, eps: float) -> tuple[float, float]:
    ra = norm360(atan2d(sind(lon) * cosd(eps) - math.tan(lat * DEG) * sind(eps), cosd(lon)))
    dec = math.asin(sind(lat) * cosd(eps) + cosd(lat) * sind(eps) * sind(lon)) / DEG
    return ra, dec


def sun_altitude(jd_ut: float, lat: float, lon_east: float) -> float:
    t = centuries(jd_tt_from_ut(jd_ut))
    lon, _, _ = sun_apparent(t)
    ra, dec = ecliptic_to_equatorial(lon, 0.0, true_obliquity(t))
    ha = norm180(gast_deg(jd_ut) + lon_east - ra)
    return math.asin(sind(lat) * sind(dec) + cosd(lat) * cosd(dec) * cosd(ha)) / DEG


def find_sun_event(jd_ut_start: float, lat: float, lon_east: float, rising: bool = True,
                   altitude: float = -0.8333) -> float | None:
    """First sunrise (or sunset) after jd_ut_start within 1.5 days; None in polar day/night."""
    step = 1.0 / 48.0
    jd = jd_ut_start
    prev = sun_altitude(jd, lat, lon_east) - altitude
    for _ in range(72):
        nxt_jd = jd + step
        cur = sun_altitude(nxt_jd, lat, lon_east) - altitude
        crossed = (prev < 0 <= cur) if rising else (prev >= 0 > cur)
        if crossed:
            lo, hi = jd, nxt_jd
            for _ in range(40):
                mid = (lo + hi) / 2
                v = sun_altitude(mid, lat, lon_east) - altitude
                if (v >= 0) == rising:
                    hi = mid
                else:
                    lo = mid
            return (lo + hi) / 2
        jd, prev = nxt_jd, cur
    return None
