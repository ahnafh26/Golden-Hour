"""NOAA HRRR (3 km) low / mid / high / total cloud, cropped to Ontario, from the free AWS archive.

GFS (25 km) stays the source for the whole 700 km sunward ray; HRRR adds a sharper near field (first
~150 km) where it covers. Only the four cloud messages (~2 MB of the ~157 MB file) are fetched with a byte
range, cropped to ONTARIO_BOX and saved as uint8. HRRR's grid ends around 52N - places beyond it simply
have no HRRR features (NaN), never clamped values.

Same run/lead plan as gfs.py so training and production match: 12Z run of the same day (lead 0) or the day
before (lead 1, fh ~34). HRRR forecasts from 00/06/12/18Z go out 48 h, so there is no lead 2.

    python -m golden_hour.weather.hrrr --lead-days 0 --offset-hours 0      # backfill one hour around sunset
"""
from __future__ import annotations

import argparse
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np

from .. import http
from ..config import WEATHER_DIR
from . import gfs

log = logging.getLogger("hrrr")
BUCKET = "https://noaa-hrrr-bdp-pds.s3.amazonaws.com"
HRRR_DIR = WEATHER_DIR / "hrrr"
HRRR_DIR.mkdir(parents=True, exist_ok=True)
GRID_FILE = HRRR_DIR / "grid.npz"
FIRST_DATE = date(2021, 3, 23)   # same start as the GFS training data
ONTARIO_BOX = (40.5, 52.5, -94.5, -72.5)   # lat0, lat1, lon0, lon1: Ontario + 150 km toward the sunset + cameras
FIELDS = [("LCDC", "low cloud layer"), ("MCDC", "middle cloud layer"), ("HCDC", "high cloud layer"),
          ("TCDC", "entire atmosphere")]


def url(run: date, hour: int, fh: int) -> str:
    return f"{BUCKET}/hrrr.{run:%Y%m%d}/conus/hrrr.t{hour:02d}z.wrfsfcf{fh:02d}.grib2"


def cache_path(run: date, hour: int, fh: int) -> Path:
    return HRRR_DIR / f"{run:%Y%m%d}_{hour:02d}z_f{fh:02d}.npz"


def _ranges(idx_text: str, fh: int) -> dict:
    lines = [l.split(":") for l in idx_text.strip().splitlines()]
    fc = f"{fh} hour fcst" if fh else "anl"
    out = {}
    for i, p in enumerate(lines):
        if len(p) >= 6 and p[5] == fc:
            for name, level in FIELDS:
                if p[3] == name and p[4] == level:
                    out[name] = (int(p[1]), int(lines[i + 1][1]) - 1 if i + 1 < len(lines) else None)
    return out


def _decode_all(blob: bytes) -> tuple[dict, np.ndarray | None, np.ndarray | None]:
    """Decode consecutive GRIB messages; returns {shortName/level: values} plus lat/lon (first message)."""
    import eccodes
    out, lat, lon = {}, None, None
    with gfs._ECCODES_LOCK:
        pos = 0
        while True:
            start = blob.find(b"GRIB", pos)
            if start < 0:
                break
            # GRIB2 section 0 holds the total message length (bytes 8-15); "7777" can also occur inside packed data
            end = start + int.from_bytes(blob[start + 8:start + 16], "big")
            if end > len(blob):
                raise ValueError("truncated GRIB message")
            gid = eccodes.codes_new_from_message(blob[start:end])
            try:
                ni, nj = eccodes.codes_get(gid, "Nx"), eccodes.codes_get(gid, "Ny")
                key = (eccodes.codes_get(gid, "shortName"), eccodes.codes_get(gid, "typeOfLevel"))
                out[key] = eccodes.codes_get_values(gid).reshape(nj, ni)
                if lat is None and not GRID_FILE.exists():
                    lat = eccodes.codes_get_array(gid, "latitudes").reshape(nj, ni)
                    lon = eccodes.codes_get_array(gid, "longitudes").reshape(nj, ni)
            finally:
                eccodes.codes_release(gid)
            pos = end
    return out, lat, lon


def _crop_slices(lat: np.ndarray, lon: np.ndarray):
    lon = np.where(lon > 180, lon - 360, lon)
    a0, a1, o0, o1 = ONTARIO_BOX
    inside = (lat >= a0) & (lat <= a1) & (lon >= o0) & (lon <= o1)
    rows, cols = np.where(inside)
    return slice(rows.min(), rows.max() + 1), slice(cols.min(), cols.max() + 1), lat, lon


@lru_cache(maxsize=1)
def grid() -> dict:
    z = np.load(GRID_FILE)
    return {k: z[k] for k in z.files}


def fetch(run: date, hour: int, fh: int) -> Path | None:
    out = cache_path(run, hour, fh)
    if out.exists():
        return out
    u = url(run, hour, fh)
    r = http.get(u + ".idx")
    if r is None or not r.ok:
        return None
    rng = _ranges(r.text, fh)
    if len(rng) < len(FIELDS):
        log.warning("%s missing cloud fields (%s)", u, sorted(rng))
        return None
    a = min(v[0] for v in rng.values())
    b = max((v[1] for v in rng.values() if v[1] is not None), default=None)
    for _attempt in range(3):
        g = http.get(u, headers={"Range": f"bytes={a}-{'' if b is None else b}"}, timeout=90)
        if g is not None and g.status_code in (200, 206):
            break
    else:
        return None
    try:
        msgs, lat, lon = _decode_all(g.content)
    except Exception as e:  # noqa: BLE001 - corrupt download, try again next run
        log.warning("decode failed %s: %r", u, e)
        return None
    if not GRID_FILE.exists():
        rs, cs, lat, lon = _crop_slices(lat, lon)
        np.savez_compressed(GRID_FILE, lat=lat[rs, cs].astype(np.float32), lon=lon[rs, cs].astype(np.float32),
                            rows=np.array([rs.start, rs.stop]), cols=np.array([cs.start, cs.stop]))
        grid.cache_clear()
    g0 = grid()
    rs, cs = slice(*g0["rows"]), slice(*g0["cols"])
    keys = {"LCDC": ("lcc", "lowCloudLayer"), "MCDC": ("mcc", "middleCloudLayer"),
            "HCDC": ("hcc", "highCloudLayer"), "TCDC": ("tcc", "atmosphere")}   # how ecCodes names them
    arrays = {}
    for name, key in keys.items():
        if key not in msgs:
            log.warning("%s: %s not decoded (got %s)", u, name, sorted(msgs))
            return None
        arrays[name] = np.clip(np.round(msgs[key][rs, cs]), 0, 100).astype(np.uint8)
    np.savez_compressed(out, **arrays)
    return out


def plan(local_date: date, lead_days: int, offset_hours: int = 0) -> tuple[date, int, int]:
    run = local_date - timedelta(days=lead_days)
    return run, 12, gfs.fhour_for(run, 12, gfs.target_valid_time(local_date)) + offset_hours


def load(local_date: date, lead_days: int, offset_hours: int = 0) -> dict | None:
    p = cache_path(*plan(local_date, lead_days, offset_hours))
    if not p.exists():
        return None
    z = np.load(p)
    return {k: z[k] for k in z.files}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=date.fromisoformat, default=FIRST_DATE)
    ap.add_argument("--end", type=date.fromisoformat, default=date.today() - timedelta(days=1))
    ap.add_argument("--lead-days", type=int, default=0, choices=[0, 1])
    ap.add_argument("--offset-hours", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    days = [a.start + timedelta(n) for n in range((a.end - a.start).days + 1)]
    jobs = [plan(d, a.lead_days, a.offset_hours) for d in days]
    jobs = [j for j in jobs if not cache_path(*j).exists()]
    log.info("%d HRRR files to fetch", len(jobs))
    if jobs and not GRID_FILE.exists():
        fetch(*jobs.pop(0))   # first one alone so the crop grid is written once
    ok = 0
    with ThreadPoolExecutor(a.workers) as ex:
        for i, r in enumerate(ex.map(lambda j: fetch(*j), jobs)):
            ok += r is not None
            if i % 200 == 0:
                log.info("  %d/%d (ok %d)", i, len(jobs), ok)
    log.info("done: %d/%d ok", ok, len(jobs))


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------- near-field features

NEAR_KM = (0, 25, 50, 75, 100, 150)
MAX_GAP_KM = 5.0   # a sample farther than this from any HRRR cell is outside coverage -> NaN


@lru_cache(maxsize=1)
def _tree():
    from scipy.spatial import cKDTree
    g = grid()
    lat, lon = g["lat"].ravel().astype(float), g["lon"].ravel().astype(float)
    return cKDTree(np.column_stack([lat * 111.0, lon * 111.0 * np.cos(np.radians(46.0))]))


def _sample(field: np.ndarray, lats, lons) -> np.ndarray:
    d, idx = _tree().query(np.column_stack([np.asarray(lats) * 111.0, np.asarray(lons) * 111.0 * np.cos(np.radians(46.0))]))
    v = field.ravel()[idx].astype(float)
    v[d > MAX_GAP_KM] = np.nan
    return v


def near_features(hgrid: dict, lat: float, lon: float, local_date: date) -> dict:
    """Near-field cloud along the first 150 km of the sunward ray from HRRR (prefix hr_)."""
    from ..sun import destination, sunset_azimuth
    az = sunset_azimuth(lat, local_date)
    pts = np.array([destination(lat, lon, az, k) for k in NEAR_KM])
    L, M, H = (_sample(hgrid[k], pts[:, 0], pts[:, 1]) for k in ("LCDC", "MCDC", "HCDC"))
    D = np.array(NEAR_KM)
    mean = lambda v, lo, hi: float(np.nanmean(v[(D >= lo) & (D <= hi)])) if np.isfinite(v[(D >= lo) & (D <= hi)]).any() else np.nan  # noqa: E731
    canvas = np.fmax(M, H)
    return {"hr_L_0": mean(L, 0, 25), "hr_L_near": mean(L, 50, 150), "hr_M_0": mean(M, 0, 25), "hr_H_0": mean(H, 0, 25),
            "hr_M_near": mean(M, 50, 150), "hr_H_near": mean(H, 50, 150), "hr_canvas_100": mean(canvas, 0, 100),
            "hr_low_overhead": mean(L, 0, 50), "hr_low_horizon_near": mean(L, 100, 150),
            "hr_coverage": float(np.isfinite(L).mean())}


def local_near_features(hgrids: dict, lat: float, lon: float, local_date: date) -> dict:
    """HRRR near-field features at this location's own sunset ({valid_time: grid or None}); NaN if unavailable."""
    from ..sun import sunset_utc
    from .features import blend, time_weights
    weights, _ = time_weights(sunset_utc(lat, lon, local_date), [t for t, g in hgrids.items() if g is not None])
    if not weights:
        return {k: np.nan for k in HR_KEYS}
    return blend([(near_features(hgrids[t], lat, lon, local_date), w) for t, w in weights])


HR_KEYS = ["hr_L_0", "hr_L_near", "hr_M_0", "hr_H_0", "hr_M_near", "hr_H_near", "hr_canvas_100", "hr_low_overhead",
           "hr_low_horizon_near", "hr_coverage"]
