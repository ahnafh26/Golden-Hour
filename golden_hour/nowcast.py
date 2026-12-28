"""The last-hour update: tonight's forecast again, with what a satellite sees one hour before sunset.

The nowcast model is the same-day model plus GOES cloud-top features (weather/goes.py). Each place gets its
update once, when its own cutoff (60 minutes before its sunset) has passed, from the scan that was published
by then - the same rule the model was trained and tested with. Places that aren't due yet, or have no usable
scan, are -1 and the page keeps showing the regular forecast for them.

predict.py saves tonight's regular features for every grid point, so this only downloads two small satellite
files per 10 minutes of cutoffs and needs no new weather run.

    python -m golden_hour.nowcast train      # after model.train, once a day
    python -m golden_hour.nowcast run        # every 20 min; exits at once outside the evening window
"""
from __future__ import annotations

import argparse
import json
import logging
import math
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import joblib
import numpy as np
import pandas as pd

from .config import DATA_DIR, REPO_DIR
from .sun import sunset_utc
from .weather import goes

log = logging.getLogger("nowcast")
UTC, LOCAL = timezone.utc, ZoneInfo("America/Toronto")
MODEL = DATA_DIR / "models" / "nowcast.joblib"
TONIGHT = DATA_DIR / "forecast" / "tonight_features.joblib"
OUT = REPO_DIR / "docs" / "nowcast.json"
LOG_DIR = DATA_DIR / "nowcast"


def save_tonight(date_iso: str, bundle_cols: list[str], groups: dict):
    """Called by predict.py: {group: {"lat", "lon", "X", "p"}} for tonight's grids, spots and cameras."""
    from .model.train import save_model
    save_model({"date": date_iso, "features": bundle_cols, "groups": groups}, TONIGHT)


def train() -> dict:
    """Fit the nowcast model on every labelled evening with a usable scan, calibrated like the daily models."""
    from .model.data import feature_cols, load_dataset
    from .model.ensemble import Calibrated, Calibrator
    from .model.evaluate import inner_oof, make_model, point_metrics
    from .model.train import save_model
    base = load_dataset(0)
    sat = goes.build(base[["cam_id", "local_date"]])
    df = base.merge(sat[["cam_id", "local_date", *goes.ALL_KEYS]].drop_duplicates(["cam_id", "local_date"]), on=["cam_id", "local_date"])
    df = df[df["g_cloud_0"].notna()].sort_values(["local_date", "cam_id"]).reset_index(drop=True)
    cols = [c for c in feature_cols(base)] + goes.ALL_KEYS
    vp, vy = inner_oof(df, cols)
    cal = Calibrator("platt").fit(vp, vy)
    model = Calibrated(make_model().fit(df[cols].values, df["good"].values), cal)
    now = datetime.now()
    out = {"model": model, "features": cols, "rows": len(df), "trained": now.isoformat(timespec="seconds"),
           "model_version": f"{now:%Y%m%d-%H%M}-NC", "oof_calibrated": point_metrics(vy, cal.predict(vp))}
    save_model(out, MODEL)
    log.info("nowcast model %s: %d rows, %d features", out["model_version"], len(df), len(cols))
    return out


def due(lat: float, lon: float, d, now: datetime) -> tuple[datetime, datetime] | None:
    """(cutoff, earlier) if this place's update is due. Kept for a few hours after sunset so the page doesn't
    fall back to the older number while people are still looking."""
    t0, t1 = goes.cutoffs(lat, lon, d)
    return (t0, t1) if t0 <= now < sunset_utc(lat, lon, d) + timedelta(hours=4) else None


def update(tonight: dict, bundle: dict, now: datetime) -> dict | None:
    """Nowcast for every saved point whose cutoff has passed; None if nothing is due or usable."""
    d = datetime.fromisoformat(tonight["date"]).date()
    if not set(bundle["features"]) <= set(tonight["features"]) | set(goes.ALL_KEYS):
        raise ValueError("tonight's saved features don't match the nowcast model")
    when = {g: [due(la, lo, d, now) for la, lo in zip(v["lat"], v["lon"])] for g, v in tonight["groups"].items()}
    times = sorted({t for w in when.values() for pair in w if pair for t in pair})
    if not times:
        return None
    scans = goes.scans_for(times)
    grids = {}
    for t, s in scans.items():
        p = goes.fetch(s) if s else None
        grids[t] = goes.load(p) if p else None
    res, used = {}, set()
    ci = {c: i for i, c in enumerate(tonight["features"])}
    for g, v in tonight["groups"].items():
        p = np.full(len(v["lat"]), -1.0)
        rows, at = [], []
        for i, pair in enumerate(when[g]):
            if pair is None or v["p"][i] < 0 or grids[pair[0]] is None:
                continue
            f = goes.features(grids[pair[0]], grids[pair[1]], v["lat"][i], v["lon"][i], d)
            if not math.isfinite(f["g_cloud_0"]):
                continue
            rows.append([f[c] if c in f else v["X"][i, ci[c]] for c in bundle["features"]])
            at.append(i); used.add(pair[0])
        if rows:
            p[at] = bundle["model"].predict_proba(np.array(rows, float))[:, 1]
        res[g] = p
    if not used:
        return None
    return {"date": tonight["date"], "issued": now.isoformat(timespec="minutes"), "model_version": bundle["model_version"],
            "scans": [scans[t]["start"].isoformat(timespec="minutes") for t in sorted(used)], "p": res}


def export(res: dict, tonight: dict) -> dict:
    pct = lambda a: [int(round(x * 100)) if x >= 0 else -1 for x in a]  # noqa: E731
    out = {k: res[k] for k in ("date", "issued", "model_version")}
    out.update(cutoff_min=goes.CUTOFF_MIN, first_scan=res["scans"][0], last_scan=res["scans"][-1],
               source="NOAA GOES-19 cloud-top height (~10 km)", grid=pct(res["p"]["grid"]), spots={})
    if "fine" in res["p"]:
        out["fine"] = pct(res["p"]["fine"])
    for name, p in zip(tonight["groups"]["spots"]["names"], res["p"]["spots"]):
        if p >= 0:
            out["spots"][name] = round(float(p), 3)
    return out


def run(now: datetime | None = None) -> bool:
    """One update; True if docs/nowcast.json changed."""
    from .site import _atomic_write
    now = now or datetime.now(UTC)
    if not (MODEL.exists() and TONIGHT.exists()):
        return False
    tonight = joblib.load(TONIGHT)
    if tonight["date"] != now.astimezone(LOCAL).date().isoformat():
        return False
    res = update(tonight, joblib.load(MODEL), now)
    if res is None:
        return False
    data = export(res, tonight)
    # keep what each camera was told, so verify.py can score the live nowcast against the live forecast
    LOG_DIR.mkdir(exist_ok=True)
    cams = tonight["groups"]["cams"]
    keep = LOG_DIR / f"{tonight['date']}.json"
    old = json.loads(keep.read_text()) if keep.exists() else {}
    for c, before, p in zip(cams["names"], cams["p"], res["p"]["cams"]):
        if p >= 0:
            old.setdefault(c, {"p": round(float(p), 3), "p_forecast": round(float(before), 3), "issued": data["issued"],
                               "model_version": data["model_version"]})
    _atomic_write(keep, json.dumps(old, indent=1))
    if OUT.exists():
        prev = json.loads(OUT.read_text(encoding="utf-8"))
        if all(prev.get(k) == data.get(k) for k in ("date", "grid", "fine", "spots")):
            return False
    _atomic_write(OUT, json.dumps(data, separators=(",", ":")))
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["train", "run"])
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if a.what == "train":
        train()
    else:
        log.info("updated" if run() else "nothing due")


if __name__ == "__main__":
    main()
