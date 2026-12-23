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


RASTER = DATA_DIR / "geo" / "water_mask_001.npz"
R_LAT, R_LON, R_STEP = (40.0, 53.0), (-97.0, -70.0), 0.01   # ~1 km cells; covers the forecast grid + 50 km


def _rasterize() -> np.ndarray:
    """Even-odd scanline fill of every kept lake ring onto the ~1 km grid (row 0 = R_LAT[0])."""
    ny = int(round((R_LAT[1] - R_LAT[0]) / R_STEP)) + 1
    nx = int(round((R_LON[1] - R_LON[0]) / R_STEP)) + 1
    mask = np.zeros((ny, nx), bool)
    xs_c = R_LON[0] + R_STEP * np.arange(nx)
    for rings in lakes():
        lake = np.zeros_like(mask)   # even-odd within one lake (islands); OR across lakes (records can overlap)
        for r in rings:
            x1, y1 = r[:, 0], r[:, 1]
            x2, y2 = np.roll(x1, -1), np.roll(y1, -1)
            r0 = max(0, int(np.floor((y1.min() - R_LAT[0]) / R_STEP)))
            r1 = min(ny - 1, int(np.ceil((y1.max() - R_LAT[0]) / R_STEP)))
            for row in range(r0, r1 + 1):
                y = R_LAT[0] + row * R_STEP
                cross = (y1 > y) != (y2 > y)
                if not cross.any():
                    continue
                xi = np.sort(x1[cross] + (y - y1[cross]) * (x2[cross] - x1[cross]) / (y2[cross] - y1[cross]))
                for a, b in zip(xi[0::2], xi[1::2]):
                    lake[row] ^= (xs_c >= a) & (xs_c < b)
        mask |= lake
    return mask


@lru_cache(maxsize=1)
def mask() -> np.ndarray:
    if RASTER.exists():
        return np.load(RASTER)["mask"]
    m = _rasterize()
    np.savez_compressed(RASTER, mask=m)
    return m


def on_water_fast(lats, lons) -> np.ndarray:
    """Raster lookup (~1 km); points outside the raster count as not water."""
    m = mask()
    i = np.round((np.asarray(lats) - R_LAT[0]) / R_STEP).astype(int)
    j = np.round((np.asarray(lons) - R_LON[0]) / R_STEP).astype(int)
    ok = (i >= 0) & (i < m.shape[0]) & (j >= 0) & (j < m.shape[1])
    out = np.zeros(len(i), bool)
    out[ok] = m[i[ok], j[ok]]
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
    return float(on_water_fast(pts[:, 0], pts[:, 1]).mean())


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
