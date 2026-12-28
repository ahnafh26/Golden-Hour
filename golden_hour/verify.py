"""Check archived forecasts against what the webcams later saw.

Every forecast json (written before sunset) stores a probability for each camera location with its actual
lead hours and the model version. Once that evening is labelled, pair them up and score by fixed lead-hour
buckets. Evenings dated on or before the forecasting model's training day are skipped, so the model is never
graded on evenings it could have learned from.

    python -m golden_hour.verify          # prints a summary, writes reports/live_check.json
"""
from __future__ import annotations

import json
import logging
from datetime import datetime

import numpy as np
from sklearn.metrics import brier_score_loss, roc_auc_score

from .config import DATA_DIR, REPO_DIR
from .model.train import load_labels

log = logging.getLogger("verify")
FORECAST_DIR = DATA_DIR / "forecast"
CLOUD = DATA_DIR / "cloud"   # what the live worker forecast (cloud.py pull)
REPORT = REPO_DIR / "reports" / "live_check.json"
BUCKETS = [(0, 24), (24, 48), (48, 72)]   # lead hours


def _bucket(h: float) -> str | None:
    for lo, hi in BUCKETS:
        if lo <= h < hi:
            return f"{lo}-{hi}h"
    return None


def forecast_pairs() -> dict:
    """(cam_id, date, bucket) -> the earliest forecast issued for it in that bucket."""
    out = {}
    files = [*FORECAST_DIR.glob("*.json"), *(CLOUD / "forecast").glob("*.json")]
    for f in sorted(files, key=lambda f: f.name):   # names are timestamps
        fc = json.loads(f.read_text())
        for n in fc.get("nights", []):
            mv = n.get("model_version") or ""
            for c in n.get("cams", []):
                lead = c.get("lead_hours", n.get("forecast_hour"))
                b = _bucket(lead) if lead is not None else None
                if b is None:
                    continue
                out.setdefault((c["cam_id"], n["date"], b), dict(
                    p=c["p_good"], rule=c["rule_score"], made=fc["generated"], model_version=mv,
                    trained_day=mv[:8] if mv[:8].isdigit() else None))
    return out


def check_nowcast(lab: dict) -> dict:
    """The live last-hour update against the forecast it replaced, on the same camera-evenings."""
    rows = []
    files = {f.name: f for d in (DATA_DIR, CLOUD) for f in sorted((d / "nowcast").glob("*.json"))}   # the live one wins
    for f in files.values():
        for c, v in json.loads(f.read_text()).items():
            if (c, f.stem) in lab and f.stem.replace("-", "") > v["model_version"][:8]:
                rows.append((v["p_forecast"], v["p"], lab[(c, f.stem)]))
    if not rows:
        return {"n": 0}
    a, b, y = map(np.array, zip(*rows))
    r = {"n": len(rows), "brier_forecast": float(brier_score_loss(y, a)), "brier_nowcast": float(brier_score_loss(y, b))}
    if len(set(y)) > 1:
        r.update(roc_auc_forecast=float(roc_auc_score(y, a)), roc_auc_nowcast=float(roc_auc_score(y, b)))
    if len(rows) < 100:
        r["note"] = "too few evenings to say much yet"
    return r


def check() -> dict:
    preds = forecast_pairs()
    labels = load_labels()
    lab = {(r.cam_id, r.local_date): r.good for r in labels.itertuples()} if len(labels) else {}
    res = {"generated": datetime.now().isoformat(timespec="minutes"), "by_lead": {}, "recent": [],
           "rule": "earliest forecast per camera-evening and lead bucket; evenings on/before the model's "
                   "training day excluded"}
    for lo, hi in BUCKETS:
        b = f"{lo}-{hi}h"
        rows = [(v["p"], v["rule"], lab[(c, d)]) for (c, d, bb), v in preds.items()
                if bb == b and (c, d) in lab and (v["trained_day"] is None or d.replace("-", "") > v["trained_day"])]
        if not rows:
            continue
        p, rule, y = map(np.array, zip(*rows))
        r = {"n": len(rows), "observed_good_rate": float(y.mean()), "mean_forecast": float(p.mean()),
             "brier": float(brier_score_loss(y, p))}
        if len(set(y)) > 1:
            r["roc_auc"] = float(roc_auc_score(y, p))
            r["rule_auc"] = float(roc_auc_score(y, rule))
        if len(rows) < 100:
            r["note"] = "too few evenings to say much yet"
        res["by_lead"][b] = r
    res["nowcast"] = check_nowcast(lab)
    for (c, d, b), v in sorted(preds.items(), key=lambda kv: kv[0][1], reverse=True):
        if b == "0-24h" and (c, d) in lab:
            res["recent"].append(dict(cam=c, date=d, p=v["p"], good=int(lab[(c, d)])))
    res["recent"] = res["recent"][:30]
    return res


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    res = check()
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(res, indent=1) + "\n")
    if not res["by_lead"]:
        print("no forecast/label pairs yet - needs a few evenings of live frames")
    for b, r in res["by_lead"].items():
        print(f"lead {b}: {r['n']} evenings, observed {r['observed_good_rate']:.0%} vs forecast "
              f"{r['mean_forecast']:.0%}, brier {r['brier']:.3f}, AUC {r.get('roc_auc', float('nan')):.2f} "
              f"(rule {r.get('rule_auc', float('nan')):.2f})")


if __name__ == "__main__":
    main()
