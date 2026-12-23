"""Backtest: does HRRR's 3 km near field add skill on top of the GFS features?

Adds hr_* columns (see hrrr.near_features) to features_lead{L}.csv for every camera-evening whose HRRR hours
were downloaded (NaN where missing - never clamped), then compares with the GFS-only features on identical
held-out evenings: rolling origin (paired), leave-site-out and site+future.

    python -m golden_hour.weather.hrrr_backtest --lead-days 0
"""
from __future__ import annotations

import argparse
import json
import logging
from datetime import date, timedelta

import numpy as np
import pandas as pd

from ..cameras import load_cameras
from ..config import DATA_DIR, REPO_DIR
from . import gfs, hrrr
from .features import TIME_OFFSETS

log = logging.getLogger("hrrr_backtest")


def build(lead: int) -> pd.DataFrame:
    base = pd.read_csv(DATA_DIR / f"features_lead{lead}.csv")
    cams = {c.id: c for c in load_cameras()}
    cache, rows = {}, []
    for c, ds in zip(base.cam_id, base.local_date):
        d = date.fromisoformat(ds)
        if d not in cache:
            T = gfs.target_valid_time(d)
            cache = {d: {T + timedelta(hours=o): hrrr.load(d, lead, o) for o in TIME_OFFSETS}}
        rows.append(hrrr.local_near_features(cache[d], cams[c].lat, cams[c].lon, d))
    out = pd.concat([base, pd.DataFrame(rows)], axis=1)
    out.to_csv(DATA_DIR / f"features_lead{lead}_hrrr.csv", index=False)
    log.info("lead %d: hrrr near field for %.0f%% of evenings", lead, 100 * out["hr_coverage"].notna().mean())
    return out


def main():
    from ..model import data as D, evaluate as E
    ap = argparse.ArgumentParser()
    ap.add_argument("--lead-days", type=int, default=0, choices=[0, 1])
    ap.add_argument("--boot", type=int, default=200)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    build(a.lead_days)
    orig = D.pd.read_csv
    D.pd.read_csv = lambda *x, **k: orig(DATA_DIR / f"features_lead{a.lead_days}_hrrr.csv")
    df = D.load_dataset(a.lead_days)
    D.pd.read_csv = orig
    df = df[df["hr_coverage"].notna()].reset_index(drop=True)   # same evenings for both: those with hrrr
    gfs_cols = [c for c in D.feature_cols(df) if not c.startswith("hr_")]
    both = gfs_cols + [c for c in hrrr.HR_KEYS if c != "hr_coverage"]
    res = {"lead_days": a.lead_days, "rows": len(df)}
    for scheme, fn in (("rolling", lambda d, c: E.rolling(d, c, calibrate=False)), ("leave_site_out", E.leave_site_out),
                       ("site_future", E.site_future)):
        r0, r1 = fn(df, gfs_cols), fn(df, both)
        res[scheme] = {}
        for name, r in (("gfs_only", r0), ("gfs_plus_hrrr", r1)):
            m = E.with_ci(r.good.values, r.raw_none.values, E._blocks(r), a.boot)
            res[scheme][name] = {k: m[k] for k in ("n", "roc_auc", "pr_auc", "brier", "log_loss", "ci95")}
            log.info("%s %s: auc %.3f %s brier %.4f", scheme, name, m["roc_auc"], m["ci95"].get("roc_auc"), m["brier"])
    path = REPO_DIR / "reports" / f"hrrr_backtest_lead{a.lead_days}.json"
    path.write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
