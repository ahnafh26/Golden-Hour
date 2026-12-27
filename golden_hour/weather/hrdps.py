"""Canada's HRDPS (2.5 km) total cloud: a second, independent opinion on the evening's cloud.

ECCC publishes only *total* cloud from HRDPS, not low/mid/high, and the public archive starts in July 2026, so
it can't train the model the way GFS and HRRR do. reports/hrdps_test.json measured what it can add: correcting
the chance with it gained nothing, but same-day forecasts were clearly better on evenings when HRDPS and GFS
agreed about the cloud (ROC-AUC 0.84) than when they didn't (0.73). So it feeds the page's confidence only.

Data: ECCC MSC Datamart (Environment and Climate Change Canada, Data Servers End-use Licence).
"""
from __future__ import annotations

import logging
import os
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np

from .. import http
from ..config import WEATHER_DIR
from ..sun import destination, sunset_azimuth, sunset_utc
from . import gfs

log = logging.getLogger("hrdps")
UTC = timezone.utc
BASE = "https://dd.weather.gc.ca"
HRDPS_DIR = WEATHER_DIR / "hrdps"
BOX = (40.5, 52.5, -95.0, -72.0)   # Ontario, the cameras and the first ~500 km toward the sunset
KM = np.arange(0, 501, 25, dtype=float)
MAX_GAP_KM = 5.0


def cache_path(run: date, hour: int, fh: int) -> Path:
    return HRDPS_DIR / f"{run:%Y%m%d}_{hour:02d}z_f{fh:03d}.npz"


def grid_file() -> Path:
    return HRDPS_DIR / "grid.npz"


def url(run: date, hour: int, fh: int) -> str:
    return (f"{BASE}/{run:%Y%m%d}/WXO-DD/model_hrdps/continental/2.5km/{hour:02d}/{fh:03d}/"
            f"{run:%Y%m%d}T{hour:02d}Z_MSC_HRDPS_TCDC_Sfc_RLatLon0.0225_PT{fh:03d}H.grib2")


def crop(lat: np.ndarray, lon: np.ndarray) -> tuple[slice, slice]:
    a0, a1, o0, o1 = BOX
    r, c = np.where((lat >= a0) & (lat <= a1) & (lon >= o0) & (lon <= o1))
    return slice(r.min(), r.max() + 1), slice(c.min(), c.max() + 1)


def _write(path: Path, **arrays):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    with open(tmp, "wb") as f:
        np.savez_compressed(f, **arrays)
    os.replace(tmp, path)


def save_grid(lat: np.ndarray, lon: np.ndarray):
    rs, cs = crop(lat, lon)
    _write(grid_file(), lat=lat[rs, cs].astype(np.float32), lon=lon[rs, cs].astype(np.float32),
           rows=np.array([rs.start, rs.stop]), cols=np.array([cs.start, cs.stop]))
    _tree.cache_clear()


def save(run: date, hour: int, fh: int, pct: np.ndarray):
    _write(cache_path(run, hour, fh), tcc=np.clip(np.round(pct), 0, 100).astype(np.uint8))


@lru_cache(maxsize=1)
def _tree():
    from scipy.spatial import cKDTree
    with np.load(grid_file()) as z:
        lat, lon = z["lat"].ravel().astype(float), z["lon"].ravel().astype(float)
    return cKDTree(np.column_stack([lat * 111.0, lon * 111.0 * np.cos(np.radians(46.0))]))


def load(run: date, hour: int, fh: int) -> np.ndarray | None:
    p = cache_path(run, hour, fh)
    if not p.exists():
        return None
    with np.load(p) as z:
        return z["tcc"]


# |HRDPS - GFS| total cloud overhead + along the ray (points), split into thirds on the test evenings
GAP_EDGES = (20.9, 68.1)
KEYS = ["ca_cloud_0", "ca_cloud_near", "ca_cloud_path", "ca_clear_path"]


def ray_cloud(grids: dict, lat: float, lon: float, d: date) -> np.ndarray | None:
    """Total cloud (%) at KM toward the sunset, at this place's own sunset."""
    from .features import time_weights
    w, _ = time_weights(sunset_utc(lat, lon, d), [t for t, g in grids.items() if g is not None])
    if not w:
        return None
    az = sunset_azimuth(lat, d)
    pts = np.array([destination(lat, lon, az, k) for k in KM])
    dist, idx = _tree().query(np.column_stack([pts[:, 0] * 111.0, pts[:, 1] * 111.0 * np.cos(np.radians(46.0))]))
    v = sum(grids[t].ravel()[idx].astype(float) * x for t, x in w)
    v[dist > MAX_GAP_KM] = np.nan
    return v


def features(grids: dict, lat: float, lon: float, d: date) -> dict:
    v = ray_cloud(grids, lat, lon, d)
    if v is None or np.isfinite(v).mean() < 0.6 or not np.isfinite(v[:3]).all():
        return dict.fromkeys(KEYS, np.nan)
    path = v[(KM >= 100) & (KM <= 500)]
    path = path[np.isfinite(path)]
    return {"ca_cloud_0": float(v[KM <= 50].mean()), "ca_cloud_near": float(np.nanmean(v[(KM > 50) & (KM <= 150)])),
            "ca_cloud_path": float(path.mean()), "ca_clear_path": float((path < 40).mean())}


def evening(d: date, run: date, hour: int, sunsets: list[datetime]) -> dict:
    """{valid_time: cached grid} for every hour these sunsets need."""
    t0 = datetime(run.year, run.month, run.day, hour, tzinfo=UTC)
    t, hi = min(sunsets).replace(minute=0, second=0, microsecond=0), max(sunsets) + timedelta(hours=1)
    out = {}
    while t <= hi:
        g = load(run, hour, int((t - t0).total_seconds() // 3600))
        if g is not None:
            out[t] = g
        t += timedelta(hours=1)
    return out


def gap(ca: dict, gfs_f: dict) -> float:
    """How far apart HRDPS and GFS are on total cloud (points, 0-200); NaN if HRDPS doesn't cover the place."""
    return (abs(ca["ca_cloud_0"] - gfs_f["T_0"])
            + abs(ca["ca_cloud_path"] - (gfs_f["T_near"] + gfs_f["T_mid"] + gfs_f["T_far"]) / 3))


def agreement(g: float) -> int:
    """0 agree, 1 in between, 2 disagree, -1 unknown."""
    return int(np.searchsorted(GAP_EDGES, g)) if np.isfinite(g) else -1


# ---------------------------------------------------------------- live files

def decode(blob: bytes) -> np.ndarray:
    """Total cloud (%) on the cached crop. The GRIB runs south to north, the cached grid north to south."""
    import eccodes
    if not (blob[:4] == b"GRIB" and blob[-4:] == b"7777"):
        raise ValueError("truncated GRIB message")
    with np.load(grid_file()) as z:
        rs, cs, lat = slice(*z["rows"]), slice(*z["cols"]), z["lat"]
    with gfs._ECCODES_LOCK:
        gid = eccodes.codes_new_from_message(blob)
        try:
            shape = eccodes.codes_get(gid, "Nj"), eccodes.codes_get(gid, "Ni")
            v = eccodes.codes_get_values(gid).reshape(shape)[::-1][rs, cs]
            la = eccodes.codes_get_array(gid, "latitudes").reshape(shape)[::-1][rs, cs]
        finally:
            eccodes.codes_release(gid)
    if la.shape != lat.shape or np.abs(la - lat).max() > 0.02:
        raise ValueError("HRDPS grid changed")
    return v


def fetch(run: date, hour: int, fh: int) -> np.ndarray | None:
    if not cache_path(run, hour, fh).exists():
        r = http.get(url(run, hour, fh), timeout=60)
        if r is None or not r.ok:
            return None
        try:
            save(run, hour, fh, decode(r.content))
        except ValueError as e:
            log.warning("HRDPS %s %02dZ f%03d: %s", run, hour, fh, e)
            return None
    return load(run, hour, fh)


def latest(now: datetime, sunsets: list[datetime]) -> tuple[dict, str]:
    """({valid_time: grid}, note) for tonight from the newest complete run; ({}, reason) if there is none."""
    if not grid_file().exists():
        return {}, "no HRDPS grid file (run weather.hrdps_archive once)"
    lo = min(sunsets).replace(minute=0, second=0, microsecond=0)
    hi = max(sunsets).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    t = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    for back in range(0, 24):
        c = t - timedelta(hours=back)
        if c.hour % 6 or c > lo:
            continue
        hours = [int((lo - c).total_seconds() // 3600) + k for k in range(int((hi - lo).total_seconds() // 3600) + 1)]
        if hours[-1] > 48:
            continue
        got = {c + timedelta(hours=h): fetch(c.date(), c.hour, h) for h in reversed(hours)}   # last hour first: missing = run incomplete
        if all(g is not None for g in got.values()):
            return dict(sorted(got.items())), f"ECCC HRDPS 2.5 km, run {c:%Y-%m-%d %H}Z"
    return {}, "unavailable"
