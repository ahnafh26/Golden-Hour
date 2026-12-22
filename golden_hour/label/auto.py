"""Weak automatic labels from colour metrics (no human or API needed).

Per night: peak over usable frames (-10..+30 min) of a colour index built from the
fraction of vivid warm sky pixels; then ranked *within each camera* (white balance
and framing differ by camera) into a 0..1 percentile. Stored as labeler 'auto:color-v1'.

    python -m golden_hour.label.auto
"""
from __future__ import annotations

import json
import logging
from collections import defaultdict

import numpy as np

from .. import db
from ..cameras import load_cameras

log = logging.getLogger("auto")
LABELER = "auto:color-v1"


def colour_index(m: dict) -> float:
    return m.get("warm_frac", 0) * (0.5 + m.get("warm_sat", 0)) + 0.3 * m.get("gold_frac", 0) \
        + 0.02 * m.get("colorfulness", 0)


def build():
    rows = db.conn().execute(
        "SELECT f.cam_id, f.local_date, q.usable, q.metrics FROM frames f JOIN frame_quality q USING (cam_id, utc) "
        "WHERE f.offset_min BETWEEN -10 AND 30").fetchall()
    peak: dict = defaultdict(lambda: None)
    for r in rows:
        if not r["usable"] or not r["metrics"]:
            peak.setdefault((r["cam_id"], r["local_date"]), None)
            continue
        ci = colour_index(json.loads(r["metrics"]))
        k = (r["cam_id"], r["local_date"])
        peak[k] = ci if peak[k] is None else max(peak[k], ci)
    valid_from = {c.id: str(getattr(c, "valid_from", "")) for c in load_cameras()}
    by_cam = defaultdict(list)
    for (cam, d), v in peak.items():
        if d >= valid_from.get(cam, ""):  # skip evenings from before a camera's view changed
            by_cam[cam].append((d, v))
    con = db.conn()
    con.execute("DELETE FROM labels WHERE labeler=?", (LABELER,))
    n = 0
    for cam, items in by_cam.items():
        vals = np.array([v for _, v in items if v is not None])
        for d, v in items:
            if v is None:
                con.execute("INSERT OR REPLACE INTO labels (cam_id, local_date, labeler, usable, score, json) "
                            "VALUES (?,?,?,?,?,?)", (cam, d, LABELER, 0, None, None))
                continue
            pct = float((vals < v).mean()) if len(vals) else 0.5
            con.execute("INSERT OR REPLACE INTO labels (cam_id, local_date, labeler, usable, score, json) "
                        "VALUES (?,?,?,?,?,?)", (cam, d, LABELER, 1, pct, json.dumps({"colour_index": v})))
            n += 1
    con.commit()
    log.info("auto labels: %d usable nights across %d cameras", n, len(by_cam))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    build()
