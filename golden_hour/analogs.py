"""Past evenings that looked like tonight, for the site's "evenings like this" section.

The archive evenings are grouped into weather types by the same four numbers the site shows for a place
(high/mid cloud, low cloud toward the sun, low cloud overhead, smoke). For each type we keep how often it
turned out good and a few real webcam photos, closest to the middle of the type first. The site finds the
type nearest to the forecast for your location and shows those.

Run it by hand (not in the daily job) - it writes images, and the archive only changes slowly:

    python -m golden_hour.analogs              # -> docs/analogs.json + docs/analogs/*.jpg
"""
from __future__ import annotations

import argparse
import json
import shutil

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from . import db
from .cameras import load_cameras
from .config import DATA_DIR, REPO_DIR
from .label.frames_for_night import jpeg_bytes, view_image
from .model.train import load_labels

OUT = REPO_DIR / "docs"
IMG_DIR = OUT / "analogs"
FEATS = ["canvas_100", "low_horizon_mean", "low_overhead", "smoke_near"]   # = grid high_mid, low_sun, low_over, smoke
NAMES = ["high_mid", "low_sun", "low_over", "smoke"]
SMOKE_WEIGHT = 25.0   # smoke is 0-3, put it on roughly the same footing as the 0-100 cloud numbers


def _table() -> pd.DataFrame:
    f = pd.read_csv(DATA_DIR / "features_lead0.csv", usecols=["cam_id", "local_date", *FEATS])
    lab = load_labels()[["cam_id", "local_date", "good", "labeler"]]
    df = f.merge(lab, on=["cam_id", "local_date"]).dropna(subset=FEATS[:3])
    df["smoke_near"] = df["smoke_near"].fillna(0)
    return df


def _best_frame(cam_id: str, local_date: str):
    """The usable frame closest to just after sunset (most colourful picks night shots lit by ski-slope lights)."""
    return db.conn().execute(
        "SELECT f.path FROM frames f JOIN frame_quality q USING (cam_id, utc) "
        "WHERE f.cam_id=? AND f.local_date=? AND q.usable=1 ORDER BY ABS(f.offset_min - 5) LIMIT 1",
        (cam_id, local_date)).fetchone()


def build(k: int, per: int, seed: int = 0) -> dict:
    df = _table()
    X = df[FEATS].to_numpy(float) * np.array([1, 1, 1, SMOKE_WEIGHT])
    km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(X)
    df["c"] = km.labels_
    dist = np.linalg.norm(X - km.cluster_centers_[km.labels_], axis=1)
    df["d"] = dist
    cams = {c.id: c for c in load_cameras()}
    azs = {(r["cam_id"], r["local_date"]): r["azimuth"] for r in
           db.conn().execute("SELECT cam_id, local_date, azimuth FROM nights").fetchall()}
    if IMG_DIR.exists():
        shutil.rmtree(IMG_DIR)
    IMG_DIR.mkdir(parents=True)
    groups = []
    for c in range(k):
        g = df[df["c"] == c].sort_values("d")
        photos, used = [], set()
        # the closest few, plus the closest good one so every type shows what "good" looked like if it happened
        good = g[g["good"] == 1].head(1)
        for _, r in pd.concat([good, g]).iterrows():
            if len(photos) >= per or r["cam_id"] in used or r["cam_id"] not in cams:
                continue
            fr = _best_frame(r["cam_id"], r["local_date"])
            if fr is None:
                continue
            img = view_image(cams[r["cam_id"]], fr["path"], azs.get((r["cam_id"], r["local_date"])))
            img.thumbnail((560, 420))
            name = f"{r['cam_id']}_{r['local_date']}.jpg"
            (IMG_DIR / name).write_bytes(jpeg_bytes(img, 74))
            used.add(r["cam_id"])
            photos.append(dict(src=f"analogs/{name}", place=cams[r["cam_id"]].name, date=r["local_date"],
                               good=int(r["good"])))
        center = km.cluster_centers_[c] / np.array([1, 1, 1, SMOKE_WEIGHT])
        groups.append(dict(center=[round(float(v), 1) for v in center], n=int(len(g)),
                           good_rate=round(float(g["good"].mean()), 3), photos=photos))
    return dict(features=NAMES, smoke_weight=SMOKE_WEIGHT, n_evenings=int(len(df)),
                label_sources=df["labeler"].str.split(":").str[0].value_counts().to_dict(), groups=groups)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=36, help="number of weather types")
    ap.add_argument("--per", type=int, default=4, help="photos per type")
    a = ap.parse_args()
    out = build(a.k, a.per)
    (OUT / "analogs.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    size = sum(p.stat().st_size for p in IMG_DIR.glob("*.jpg")) / 1e6
    print(f"{len(out['groups'])} weather types from {out['n_evenings']} evenings, "
          f"{len(list(IMG_DIR.glob('*.jpg')))} photos ({size:.1f} MB)")
    for gr in sorted(out["groups"], key=lambda g: -g["good_rate"])[:5]:
        print(f"  {gr['good_rate']:.0%} good of {gr['n']}: center {dict(zip(NAMES, gr['center']))}")


if __name__ == "__main__":
    main()
