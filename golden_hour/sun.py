"""Sun geometry (NOAA approximations, good to ~1 minute / ~0.5 degree).

All datetimes are timezone-aware UTC. Longitude is degrees east (Ontario < 0).
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

UTC = timezone.utc


def _solar_terms(d: date, hour_utc: float = 12.0):
    """Equation of time (minutes) and declination (radians) for a UTC date/hour."""
    n = d.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1 + (hour_utc - 12) / 24)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                    - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    dec = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g)
           - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g)
           - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    return eqt, dec


def sunset_utc(lat: float, lon: float, local_date: date) -> datetime:
    """Sunset time (UTC) for the evening of ``local_date`` at a North American site.

    Evening sunsets in Ontario fall at 21:40-01:50 UTC, so a result that lands
    before noon UTC is rolled onto the next UTC day.
    """
    eqt, dec = _solar_terms(local_date, 23.0)
    la = math.radians(lat)
    cos_ha = (math.cos(math.radians(90.833)) / (math.cos(la) * math.cos(dec))
              - math.tan(la) * math.tan(dec))
    ha = math.degrees(math.acos(max(-1.0, min(1.0, cos_ha))))
    minutes = 720 - 4 * lon - eqt + 4 * ha
    return datetime(local_date.year, local_date.month, local_date.day, tzinfo=UTC) + timedelta(minutes=minutes)


def sunset_azimuth(lat: float, local_date: date) -> float:
    """Compass bearing (deg, 0=N, 90=E) of the sun at sunset."""
    _, dec = _solar_terms(local_date, 23.0)
    cos_az = math.sin(dec) / math.cos(math.radians(lat))
    return 360.0 - math.degrees(math.acos(max(-1.0, min(1.0, cos_az))))


def solar_elevation(lat: float, lon: float, when: datetime) -> float:
    """Sun elevation in degrees (negative below horizon) at a UTC instant."""
    when = when.astimezone(UTC)
    hour = when.hour + when.minute / 60 + when.second / 3600
    eqt, dec = _solar_terms(when.date(), hour)
    tst = hour * 60 + eqt + 4 * lon               # true solar time, minutes
    ha = math.radians(tst / 4 - 180)
    la = math.radians(lat)
    cos_zen = math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha)
    return 90 - math.degrees(math.acos(max(-1.0, min(1.0, cos_zen))))


def destination(lat: float, lon: float, bearing_deg: float, dist_km: float) -> tuple[float, float]:
    """Great-circle destination point."""
    r = 6371.0
    b = math.radians(bearing_deg)
    p1, l1 = math.radians(lat), math.radians(lon)
    d = dist_km / r
    p2 = math.asin(math.sin(p1) * math.cos(d) + math.cos(p1) * math.sin(d) * math.cos(b))
    l2 = l1 + math.atan2(math.sin(b) * math.sin(d) * math.cos(p1), math.cos(d) - math.sin(p1) * math.sin(p2))
    return math.degrees(p2), (math.degrees(l2) + 540) % 360 - 180
