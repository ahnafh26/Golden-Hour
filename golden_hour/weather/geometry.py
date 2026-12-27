"""Experiment: the shape of the cloud gap around the sunset, and how it moves through sunset.

Adds to an existing features file, from the forecast hours already on disk:
- a fan of rays across +/-40 deg: how many degrees of horizon have a clear path for the light, how wide the
  widest unbroken gap is, and how far that gap sits from the sunset azimuth
- the change in the main cloud features from 20 minutes before to 20 minutes after sunset

    python -m golden_hour.weather.geometry --lead-days 0
    python -m golden_hour.model.compare_features features_lead0.csv features_lead0_geometry.csv
"""
from __future__ import annotations

import argparse
import logging
from datetime import date, timedelta

import numpy as np
import pandas as pd

from ..cameras import load_cameras
from ..config import DATA_DIR
from ..sun import destination, sunset_azimuth, sunset_utc
from . import gfs
from .features import TIME_OFFSETS, _interp, load_grid, time_weights

log = logging.getLogger("geometry")
STEP = 10
OFFSETS = np.arange(-40, 41, STEP)
KM = np.array([0, 50, 100, 150, 200, 300, 400, 500], dtype=float)
CLEAR_LOW = 25.0     # mean low cloud (%) 100-500 km out that still lets light through


def widest_gap(open_: np.ndarray) -> tuple[float, float]:
    """(width in degrees, centre offset from the sunset azimuth) of the longest run of clear rays."""
    best, start = (0, 0), None
    for i, v in enumerate([*open_, False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if i - start > best[1] - best[0]:
                best = (start, i)
            start = None
    if best[1] == best[0]:
        return 0.0, 90.0
    return float((best[1] - best[0]) * STEP), float(abs(OFFSETS[best[0]:best[1]].mean()))


def _fan(grids: dict, weights, pts) -> dict:
    out = {}
    for n in ("LCDC", "MCDC", "HCDC"):
        out[n] = sum(_interp(grids[t], n, pts[..., 0], pts[..., 1]) * w for t, w in weights)
    return out


def geometry_cols(grids: dict, lat: float, lon: float, d: date) -> dict | None:
    have = [t for t, g in grids.items() if g is not None]
    ss, az = sunset_utc(lat, lon, d), sunset_azimuth(lat, d)
    pts = np.array([[destination(lat, lon, az + o, k) for k in KM] for o in OFFSETS])
    w, _ = time_weights(ss, have)
    if not w:
        return None
    f = _fan(grids, w, pts)
    far, near = KM >= 100, KM <= 100
    low = f["LCDC"][:, far].mean(1)
    canvas = np.maximum(f["MCDC"], f["HCDC"])[:, near].mean(1)
    width, off = widest_gap(low < CLEAR_LOW)
    out = {"geo_open_deg": float((low < CLEAR_LOW).sum() * STEP), "geo_gap_width": width, "geo_gap_offset": off,
           "geo_low_min": float(low.min()), "geo_low_std": float(low.std()), "geo_canvas_max": float(canvas.max()),
           "geo_canvas_std": float(canvas.std())}
    sides = []
    for m in (-20, 20):
        wt, _ = time_weights(ss + timedelta(minutes=m), have)
        if not wt:
            sides = None
            break
        g = _fan(grids, wt, pts[len(OFFSETS) // 2][None])
        sides.append((g["LCDC"][0, far].mean(), g["LCDC"][0, KM <= 50].mean(), np.maximum(g["MCDC"], g["HCDC"])[0, near].mean()))
    for i, k in enumerate(("geo_dlow_path", "geo_dlow_0", "geo_dcanvas")):
        out[k] = float(sides[1][i] - sides[0][i]) if sides else np.nan
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lead-days", type=int, default=0)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    base = pd.read_csv(DATA_DIR / f"features_lead{a.lead_days}.csv")
    cams = {c.id: c for c in load_cameras()}
    done, extra = {}, []
    for r in base.itertuples():
        c, d = cams[r.cam_id], date.fromisoformat(r.local_date)
        key = (c.site or c.id, c.lat, c.lon, r.local_date)
        if key not in done:
            T = gfs.target_valid_time(d)
            done[key] = geometry_cols({T + timedelta(hours=o): load_grid(d, a.lead_days, o) for o in TIME_OFFSETS}, c.lat, c.lon, d) or {}
        extra.append(done[key])
    out = pd.concat([base, pd.DataFrame(extra, index=base.index)], axis=1)
    path = DATA_DIR / f"features_lead{a.lead_days}_geometry.csv"
    out.to_csv(path, index=False)
    log.info("wrote %s (%d rows, %.0f%% with a fan)", path, len(out), 100 * out["geo_open_deg"].notna().mean())


if __name__ == "__main__":
    main()
