"""Sun-ray cloud features.

For a viewer at (lat, lon) on a date, sample the GFS forecast along the great
circle toward the sunset azimuth out to 700 km and summarise it. The physics:
a vivid sunset needs cloud *to light up* (mid/high cloud overhead and toward the
sun) and a *clear path for sunlight* under it (little low cloud near the
horizon, 100-500 km out), without a low overcast directly overhead.

    python -m golden_hour.weather.features --lead-days 0     # -> features_lead0.csv
"""
from __future__ import annotations

import argparse
import logging
import math
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

from .. import db
from ..cameras import load_cameras
from ..config import DATA_DIR
from ..sun import destination, sunset_azimuth, sunset_utc
from . import gfs, hrrr, smoke, water

log = logging.getLogger("features")
DISTANCES = np.array([0, 25, 50, 75, 100, 150, 200, 250, 300, 400, 500, 600, 700], dtype=float)
LAYERS = ["LCDC", "MCDC", "HCDC", "TCDC"]
_grid_cache: dict = {}


# bump when feature definitions or the weather timing change; saved with every model and forecast
FEATURE_VERSION = "gfs025-ray-v4-hrrr"   # v1 network time, v2 local sunset, v3 + open water, v4 + hrrr near field (leads 0-1)
TREND_HOURS = -3
TIME_OFFSETS = (-1, 0, 1)   # forecast hours around the network valid time downloaded for training
META_COLS = {"valid_offset_min", "time_status", "ood_frac"}   # bookkeeping, never model features


def time_weights(sunset: datetime, available: list[datetime]) -> tuple[list[tuple[datetime, float]], str]:
    """How to combine forecast hours for one location's own sunset.

    Linear interpolation between the two hourly valid times bracketing the sunset ("interp"). If the sunset
    falls outside the available hours but within an hour of one, that hour is used alone ("nearest").
    Otherwise nothing usable ("missing"). Training and production both go through this.
    """
    avail = sorted(available)
    for a, b in zip(avail, avail[1:]):
        if a <= sunset <= b and (b - a) <= timedelta(hours=1, minutes=1):
            w = (sunset - a) / (b - a)
            return [(a, 1 - w), (b, w)], "interp"
    if avail:
        near = min(avail, key=lambda t: abs(t - sunset))
        if abs(near - sunset) <= timedelta(minutes=60):
            return [(near, 1.0)], "nearest"
    return [], "missing"


def blend(parts: list[tuple[dict, float]]) -> dict:
    """Weighted average of feature dicts (all numeric)."""
    if len(parts) == 1:
        return dict(parts[0][0])
    out = {}
    for k in parts[0][0]:
        out[k] = float(sum(f[k] * w for f, w in parts))
    return out


def local_ray_features(grids: dict, lat: float, lon: float, local_date: date) -> dict | None:
    """Ray features at this location's own sunset, from {valid_time: grid}. Adds bookkeeping columns."""
    ss = sunset_utc(lat, lon, local_date)
    weights, status = time_weights(ss, [t for t, g in grids.items() if g is not None])
    if not weights:
        return None
    f = blend([(ray_features(grids[t], lat, lon, local_date), w) for t, w in weights])
    f["valid_offset_min"] = (ss - gfs.target_valid_time(local_date)).total_seconds() / 60
    f["time_status"] = status
    return f
TREND_KEYS = ["L_near", "L_mid", "M_mid", "H_mid", "T_near", "low_horizon_mean", "low_overhead", "canvas_100"]


def load_grid(local_date: date, lead_days: int, offset_hours: int = 0):
    key = (local_date, lead_days, offset_hours)
    if key not in _grid_cache:
        p = gfs.cache_path(*gfs.plan(local_date, lead_days, offset_hours=offset_hours))
        if not p.exists():
            return None
        z = np.load(p)
        _grid_cache[key] = {k: z[k].astype(np.float32) for k in z.files}
        if len(_grid_cache) > 64:
            _grid_cache.pop(next(iter(_grid_cache)))
    return _grid_cache[key]


def _interp(grid, name, lat, lon):
    lats, lons, a = grid["lat"], grid["lon"], grid[name]
    fi = (lats[0] - lat) / (lats[0] - lats[1])          # lat descending
    fj = (lon - lons[0]) / (lons[1] - lons[0])
    i0 = np.clip(np.floor(fi).astype(int), 0, len(lats) - 2)
    j0 = np.clip(np.floor(fj).astype(int), 0, len(lons) - 2)
    di, dj = np.clip(fi - i0, 0, 1), np.clip(fj - j0, 0, 1)
    return ((1 - di) * (1 - dj) * a[i0, j0] + (1 - di) * dj * a[i0, j0 + 1]
            + di * (1 - dj) * a[i0 + 1, j0] + di * dj * a[i0 + 1, j0 + 1])


def ray_features(grid, lat: float, lon: float, local_date: date, az_offset: float = 0.0) -> dict:
    az = sunset_azimuth(lat, local_date) + az_offset
    pts = np.array([destination(lat, lon, az, d) for d in DISTANCES])
    s = {n: _interp(grid, n, pts[:, 0], pts[:, 1]) for n in LAYERS + ["RH2", "PWAT"]}
    glat, glon = grid["lat"], grid["lon"]
    inside = ((pts[:, 0] >= glat.min()) & (pts[:, 0] <= glat.max()) & (pts[:, 1] >= glon.min()) & (pts[:, 1] <= glon.max()))
    D = DISTANCES
    band = lambda lo, hi: (D >= lo) & (D <= hi)  # noqa: E731
    f = {}
    for n, short in zip(LAYERS, "LMHT"):
        v = s[n]
        f[f"{short}_0"] = float(v[band(0, 25)].mean())
        f[f"{short}_near"] = float(v[band(50, 150)].mean())
        f[f"{short}_mid"] = float(v[band(200, 350)].mean())
        f[f"{short}_far"] = float(v[band(400, 700)].mean())
    mh = np.maximum(s["MCDC"], s["HCDC"])
    L = s["LCDC"]
    f["canvas_0"] = float(mh[band(0, 25)].mean())
    f["canvas_100"] = float(mh[band(0, 100)].mean())
    f["canvas_max"] = float(mh[band(0, 200)].max())
    f["low_overhead"] = float(L[band(0, 50)].mean())
    f["low_horizon_max"] = float(L[band(100, 500)].max())
    f["low_horizon_mean"] = float(L[band(100, 500)].mean())
    f["low_gap_min"] = float(L[band(150, 700)].min())
    clear = np.where((D >= 100) & (L < 25))[0]
    f["gap_dist_km"] = float(D[clear[0]]) if len(clear) else 1000.0
    f["clear_path_frac"] = float((s["TCDC"][band(100, 700)] < 40).mean())
    f["RH2_0"] = float(s["RH2"][0])
    f["PWAT_0"] = float(s["PWAT"][0])
    doy = local_date.timetuple().tm_yday
    f["doy_sin"], f["doy_cos"] = math.sin(2 * math.pi * doy / 365.25), math.cos(2 * math.pi * doy / 365.25)
    f["sunset_az"] = az
    f["lat"] = lat
    # hand-written v0 rule, 0..1: something to light up x light can reach it x not blocked overhead
    f["rule_score"] = (f["canvas_100"] / 100) * (1 - f["low_horizon_mean"] / 100) * (1 - f["low_overhead"] / 100)
    # samples beyond the weather crop are clamped to its edge by _interp - record how many so callers can
    # flag or refuse the forecast instead of trusting edge values
    f["ood_frac"] = float(1 - inside.mean())
    return f


def ray_profile(grid, lat: float, lon: float, local_date: date) -> dict:
    """Low / mid / high cloud (%) at each of DISTANCES km toward the sunset - the side view the site draws."""
    az = sunset_azimuth(lat, local_date)
    pts = np.array([destination(lat, lon, az, d) for d in DISTANCES])
    return {n[0]: _interp(grid, n, pts[:, 0], pts[:, 1]) for n in ("LCDC", "MCDC", "HCDC")}


def trend_features(now: dict, earlier: dict | None) -> dict:
    """Change over the 3 h before sunset - is it clearing out or filling in?"""
    return {f"d_{k}": (now[k] - earlier[k]) if earlier else np.nan for k in TREND_KEYS}


SMOKE_KM = np.array([0, 50, 100, 200, 300, 400, 500], dtype=float)


def smoke_features(lat: float, lon: float, local_date: date, lead_days: int) -> dict:
    """Wildfire smoke toward the sun, from the latest HMS analysis available when the forecast is made."""
    az = sunset_azimuth(lat, local_date)
    pts = np.array([destination(lat, lon, az, k) for k in SMOKE_KM])
    dens = smoke.density_at(local_date - timedelta(days=1 + lead_days), pts[:, 0], pts[:, 1])
    if dens is None:
        return {"smoke_0": np.nan, "smoke_near": np.nan, "smoke_far": np.nan}
    return {"smoke_0": dens[0], "smoke_near": dens[:3].max(), "smoke_far": dens[3:].max()}


def build(lead_days: int) -> pd.DataFrame:
    cams = {c.id: c for c in load_cameras()}
    nights = db.conn().execute(
        "SELECT cam_id, local_date FROM nights WHERE status='done' AND local_date >= ? "
        "UNION SELECT DISTINCT cam_id, local_date FROM frames WHERE origin='live' AND local_date >= ?",
        (gfs.FIRST_DATE.isoformat(), gfs.FIRST_DATE.isoformat())).fetchall()
    rows, missing = [], 0
    for r in sorted(nights, key=lambda r: r["local_date"]):
        cam = cams.get(r["cam_id"])
        if cam is None:
            continue
        d = date.fromisoformat(r["local_date"])
        vf = getattr(cam, "valid_from", None)
        if vf and r["local_date"] < str(vf):
            continue
        grid = load_grid(d, lead_days)
        if grid is None:
            missing += 1
            continue
        T = gfs.target_valid_time(d)
        grids = {T + timedelta(hours=o): load_grid(d, lead_days, o) for o in TIME_OFFSETS}
        f = local_ray_features(grids, cam.lat, cam.lon, d)
        if f is None:
            missing += 1
            continue
        g3 = load_grid(d, lead_days, TREND_HOURS)
        f.update(trend_features(f, ray_features(g3, cam.lat, cam.lon, d) if g3 is not None else None))
        f.update(smoke_features(cam.lat, cam.lon, d, lead_days))
        f["water_50km"] = water.water_fraction(cam.lat, cam.lon, d)
        if lead_days in (0, 1):   # hrrr forecasts reach 48 h, so only same day / next day
            hg = {T + timedelta(hours=o): hrrr.load(d, lead_days, o) for o in TIME_OFFSETS}
            f.update(hrrr.local_near_features(hg, cam.lat, cam.lon, d))
        rows.append(dict(cam_id=cam.id, site=cam.site, local_date=r["local_date"], lead_days=lead_days, **f))
    log.info("lead %d: %d rows, %d nights without forecast yet", lead_days, len(rows), missing)
    df = pd.DataFrame(rows)
    df.to_csv(DATA_DIR / f"features_lead{lead_days}.csv", index=False)
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lead-days", type=int, nargs="+", default=[0, 1, 2])
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    for L in a.lead_days:
        build(L)


if __name__ == "__main__":
    main()
