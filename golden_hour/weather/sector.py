"""Experiment: sample a sector around the sunset azimuth instead of one narrow ray.

Adds, to an existing features file, the same ray features computed at +/-SPREAD degrees and summaries
across the three rays (mean, spread). Question: does variability across the sky sector improve skill, or
at least mark uncertain evenings? Writes features_lead{L}_sector.csv next to the original.

    python -m golden_hour.weather.sector --lead-days 0
    python -m golden_hour.model.compare_features features_lead0.csv features_lead0_sector.csv
"""
from __future__ import annotations

import argparse
import logging
from datetime import date, timedelta

import numpy as np
import pandas as pd

from ..cameras import load_cameras
from ..config import DATA_DIR
from ..sun import sunset_utc
from . import gfs
from .features import TIME_OFFSETS, blend, load_grid, ray_features, time_weights

log = logging.getLogger("sector")
SPREAD = 20.0
KEYS = ["canvas_100", "low_horizon_mean", "low_horizon_max", "H_mid", "M_mid", "L_mid", "clear_path_frac"]


def sector_cols(grids: dict, lat: float, lon: float, d: date) -> dict | None:
    weights, _ = time_weights(sunset_utc(lat, lon, d), [t for t, g in grids.items() if g is not None])
    if not weights:
        return None
    rays = {}
    for off in (-SPREAD, 0.0, SPREAD):
        rays[off] = blend([(ray_features(grids[t], lat, lon, d, az_offset=off), w) for t, w in weights])
    out = {}
    for k in KEYS:
        v = np.array([rays[o][k] for o in rays])
        out[f"sec_mean_{k}"] = float(v.mean())
        out[f"sec_range_{k}"] = float(v.max() - v.min())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lead-days", type=int, default=0)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    base = pd.read_csv(DATA_DIR / f"features_lead{a.lead_days}.csv")
    cams = {c.id: c for c in load_cameras()}
    extra = []
    for r in base.itertuples():
        d = date.fromisoformat(r.local_date)
        T = gfs.target_valid_time(d)
        grids = {T + timedelta(hours=o): load_grid(d, a.lead_days, o) for o in TIME_OFFSETS}
        c = cams[r.cam_id]
        extra.append(sector_cols(grids, c.lat, c.lon, d) or {})
    out = pd.concat([base, pd.DataFrame(extra)], axis=1)
    path = DATA_DIR / f"features_lead{a.lead_days}_sector.csv"
    out.to_csv(path, index=False)
    log.info("wrote %s (%d rows)", path, len(out))


if __name__ == "__main__":
    main()
