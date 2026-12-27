"""Can Canada's HRDPS model add anything? It publishes only total cloud and its archive starts in July 2026, too
short to train the main model on, so this asks two smaller questions on the evenings it does cover:

1. correction: the main model, trained only on evenings before the HRDPS archive starts, forecasts every evening
   since. Does a small correction using HRDPS cloud improve those forecasts? (week blocks held out in turn)
2. second opinion: is the main forecast less accurate on evenings when HRDPS and GFS disagree about the cloud?

    python -m golden_hour.model.hrdps_test
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.preprocessing import StandardScaler

from ..cameras import load_cameras
from ..config import REPO_DIR
from ..sun import sunset_utc
from ..weather import hrdps
from .data import feature_cols, load_dataset
from .ensemble import Calibrator
from .evaluate import GAP_DAYS, fit_predict, inner_oof
from .feature_test import paired

START = "2026-07-09"
FOLDS = 6


def logit(p):
    p = np.clip(p, 1e-3, 1 - 1e-3)
    return np.log(p / (1 - p))


def main():
    df = load_dataset(0)
    cols = feature_cols(df)
    gap = (pd.Timestamp(START) - timedelta(days=GAP_DAYS)).strftime("%Y-%m-%d")
    tr, te = df[df.local_date < gap], df[df.local_date >= START].copy()
    te["p"] = Calibrator("platt").fit(*inner_oof(tr, cols)).predict(fit_predict(tr, te, cols))
    cams = {c.id: c for c in load_cameras()}
    rows = []
    for r in te.itertuples():
        c, d = cams[r.cam_id], date.fromisoformat(r.local_date)
        rows.append(hrdps.features(hrdps.evening(d, d, 12, [sunset_utc(c.lat, c.lon, d)]), c.lat, c.lon, d))
    te = pd.concat([te.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    covered = len(te)
    te = te[te[hrdps.KEYS].notna().all(axis=1)].reset_index(drop=True)
    te["gap_0"] = te["ca_cloud_0"] - te["T_0"]
    te["gap_path"] = te["ca_cloud_path"] - (te["T_near"] + te["T_mid"] + te["T_far"]) / 3
    # contiguous blocks of weeks, held out in turn, with the bordering week dropped from training
    week = (pd.to_datetime(te.local_date) - pd.Timestamp(START)).dt.days // 7
    fold = (week * FOLDS // (week.max() + 1)).values
    arms = {"p_plain": [], "p_hrdps": hrdps.KEYS + ["gap_0", "gap_path"]}
    for name, extra in arms.items():
        X = np.column_stack([logit(te["p"].values), te[extra].values]) if extra else logit(te["p"].values)[:, None]
        out = np.zeros(len(te))
        for k in range(FOLDS):
            t = fold == k
            near = week.between(week[t].min() - 1, week[t].max() + 1).values
            sc = StandardScaler().fit(X[~near])
            out[t] = LogisticRegression(alpha=3.0).fit(sc.transform(X[~near]), te.good[~near]).predict_proba(sc.transform(X[t]))[:, 1]
        te[name] = out
    keys = ["cam_id", "site", "local_date", "good"]
    a, b = te[keys].assign(q=te["p_plain"]), te[["cam_id", "local_date"]].assign(q=te["p_hrdps"])
    dis = pd.Series([hrdps.gap(r, r) for r in te.to_dict("records")])
    edges = [round(float(q), 1) for q in dis.quantile([1 / 3, 2 / 3])]   # -> hrdps.GAP_EDGES
    thirds = pd.cut(dis, [-1, *edges, 1e9], labels=["agree", "middle", "disagree"])
    second = {str(k): {"n": len(g), "gap_points": round(float(dis[g.index].mean()), 1), "good_rate": round(float(g.good.mean()), 3),
                       "roc_auc": round(roc_auc_score(g.good, g.p), 4), "brier": round(brier_score_loss(g.good, g.p), 4),
                       "brier_skill": round(1 - brier_score_loss(g.good, g.p) / (g.good.mean() * (1 - g.good.mean())), 4)}
              for k, g in te.groupby(thirds, observed=True)}
    # does agree minus disagree survive resampling whole weeks?
    rng, diffs = np.random.default_rng(0), []
    lab, wk = thirds.astype(str).values, week.values
    by = [np.where(wk == w)[0] for w in np.unique(wk)]
    for _ in range(500):
        t = np.concatenate([by[i] for i in rng.integers(0, len(by), len(by))])
        x, y = t[lab[t] == "agree"], t[lab[t] == "disagree"]
        if min(len(set(te.good.values[x])), len(set(te.good.values[y]))) > 1:
            diffs.append(roc_auc_score(te.good.values[x], te.p.values[x]) - roc_auc_score(te.good.values[y], te.p.values[y]))
    res = {"generated": datetime.now().isoformat(timespec="minutes"), "period": [te.local_date.min(), te.local_date.max()],
           "evenings": len(te), "evenings_before_coverage_check": covered, "sites": int(te.site.nunique()),
           "correction": paired(a, b, "q"), "gap_edges": edges, "second_opinion": second,
           "auc_agree_minus_disagree_ci95": [round(float(np.percentile(diffs, q)), 4) for q in (2.5, 97.5)],
           "note": "same-day forecasts, HRDPS 12Z run, total cloud only; about five months, no late winter or spring"}
    (REPO_DIR / "reports" / "hrdps_test.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
