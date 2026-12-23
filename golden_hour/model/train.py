"""Train and evaluate sunset models for each forecast lead time.

Target: "good sunset" (binary). Label source per night, best available first:
human > claude > auto colour label. For grades (human/Claude) good = grade >= 6/10;
for the auto colour label good = top 25% of that camera's evenings.

Evaluation is honest about time: train on earlier evenings, test on the most
recent ~20% of dates (every camera on a test date is held out together).
Baselines: coin flip (AUC 0.5), and the hand-written rule_score.

    python -m golden_hour.model.train                    # all leads
    python -m golden_hour.model.train --lead-days 0
"""
from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import balanced_accuracy_score, roc_auc_score

from .. import db
from .ensemble import Ensemble
from ..config import DATA_DIR, REPO_DIR

log = logging.getLogger("train")
MODEL_DIR = DATA_DIR / "models"
MODEL_DIR.mkdir(exist_ok=True)
REPORT = REPO_DIR / "reports" / "metrics.json"
# lat / sunset_az mostly identify the camera (only 16 of them), which looks great on a time split
# but doesn't carry over to new places - leave-one-camera-out AUC goes 0.62 -> 0.66 without them
NON_FEATURES = {"cam_id", "site", "local_date", "lead_days", "lat", "sunset_az"}
GOOD_GRADE = 0.6
AUTO_GOOD_PCT = 0.75


def make_rf(class_weight="balanced", seed=0):
    return RandomForestClassifier(n_estimators=300, min_samples_leaf=5, max_features=0.5, n_jobs=-1,
                                  random_state=seed, class_weight=class_weight)


def make_gb(seed=0):
    return HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
                                          l2_regularization=1.0, random_state=seed)


def load_labels() -> pd.DataFrame:
    rows = db.conn().execute("SELECT cam_id, local_date, labeler, usable, score FROM labels").fetchall()
    df = pd.DataFrame([dict(r) for r in rows])
    if df.empty:
        return df
    df["src_rank"] = df["labeler"].map(lambda s: 0 if s.startswith("human") else 1 if s.startswith("claude") else 2)
    df = df.sort_values("src_rank").drop_duplicates(["cam_id", "local_date"], keep="first")
    df = df[(df["usable"] == 1) & df["score"].notna()].copy()
    thr = np.where(df["src_rank"] == 2, AUTO_GOOD_PCT, GOOD_GRADE)
    df["good"] = (df["score"] >= thr).astype(int)
    return df[["cam_id", "local_date", "labeler", "score", "good", "src_rank"]]


def time_split(df: pd.DataFrame, test_frac: float = 0.2):
    dates = np.sort(df["local_date"].unique())
    cut = dates[int(len(dates) * (1 - test_frac))]
    return df[df["local_date"] < cut], df[df["local_date"] >= cut], cut


def evaluate(y, p) -> dict:
    out = {"n": int(len(y)), "pos_rate": float(np.mean(y))}
    if len(set(y)) > 1:
        out["auc"] = float(roc_auc_score(y, p))
        thr = np.quantile(p, 1 - np.mean(y))  # predict the same share of "good" as reality
        out["balanced_acc"] = float(balanced_accuracy_score(y, p >= thr))
    return out


def new_place_auc(df: pd.DataFrame, cols: list) -> dict:
    """Leave-one-camera-out: train on every other camera, score the held-out one.

    Closest thing to forecasting a spot the model has never seen (which is what the forecast page does).
    """
    per_cam = {}
    for cam in sorted(df["cam_id"].unique()):
        held, rest = df[df["cam_id"] == cam], df[df["cam_id"] != cam]
        if len(held) < 200 or held["good"].nunique() < 2:
            continue
        m = make_gb().fit(rest[cols].values, rest["good"].values)
        per_cam[cam] = round(float(roc_auc_score(held["good"], m.predict_proba(held[cols].values)[:, 1])), 3)
    return {"mean_auc": float(np.mean(list(per_cam.values()))) if per_cam else None, "per_camera": per_cam}


def train_lead(lead: int, labels: pd.DataFrame) -> dict | None:
    fpath = DATA_DIR / f"features_lead{lead}.csv"
    if not fpath.exists():
        log.warning("missing %s - run golden_hour.weather.features", fpath)
        return None
    feats = pd.read_csv(fpath)
    df = feats.merge(labels, on=["cam_id", "local_date"], how="inner")
    if len(df) < 200 or df["good"].nunique() < 2:
        log.warning("lead %d: only %d labelled rows - skipping", lead, len(df))
        return None
    # trend (d_*) features: no gain on auto labels (0.66 -> 0.66 new place, 0.63 -> 0.62 time split), revisit
    # once there are real labels
    cols = [c for c in feats.columns if c not in NON_FEATURES and not c.startswith("d_")]
    train, test, cut = time_split(df)
    Xtr, ytr, Xte, yte = train[cols].values, train["good"].values, test[cols].values, test["good"].values

    rf = make_rf().fit(Xtr, ytr)
    hgb = make_gb().fit(Xtr, ytr)
    p_rf, p_gb = rf.predict_proba(Xte)[:, 1], hgb.predict_proba(Xte)[:, 1]
    res = {
        "lead_days": lead, "rows": len(df), "train_rows": len(train), "test_rows": len(test),
        "test_from": str(cut), "label_sources": df["labeler"].value_counts().to_dict(),
        "features": cols,
        "test": {
            "coin_flip": evaluate(yte, np.random.default_rng(0).random(len(yte))),
            "rule_score": evaluate(yte, test["rule_score"].values),
            "random_forest": evaluate(yte, p_rf),
            "grad_boost": evaluate(yte, p_gb),
            "ensemble": evaluate(yte, (p_rf + p_gb) / 2),
        },
        "new_place": new_place_auc(df, cols),
        "top_features": sorted(zip(cols, rf.feature_importances_.round(4).tolist()), key=lambda t: -t[1])[:12],
    }
    # Final model: RF+GB average refit on everything for prediction
    final = Ensemble([make_rf(), make_gb()]).fit(df[cols].values, df["good"].values)
    joblib.dump({"model": final, "features": cols, "lead_days": lead,
                 "trained": datetime.now().isoformat(timespec="seconds")}, MODEL_DIR / f"lead{lead}.joblib")
    t = res["test"]
    log.info("lead %d: AUC coin %.2f | rule %.2f | RF %.2f | GB %.2f | ens %.2f | new place %.2f  (test %d rows from %s)",
             lead,
             t["coin_flip"].get("auc", float("nan")), t["rule_score"].get("auc", float("nan")),
             t["random_forest"].get("auc", float("nan")), t["grad_boost"].get("auc", float("nan")),
             t["ensemble"].get("auc", float("nan")), res["new_place"]["mean_auc"] or float("nan"), len(test), cut)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lead-days", type=int, nargs="+", default=[0, 1, 2])
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    labels = load_labels()
    log.info("labels: %d usable nights (%s)", len(labels), labels["labeler"].value_counts().to_dict() if len(labels) else {})
    results = [r for L in a.lead_days if (r := train_lead(L, labels))]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps({"generated": datetime.now().isoformat(timespec="seconds"), "results": results},
                                 indent=1) + "\n")


if __name__ == "__main__":
    main()
