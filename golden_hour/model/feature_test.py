"""Does an extra set of features help? Paired test on identical held-out evenings.

Trains the same model with and without the extra columns under all three schemes in evaluate.py (future dates,
unseen sites, unseen sites + future dates) and bootstraps the difference over (site, week) blocks. A feature
set is only worth shipping if the interval stays on the right side of zero.

    python -m golden_hour.model.feature_test features_lead0_geometry.csv --prefix geo_ --out geometry_test_lead0
    python -m golden_hour.model.feature_test features_goes.csv --prefix g_ --out nowcast_test
"""
from __future__ import annotations

import argparse
import json
import logging
import os
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime

import numpy as np
import pandas as pd

from ..config import DATA_DIR, REPO_DIR

log = logging.getLogger("feature_test")
SCHEMES = ("future_dates", "unseen_sites", "unseen_sites_future")


def table(extra_csv: str, prefix: str, lead: int, require: str | None = None) -> tuple[pd.DataFrame, list, list]:
    from . import data as D
    base = D.load_dataset(lead)
    base = base[[c for c in base.columns if not c.startswith(prefix)]]
    extra = pd.read_csv(DATA_DIR / extra_csv)
    new = [c for c in extra.columns if c.startswith(prefix) and pd.api.types.is_numeric_dtype(extra[c])]
    cols = D.feature_cols(base)
    df = base.merge(extra[["cam_id", "local_date", *new]].drop_duplicates(["cam_id", "local_date"]), on=["cam_id", "local_date"])
    df = df[df[require or new[0]].notna()].reset_index(drop=True)
    return df, cols, cols + new


def _run(job) -> tuple[str, str, pd.DataFrame]:
    scheme, arm, df, cols = job
    from . import evaluate as E
    if scheme == "future_dates":
        r = E.rolling(df, cols, calibrate=True)
    else:
        r = (E.leave_site_out if scheme == "unseen_sites" else E.site_future)(df, cols)
    return scheme, arm, r


def paired(a: pd.DataFrame, b: pd.DataFrame, col: str, n_boot: int = 500) -> dict:
    from sklearn.metrics import brier_score_loss, roc_auc_score
    from .evaluate import _blocks
    m = a.merge(b[["cam_id", "local_date", col]], on=["cam_id", "local_date"], suffixes=("_a", "_b"))
    y, pa, pb = m["good"].values, m[f"{col}_a"].values, m[f"{col}_b"].values
    _, inv = np.unique(_blocks(m), return_inverse=True)
    idx = [np.where(inv == i)[0] for i in range(inv.max() + 1)]
    rng, d = np.random.default_rng(0), {"roc_auc": [], "brier": []}
    for _ in range(n_boot):
        t = np.concatenate([idx[i] for i in rng.integers(0, len(idx), len(idx))])
        d["roc_auc"].append(roc_auc_score(y[t], pb[t]) - roc_auc_score(y[t], pa[t]))
        d["brier"].append(brier_score_loss(y[t], pb[t]) - brier_score_loss(y[t], pa[t]))
    ci = lambda v: [round(float(np.percentile(v, q)), 4) for q in (2.5, 97.5)]  # noqa: E731
    return {"n": len(m), "good_rate": round(float(y.mean()), 4),
            "roc_auc": {"without": round(roc_auc_score(y, pa), 4), "with": round(roc_auc_score(y, pb), 4), "diff_ci95": ci(d["roc_auc"])},
            "brier": {"without": round(brier_score_loss(y, pa), 4), "with": round(brier_score_loss(y, pb), 4), "diff_ci95": ci(d["brier"])}}


def recall_at_same_false_alarms(a: pd.DataFrame, b: pd.DataFrame, col: str, share: float = 0.2) -> dict:
    """Share of the good evenings caught when both forecasts wrongly flag the same share of dull ones."""
    m = a.merge(b[["cam_id", "local_date", col]], on=["cam_id", "local_date"], suffixes=("_a", "_b"))
    y = m["good"].values == 1
    return {"false_alarm_rate": share, **{n: round(float((m[c][y] > np.quantile(m[c][~y], 1 - share)).mean()), 4)
                                         for n, c in (("without", f"{col}_a"), ("with", f"{col}_b"))}}


def run(extra_csv: str, prefix: str, lead: int, require: str | None = None, workers: int = 3) -> tuple[dict, dict]:
    df, without, with_ = table(extra_csv, prefix, lead, require)
    log.info("%d evenings, %d + %d features", len(df), len(without), len(with_) - len(without))
    threads = str(max(1, (os.cpu_count() or 4) * 3 // 4 // workers))
    os.environ["LOKY_MAX_CPU_COUNT"] = os.environ["OMP_NUM_THREADS"] = threads   # inherited by the workers
    jobs = [(s, arm, df, cols) for s in SCHEMES for arm, cols in (("without", without), ("with", with_))]
    preds: dict = {}
    with ProcessPoolExecutor(workers) as ex:
        for scheme, arm, r in ex.map(_run, jobs):
            preds[scheme, arm] = r
    res = {"generated": datetime.now().isoformat(timespec="minutes"), "lead_days": lead, "evenings": len(df),
           "added": with_[len(without):], "schemes": {}}
    for s in SCHEMES:
        col = "platt_none" if s == "future_dates" else "raw_none"
        res["schemes"][s] = {**paired(preds[s, "without"], preds[s, "with"], col),
                             "good_evenings_caught": recall_at_same_false_alarms(preds[s, "without"], preds[s, "with"], col)}
    return res, preds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("extra")
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--require", help="only evenings where this column is known (default: the first new one)")
    ap.add_argument("--lead-days", type=int, default=0)
    ap.add_argument("--out", required=True, help="report name under reports/")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    res, _ = run(a.extra, a.prefix, a.lead_days, a.require)
    (REPO_DIR / "reports" / f"{a.out}.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res["schemes"], indent=1))


if __name__ == "__main__":
    main()
