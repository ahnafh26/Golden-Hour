"""What a model or forecast was built from: rubric, camera config, label sources, coverage, features.

    python -m golden_hour.versions          # writes reports/versions.json
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime

import joblib

from . import db
from .config import CAMERAS_FILE, DATA_DIR, REPO_DIR

REPORT = REPO_DIR / "reports" / "versions.json"


def file_hash(path) -> str:
    return hashlib.sha1(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:10]


def cameras_version() -> str:
    return "cams-" + file_hash(CAMERAS_FILE)


def manifest() -> dict:
    from .label.coverage import coverage_table
    from .label.schema import RUBRIC_VERSION
    from .weather.features import FEATURE_VERSION
    labels = {}
    for r in db.conn().execute("SELECT labeler, usable, json FROM labels").fetchall():
        e = labels.setdefault(r["labeler"], {"n": 0, "usable": 0, "rubric_versions": {}})
        e["n"] += 1
        e["usable"] += int(r["usable"] or 0)
        if r["labeler"].startswith("claude"):
            rv = json.loads(r["json"] or "{}").get("rubric_version", "unversioned (rubric round 2, 2026-12-22)")
            e["rubric_versions"][rv] = e["rubric_versions"].get(rv, 0) + 1
    models = {}
    for p in sorted((DATA_DIR / "models").glob("lead*.joblib")):
        b = joblib.load(p)
        models[p.stem] = {k: b.get(k) for k in ("model_version", "feature_version", "rubric_version", "cameras_version",
                                                 "trained", "rows", "calibration", "excluded")}
    return {"generated": datetime.now().isoformat(timespec="seconds"), "rubric_version": RUBRIC_VERSION,
            "cameras_version": cameras_version(), "feature_version": FEATURE_VERSION, "labels": labels,
            "frame_coverage": coverage_table()["coverage"].value_counts().to_dict(), "models": models}


def main():
    REPORT.write_text(json.dumps(manifest(), indent=1, default=str) + "\n")
    print(REPORT.read_text())


if __name__ == "__main__":
    main()
