"""Head-to-head check against Sunsethue (sunsethue.com), scored on what our webcams saw.

Once a day, right after its own midday forecast, the cloud worker asks the Sunsethue API for the next three sunsets at
each camera and stores the raw answers. Each Sunsethue fetch is paired with our forecast file issued closest to
it (within 2 hours), so both forecasts had the same moment to work with. Evenings are scored once labelled,
with the same labels as everything else, and only evenings after our model's training day count (as in
verify.py).

Sunsethue data is used for personal, non-commercial comparison and is credited wherever it appears, per its
terms (https://sunsethue.com/terms). Free tier: 1000 credits a day; one fetch is 16 cameras x 3 sunsets x 5
credits = 240.

    python -m golden_hour.sunsethue fetch     # store today's Sunsethue forecasts (needs SUNSETHUE_API_KEY)
    python -m golden_hour.sunsethue report    # write reports/sunsethue_benchmark.md
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
from sklearn.metrics import roc_auc_score

from .cameras import load_cameras
from .config import DATA_DIR, REPO_DIR

log = logging.getLogger("sunsethue")
API = "https://api.sunsethue.com/forecast"
OUT_DIR = DATA_DIR / "sunsethue"
FORECAST_DIR = DATA_DIR / "forecast"
CLOUD = DATA_DIR / "cloud"   # brought back from the worker (cloud.py pull)
REPORT_MD = REPO_DIR / "reports" / "sunsethue_benchmark.md"
REPORT_JSON = REPO_DIR / "reports" / "sunsethue_benchmark.json"
LOCAL = ZoneInfo("America/Toronto")
MAX_GAP_H = 2.0
CREDIT = "Comparison forecasts from [Sunsethue](https://sunsethue.com/), used for non-commercial comparison."


def _get(lat: float, lon: float, key: str) -> dict:
    offset = datetime.now(LOCAL).utcoffset().total_seconds() / 3600
    url = f"{API}?latitude={lat:.4f}&longitude={lon:.4f}&days=3&type=sunset&timezone={offset:g}"
    req = urllib.request.Request(url, headers={"x-api-key": key, "User-Agent": "golden-hour-benchmark"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch() -> int:
    key = os.environ.get("SUNSETHUE_API_KEY", "").strip()
    if not key:
        log.warning("no SUNSETHUE_API_KEY in .env - skipping")
        return 0
    now = datetime.now(timezone.utc)
    out = {"fetched": now.isoformat(timespec="seconds"), "source": "Sunsethue API /forecast (sunsethue.com)",
           "cams": {}}
    for cam in load_cameras():   # all of them: our forecast files cover every camera, live or not
        try:
            out["cams"][cam.id] = _get(cam.lat, cam.lon, key)
        except Exception as e:   # one camera failing (or the daily quota) shouldn't lose the rest
            log.warning("%s: %s", cam.id, e)
    if not out["cams"]:
        return 0
    OUT_DIR.mkdir(exist_ok=True)
    path = OUT_DIR / f"{now:%Y-%m-%d_%H%M}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(out), encoding="utf-8")
    os.replace(tmp, path)
    log.info("stored %d cameras -> %s", len(out["cams"]), path.name)
    return len(out["cams"])


def _ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def pair(sh_files: list[dict], ours: list[dict]) -> list[dict]:
    """One row per (camera, evening, lead day): Sunsethue quality and our probability from forecasts issued
    within MAX_GAP_H of each other. The first pair for each key wins, so repeated fetches don't double count."""
    rows, seen = [], set()
    ours = sorted(ours, key=lambda f: f["issued"])
    for sh in sorted(sh_files, key=lambda f: f["fetched"]):
        t = _ts(sh["fetched"])
        near = min(ours, key=lambda f: abs((_ts(f["issued"]) - t).total_seconds()), default=None)
        if near is None or abs((_ts(near["issued"]) - t).total_seconds()) > MAX_GAP_H * 3600:
            continue
        issue_day = t.astimezone(LOCAL).date()
        our_p = {(c["cam_id"], n["date"]): (c["p_good"], n.get("model_version") or "")
                 for n in near.get("nights", []) for c in n.get("cams", [])}
        for cam_id, resp in sh["cams"].items():
            for ev in resp.get("data", []):
                if ev.get("type") != "sunset" or not ev.get("model_data"):
                    continue
                day = _ts(ev["time"]).astimezone(LOCAL).date()
                key = (cam_id, day.isoformat(), (day - issue_day).days)
                if key in seen or (cam_id, key[1]) not in our_p or not 0 <= key[2] <= 2:
                    continue
                seen.add(key)
                p, mv = our_p[(cam_id, key[1])]
                rows.append(dict(cam_id=cam_id, date=key[1], lead_day=key[2], ours=p, sunsethue=ev["quality"],
                                 sunsethue_cloud=ev.get("cloud_cover"), model_version=mv,
                                 issued=near["issued"], fetched=sh["fetched"]))
    return rows


def _trained_day(model_version: str) -> str:
    """'20261225-1156-L0' -> '2026-12-25' (empty if unknown, which excludes nothing)."""
    v = model_version[:8]
    return f"{v[:4]}-{v[4:6]}-{v[6:]}" if v.isdigit() else ""


def _auc(y, s):
    return float(roc_auc_score(y, s)) if 0 < sum(y) < len(y) else None


def score(rows: list[dict], labels: dict, n_boot: int = 2000, seed: int = 0) -> dict:
    """AUC for both on the same evenings, with a bootstrap over dates (cameras on one evening share weather)."""
    res = {}
    for lead in (0, 1, 2):
        rs = [r for r in rows if r["lead_day"] == lead and (r["cam_id"], r["date"]) in labels
              and r["date"] > _trained_day(r["model_version"])]
        y = np.array([labels[(r["cam_id"], r["date"])] for r in rs])
        a, b = np.array([r["ours"] for r in rs]), np.array([r["sunsethue"] for r in rs])
        out = dict(n=len(rs), good=int(y.sum()) if len(y) else 0, dates=len({r["date"] for r in rs}),
                   ours=_auc(y, a) if len(y) else None, sunsethue=_auc(y, b) if len(y) else None, diff_ci=None)
        if out["ours"] is not None and out["dates"] >= 5:
            rng = np.random.default_rng(seed)
            dates = sorted({r["date"] for r in rs})
            idx = {d: [i for i, r in enumerate(rs) if r["date"] == d] for d in dates}
            diffs = []
            for _ in range(n_boot):
                take = np.concatenate([idx[d] for d in rng.choice(dates, len(dates))])
                ya, sa, sb = y[take], a[take], b[take]
                if 0 < ya.sum() < len(ya):
                    diffs.append(roc_auc_score(ya, sa) - roc_auc_score(ya, sb))
            if diffs:
                out["diff_ci"] = [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))]
        res[lead] = out
    return res


def _load(dirpath, pattern="*.json"):
    out = []
    for f in sorted(dirpath.glob(pattern)) if dirpath.exists() else []:
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            log.warning("unreadable %s", f.name)
    return out


def report() -> dict:
    from .model.train import load_labels
    rows = pair(_load(OUT_DIR) + _load(CLOUD / "sunsethue"),
                [f for f in _load(FORECAST_DIR) + _load(CLOUD / "forecast") if "issued" in f])
    lab = load_labels()
    labels = {(r.cam_id, r.local_date): int(r.good) for r in lab.itertuples()} if len(lab) else {}
    res = score(rows, labels)
    fmt = lambda v: "-" if v is None else f"{v:.2f}"   # noqa: E731
    names = {0: "tonight", 1: "tomorrow", 2: "in 2 days"}
    lines = ["# Golden Hour vs. Sunsethue", "",
             "Both forecasts for our webcam locations, made within 2 hours of each other, scored against what the",
             "cameras saw (same labels as the rest of the evaluation). ROC-AUC: 0.5 = coin flip. The interval is a",
             "95% bootstrap over evenings for (our AUC - Sunsethue AUC); if it includes 0 there is no clear winner.",
             "Sunsethue's score is a 0-1 quality index, not a probability, so only ranking (AUC) is compared.", "",
             f"Updated {datetime.now():%Y-%m-%d}. Comparison started 2026-12-26.", "",
             "| Forecast for | Camera-evenings (good) | Golden Hour | Sunsethue | Difference, 95% interval |",
             "|---|---|---|---|---|"]
    for lead, r in res.items():
        ci = "-" if r["diff_ci"] is None else f"{r['diff_ci'][0]:+.2f} to {r['diff_ci'][1]:+.2f}"
        lines.append(f"| {names[lead]} | {r['n']} ({r['good']}) | {fmt(r['ours'])} | {fmt(r['sunsethue'])} | {ci} |")
    lines += ["", "Limits: only our 16 camera spots, mostly over open water and all in the Great Lakes region; the",
              "labels are our own (webcam frames graded by Claude Haiku or colour), not Sunsethue's definition of",
              "quality; winter evenings only until the comparison has run through other seasons.", "", CREDIT, ""]
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    REPORT_JSON.write_text(json.dumps({"generated": datetime.now().isoformat(timespec="minutes"),
                                       "by_lead_day": res, "credit": CREDIT}, indent=1) + "\n",
                           encoding="utf-8", newline="\n")
    log.info("%d paired camera-evenings; %s", len(rows), {k: (v["n"], v["ours"], v["sunsethue"]) for k, v in res.items()})
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "report"])
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    fetch() if a.cmd == "fetch" else report()


if __name__ == "__main__":
    main()
