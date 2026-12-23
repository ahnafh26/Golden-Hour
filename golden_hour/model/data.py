"""Training table shared by train.py and evaluate.py.

One row per camera-evening with weather features, the best available label, the camera's site (cameras at
the same site see the same sky, so they are always held out together) and the season.

The human exam set (hand-rated evenings in the "exam" split) is reserved: it is never used for training,
calibration, feature selection or thresholds - only for the final human check in evaluate.py.

Exclusion rule (2026-12-23): evenings with no usable frame within 15 min of sunset (coverage "missed", see
label/coverage.py) are unknown, not bad, and are left out of training and evaluation. They were labelled
good 45% of the time vs 20% for fully covered evenings (frames far from sunset catch afternoon light), and
dropping them nudged held-out ROC-AUC 0.698 -> 0.700 and Brier 0.1638 -> 0.1629 on the same test evenings.
"""
from __future__ import annotations

import json

import pandas as pd

from .. import db
from ..cameras import load_cameras
from ..config import DATA_DIR

NON_FEATURES = {"cam_id", "site", "local_date", "lead_days", "lat", "sunset_az",
                "valid_offset_min", "time_status", "ood_frac", "coverage"}   # bookkeeping columns, not features
SEASON = {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
          6: "summer", 7: "summer", 8: "summer", 9: "autumn", 10: "autumn", 11: "autumn"}


def reserved_exam() -> set[tuple[str, str]]:
    rows = db.conn().execute("SELECT cam_id, local_date, json FROM labels WHERE labeler='human:sheet'").fetchall()
    return {(r["cam_id"], r["local_date"]) for r in rows if json.loads(r["json"] or "{}").get("split") == "exam"}


def feature_cols(df: pd.DataFrame) -> list[str]:
    skip = NON_FEATURES | {"season", "src_rank", "labeler", "score", "good"}
    # d_* (3 h cloud trend) gave no gain when tested; kept out of the model
    return [c for c in df.columns if c not in skip and not c.startswith("d_")]


def load_dataset(lead: int, include_reserved: bool = False, include_missed: bool = False) -> pd.DataFrame:
    from .train import load_labels
    feats = pd.read_csv(DATA_DIR / f"features_lead{lead}.csv")
    labels = load_labels()
    df = feats.merge(labels, on=["cam_id", "local_date"], how="inner")
    sites = {c.id: (c.site or c.id) for c in load_cameras()}
    df["site"] = df["cam_id"].map(sites).fillna(df["cam_id"])
    df["season"] = pd.to_datetime(df["local_date"]).dt.month.map(SEASON)
    from ..label.coverage import coverage_table
    cov = coverage_table()[["cam_id", "local_date", "coverage"]]
    df = df.merge(cov, on=["cam_id", "local_date"], how="left")
    df["coverage"] = df["coverage"].fillna("missed")
    if not include_missed:
        df = df[df["coverage"] != "missed"]
    if not include_reserved:
        res = reserved_exam()
        df = df[[(c, d) not in res for c, d in zip(df["cam_id"], df["local_date"])]]
    return df.sort_values(["local_date", "cam_id"]).reset_index(drop=True)
