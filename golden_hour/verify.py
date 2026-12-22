"""Check past forecasts against what the webcams actually saw.

Every forecast json stores a prediction for each camera location. Once that evening's frames are
in and labelled, pair them up and score: AUC, and how often the nights we called "good" were good.

    python -m golden_hour.verify          # prints a summary, writes reports/live_check.json
"""
from __future__ import annotations

import json
import logging
from datetime import datetime

import numpy as np
from sklearn.metrics import roc_auc_score

from .config import DATA_DIR, REPO_DIR
from .model.train import load_labels

log = logging.getLogger("verify")
FORECAST_DIR = DATA_DIR / "forecast"
REPORT = REPO_DIR / "reports" / "live_check.json"


def forecast_pairs() -> dict:
    """(cam_id, date, lead) -> earliest forecast made for it."""
    out = {}
    for f in sorted(FORECAST_DIR.glob("*.json")):
        fc = json.loads(f.read_text())
        for n in fc.get("nights", []):
            for c in n.get("cams", []):
                key = (c["cam_id"], n["date"], n["model_lead"])
                out.setdefault(key, dict(p=c["p_good"], rule=c["rule_score"], made=fc["generated"]))
    return out


def check() -> dict:
    preds = forecast_pairs()
    labels = load_labels()
    lab = {(r.cam_id, r.local_date): r.good for r in labels.itertuples()} if len(labels) else {}
    res = {"generated": datetime.now().isoformat(timespec="minutes"), "by_lead": {}, "recent": []}
    for lead in (0, 1, 2):
        rows = [(v["p"], v["rule"], lab[(c, d)]) for (c, d, L), v in preds.items() if L == lead and (c, d) in lab]
        if not rows:
            continue
        p, rule, y = map(np.array, zip(*rows))
        r = {"n": len(rows), "good_rate": float(y.mean())}
        if len(set(y)) > 1:
            r["auc"] = float(roc_auc_score(y, p))
            r["rule_auc"] = float(roc_auc_score(y, rule))
            top = p >= np.quantile(p, 0.75)  # our top quarter of calls
            r["top_quarter_hit_rate"] = float(y[top].mean())
        res["by_lead"][str(lead)] = r
    for (c, d, L), v in sorted(preds.items(), key=lambda kv: kv[0][1], reverse=True):
        if L == 0 and (c, d) in lab:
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
    for lead, r in res["by_lead"].items():
        print(f"lead {lead}: {r['n']} evenings, good {r['good_rate']:.0%}, AUC {r.get('auc', float('nan')):.2f} "
              f"(rule {r.get('rule_auc', float('nan')):.2f}), top-quarter hit rate "
              f"{r.get('top_quarter_hit_rate', float('nan')):.0%}")


if __name__ == "__main__":
    main()
