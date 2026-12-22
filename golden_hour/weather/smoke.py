"""Wildfire smoke from NOAA's Hazard Mapping System (HMS) daily smoke polygons.

Analysts outline smoke plumes on satellite imagery every day (Light / Medium / Heavy). Smoke high up
scatters sunlight and can make sunsets much redder, or wash them out when it's thick. The archive goes
back to 2005, so it works for training as well as for the live forecast.

For a forecast made on day D we only use the analysis from day D-1 (that's what is published by then).

    python -m golden_hour.weather.smoke --start 2021-03-20      # download + cache
"""
from __future__ import annotations

import argparse
import io
import json
import logging
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from functools import lru_cache

import numpy as np

from .. import http
from ..config import WEATHER_DIR

log = logging.getLogger("smoke")
BASE = "https://satepsanone.nesdis.noaa.gov/pub/FIRE/web/HMS/Smoke_Polygons/Shapefile"
CACHE = WEATHER_DIR / "hms"
CACHE.mkdir(parents=True, exist_ok=True)
DENSITY = {"light": 1, "medium": 2, "heavy": 3}
BOX = (36, 54, -100, -66)  # lat0, lat1, lon0, lon1 - same area as the GFS crop


def cache_path(d: date):
    return CACHE / f"{d:%Y%m%d}.json"


def fetch(d: date) -> list | None:
    """List of {"density": 1-3, "rings": [[[lon, lat], ...], ...]} for the day, cached as json."""
    p = cache_path(d)
    if p.exists():
        return json.loads(p.read_text())
    import shapefile  # pyshp

    r = http.get(f"{BASE}/{d:%Y}/{d:%m}/hms_smoke{d:%Y%m%d}.zip")
    if r is None or not r.ok:
        return None
    try:
        z = zipfile.ZipFile(io.BytesIO(r.content))
        names = {n.rsplit(".", 1)[-1].lower(): n for n in z.namelist()}
        sf = shapefile.Reader(shp=io.BytesIO(z.read(names["shp"])), dbf=io.BytesIO(z.read(names["dbf"])),
                              shx=io.BytesIO(z.read(names["shx"])))
        fields = [f[0].lower() for f in sf.fields[1:]]
        out = []
        for rec, shp in zip(sf.records(), sf.shapes()):
            dens = DENSITY.get(str(dict(zip(fields, rec)).get("density", "")).strip().lower(), 1)
            pts = np.array(shp.points)
            if not len(pts):
                continue
            if pts[:, 1].max() < BOX[0] or pts[:, 1].min() > BOX[1] or pts[:, 0].max() < BOX[2] or pts[:, 0].min() > BOX[3]:
                continue
            parts = list(shp.parts) + [len(pts)]
            rings = [pts[a:b].round(3).tolist() for a, b in zip(parts[:-1], parts[1:])]
            out.append({"density": dens, "rings": rings})
    except Exception as e:  # noqa: BLE001 - bad/odd file, treat as missing
        log.warning("%s: %r", d, e)
        return None
    p.write_text(json.dumps(out))
    return out


def _inside(ring: np.ndarray, lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
    x, y = ring[:, 0], ring[:, 1]
    x2, y2 = np.roll(x, -1), np.roll(y, -1)
    res = np.zeros(len(lon), bool)
    for xa, ya, xb, yb in zip(x, y, x2, y2):
        crosses = ((ya > lat) != (yb > lat)) & (lon < (xb - xa) * (lat - ya) / ((yb - ya) or 1e-12) + xa)
        res ^= crosses
    return res


@lru_cache(maxsize=64)
def _polys(d: date):
    data = fetch(d)
    if data is None:
        return None
    return [(p["density"], [np.array(r) for r in p["rings"]]) for p in data]


def density_at(d: date, lats, lons) -> np.ndarray | None:
    """Max smoke density (0 none .. 3 heavy) at each point on day d, or None if no analysis."""
    polys = _polys(d)
    if polys is None:
        return None
    lats, lons = np.asarray(lats, float), np.asarray(lons, float)
    out = np.zeros(len(lats))
    for dens, rings in polys:
        if dens <= out.min():
            continue
        hit = np.zeros(len(lats), bool)
        for r in rings:
            hit ^= _inside(r, lons, lats)
        out = np.where(hit, np.maximum(out, dens), out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=date.fromisoformat, default=date(2021, 3, 20))
    ap.add_argument("--end", type=date.fromisoformat, default=date.today() - timedelta(days=1))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    days = [a.start + timedelta(n) for n in range((a.end - a.start).days + 1)]
    days = [d for d in days if not cache_path(d).exists()]
    log.info("%d days to fetch", len(days))
    with ThreadPoolExecutor(6) as ex:
        ok = sum(r is not None for r in ex.map(fetch, days))
    log.info("done: %d/%d", ok, len(days))


if __name__ == "__main__":
    main()
