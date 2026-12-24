"""Train and evaluate sunset models for each forecast lead time.

Target: "good sunset" (binary). Label source per night, best available first:
human > claude > auto colour label. For grades (human/Claude) good = grade >= 6/10;
for the auto colour label good = top 25% of that camera's evenings.

This script only fits the production models (calibrated, versioned). Skill is measured by
model/evaluate.py with grouped rolling / leave-site-out / site+future holdouts.

    python -m golden_hour.model.train                    # all leads
    python -m golden_hour.model.train --lead-days 0
"""
from __future__ import annotations

import argparse
import json
import logging
import os
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier

from .. import db
from ..config import DATA_DIR, REPO_DIR

log = logging.getLogger("train")
MODEL_DIR = DATA_DIR / "models"
MODEL_DIR.mkdir(exist_ok=True)
REPORT = REPO_DIR / "reports" / "metrics.json"
# lat / sunset_az mostly identify the camera, so they are not features (see model/data.py NON_FEATURES)
GOOD_GRADE = 0.6
AUTO_GOOD_PCT = 0.75


def make_rf(class_weight=None, seed=0):
    # class_weight="balanced" inflated probabilities (top decile 0.60 forecast vs 0.42 observed) with no
    # AUC gain on the rolling evaluation, so the default is unweighted
    return RandomForestClassifier(n_estimators=300, min_samples_leaf=5, max_features=0.5, n_jobs=-1,
                                  random_state=seed, class_weight=class_weight)


def make_gb(seed=0):
    return HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
                                          l2_regularization=1.0, random_state=seed)


def save_model(obj, path):
    """Write then rename, so a forecast run never loads a half-written model."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    joblib.dump(obj, tmp)
    os.replace(tmp, path)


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


def train_lead(lead: int) -> dict | None:
    """Fit the production model for one lead: unweighted RF + GB average, Platt-calibrated on out-of-fold
    predictions from chronological chunks. The reserved human exam set is excluded (see model/data.py).
    Skill is measured separately and honestly by model/evaluate.py - nothing here is a test score."""
    from .data import feature_cols, load_dataset
    from .ensemble import Calibrated, Calibrator
    from .evaluate import inner_oof, make_model, point_metrics
    from ..weather.features import FEATURE_VERSION
    if not (DATA_DIR / f"features_lead{lead}.csv").exists():
        log.warning("missing features_lead%d.csv - run golden_hour.weather.features", lead)
        return None
    df = load_dataset(lead)
    if len(df) < 500 or df["good"].nunique() < 2:
        log.warning("lead %d: only %d labelled rows - skipping", lead, len(df))
        return None
    cols = feature_cols(df)
    vp, vy = inner_oof(df, cols, class_weight=None)
    cal = Calibrator("platt").fit(vp, vy)
    model = make_model(class_weight=None).fit(df[cols].values, df["good"].values)
    trained = datetime.now()
    version = f"{trained:%Y%m%d-%H%M}-L{lead}"
    from ..label.schema import RUBRIC_VERSION
    from ..versions import cameras_version
    meta = {"lead_days": lead, "model_version": version, "feature_version": FEATURE_VERSION,
            "rubric_version": RUBRIC_VERSION, "cameras_version": cameras_version(),
            "trained": trained.isoformat(timespec="seconds"), "rows": int(len(df)),
            "prevalence": float(df["good"].mean()), "label_sources": df["labeler"].value_counts().to_dict(),
            "class_weight": None, "calibration": "platt on out-of-fold predictions (3 chronological chunks, 7-day gap)",
            "excluded": "reserved human exam evenings; evenings with no frame within 15 min of sunset",
            # validation-only diagnostics of the calibrator (not a test score - see reports/evaluation.md)
            "oof_raw": point_metrics(vy, vp), "oof_calibrated": point_metrics(vy, cal.predict(vp))}
    save_model({"model": Calibrated(model, cal), "features": cols, **meta}, MODEL_DIR / f"lead{lead}.joblib")
    hr = [c for c in cols if c.startswith("hr_")]
    if hr:   # explicit fallback for when hrrr isn't available at forecast time: same recipe, gfs-only columns
        gcols = [c for c in cols if c not in hr]
        gp, gy = inner_oof(df, gcols, class_weight=None)
        gmodel = make_model(class_weight=None).fit(df[gcols].values, df["good"].values)
        save_model({"model": Calibrated(gmodel, Calibrator("platt").fit(gp, gy)), "features": gcols,
                    **{**meta, "model_version": version + "-gfs", "fallback_for": version}},
                   MODEL_DIR / f"lead{lead}_gfs.joblib")
    log.info("lead %d: %s, %d rows, oof brier raw %.4f -> calibrated %.4f", lead, version, len(df),
             meta["oof_raw"]["brier"], meta["oof_calibrated"]["brier"])
    return {**meta, "features": cols}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lead-days", type=int, nargs="+", default=[0, 1, 2])
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    results = [r for L in a.lead_days if (r := train_lead(L))]
    REPORT.parent.mkdir(exist_ok=True)
    from ..versions import main as write_versions
    write_versions()
    REPORT.write_text(json.dumps({"generated": datetime.now().isoformat(timespec="seconds"), "results": results},
                                 indent=1) + "\n")


if __name__ == "__main__":
    main()
