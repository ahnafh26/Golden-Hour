"""Open water toward the sunset, from Natural Earth 1:10m lake polygons (public domain).

Shoreline cameras looking over the Great Lakes see more good sunsets than the weather features predict
(see reports/evaluation.md). This measures, for any point and date, the share of the first WATER_KM of the
sunward ray that lies over a large lake - a property of the view that reliable map data can describe.
It says nothing about trees or buildings, which stay unknown.

    python -m golden_hour.weather.water --lead-days 0    # -> features_lead0_water.csv (experiment)
"""
from __future__ import annotations

import argparse
from datetime import date
from functools import lru_cache

import numpy as np
import pandas as pd

from ..cameras import load_cameras
from ..config import DATA_DIR
from ..sun import destination, sunset_azimuth
from .smoke import _inside

SHP = DATA_DIR / "geo" / "ne_lakes" / "ne_10m_lakes.shp"
WATER_KM = np.arange(1, 51, 1.0)
MIN_AREA_DEG2 = 0.05   # only large lakes (Great Lakes, Nipigon, Lake of the Woods, ...), not ponds


@lru_cache(maxsize=1)
def lakes() -> list[list[np.ndarray]]:
    import shapefile
    sf = shapefile.Reader(str(SHP))
    out = []
    for shp in sf.shapes():
        pts = np.array(shp.points)
        if not len(pts):
            continue
        x0, y0, x1, y1 = shp.bbox
        if x1 < -100 or x0 > -66 or y1 < 36 or y0 > 56 or (x1 - x0) * (y1 - y0) < MIN_AREA_DEG2:
            continue
        parts = list(shp.parts) + [len(pts)]
        out.append([pts[a:b] for a, b in zip(parts[:-1], parts[1:])])
    return out


def on_water(lats, lons) -> np.ndarray:
    lats, lons = np.asarray(lats, float), np.asarray(lons, float)
    hit = np.zeros(len(lats), bool)
    for rings in lakes():
        inside = np.zeros(len(lats), bool)
        for r in rings:                       # even-odd rule handles islands
            inside ^= _inside(r, lons, lats)
        hit |= inside
    return hit


def water_fraction(lat: float, lon: float, d: date) -> float:
    az = sunset_azimuth(lat, d)
    pts = np.array([destination(lat, lon, az, k) for k in WATER_KM])
    return float(on_water(pts[:, 0], pts[:, 1]).mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lead-days", type=int, default=0)
    a = ap.parse_args()
    base = pd.read_csv(DATA_DIR / f"features_lead{a.lead_days}.csv")
    cams = {c.id: c for c in load_cameras()}
    cache = {}
    vals = []
    for c, d in zip(base.cam_id, base.local_date):
        key = (c, d[5:])                       # azimuth depends on day of year only
        if key not in cache:
            cache[key] = water_fraction(cams[c].lat, cams[c].lon, date.fromisoformat(d))
        vals.append(cache[key])
    base["water_50km"] = vals
    base.to_csv(DATA_DIR / f"features_lead{a.lead_days}_water.csv", index=False)
    print(base.groupby("cam_id")["water_50km"].mean().round(2).to_string())


if __name__ == "__main__":
    main()
