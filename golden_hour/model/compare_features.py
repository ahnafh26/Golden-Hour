"""Compare two feature files on identical held-out evenings (rolling origin, same model + calibration).

    python -m golden_hour.model.compare_features features_lead0_v1.csv features_lead0.csv
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from ..config import DATA_DIR, REPO_DIR
from . import data as D
from . import evaluate as E


def _load(fname: str) -> pd.DataFrame:
    orig = D.pd.read_csv
    D.pd.read_csv = lambda *a, **k: orig(DATA_DIR / fname)
    try:
        return D.load_dataset(0)
    finally:
        D.pd.read_csv = orig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a"); ap.add_argument("b")
    ap.add_argument("--boot", type=int, default=300)
    a = ap.parse_args()
    A, B = _load(a.a), _load(a.b)
    keys = set(zip(A.cam_id, A.local_date)) & set(zip(B.cam_id, B.local_date))
    A = A[[k in keys for k in zip(A.cam_id, A.local_date)]].reset_index(drop=True)
    B = B[[k in keys for k in zip(B.cam_id, B.local_date)]].reset_index(drop=True)
    out = {"rows": len(A)}
    preds = {}
    for name, df in ((a.a, A), (a.b, B)):
        roll = E.rolling(df, D.feature_cols(df))
        preds[name] = roll
        out[name] = E.summarise(roll, ["raw_none", "platt_none"], a.boot)
    # paired difference on the same evenings, bootstrapped over (site, week) blocks
    ra, rb = preds[a.a], preds[a.b]
    m = ra.merge(rb, on=["cam_id", "local_date"], suffixes=("_a", "_b"))
    y, blocks = m["good_a"].values, E._blocks(m.rename(columns={"site_a": "site"}))
    rng = np.random.default_rng(0)
    uniq, inv = np.unique(blocks, return_inverse=True)
    idx = [np.where(inv == i)[0] for i in range(len(uniq))]
    d_auc, d_brier = [], []
    from sklearn.metrics import brier_score_loss, roc_auc_score
    for _ in range(a.boot):
        t = np.concatenate([idx[i] for i in rng.integers(0, len(uniq), len(uniq))])
        if len(np.unique(y[t])) < 2:
            continue
        d_auc.append(roc_auc_score(y[t], m["raw_none_b"].values[t]) - roc_auc_score(y[t], m["raw_none_a"].values[t]))
        d_brier.append(brier_score_loss(y[t], m["platt_none_b"].values[t]) - brier_score_loss(y[t], m["platt_none_a"].values[t]))
    out["paired_b_minus_a"] = {"roc_auc": [float(np.mean(d_auc)), float(np.percentile(d_auc, 2.5)), float(np.percentile(d_auc, 97.5))],
                               "brier_calibrated": [float(np.mean(d_brier)), float(np.percentile(d_brier, 2.5)), float(np.percentile(d_brier, 97.5))]}
    path = REPO_DIR / "reports" / "feature_comparison.json"
    path.write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps({k: v for k, v in out.items() if k == "paired_b_minus_a" or k == "rows"}, indent=1))
    for n in (a.a, a.b):
        r = out[n]
        print(n, {k: round(r[k]["roc_auc"], 4) for k in ("raw_none", "platt_none")}, "brier", round(r["platt_none"]["brier"], 4))


if __name__ == "__main__":
    main()
