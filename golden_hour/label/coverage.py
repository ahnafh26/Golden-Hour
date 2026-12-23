"""How well an evening's frames cover the sunset window.

Colour usually peaks between ~10 min before and ~20 min after sunset. Hourly or half-hourly cameras can
miss that entirely, and an evening with no frame in the window must not count as a "bad" sunset - it is
"unknown". Status per evening:

    full    a usable frame within PEAK of sunset and no gap longer than MAX_GAP inside the window
    sparse  frames near sunset, but with long gaps (colour could have come and gone unseen)
    missed  no usable frame within PEAK of sunset

    python -m golden_hour.label.coverage        # summary by camera
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import db

WINDOW = (-20, 30)   # minutes from sunset we care about
PEAK = 15            # a frame within this many minutes of sunset is needed to judge the evening
MAX_GAP = 25


def coverage_table() -> pd.DataFrame:
    rows = db.conn().execute(
        "SELECT f.cam_id, f.local_date, f.offset_min FROM frames f "
        "LEFT JOIN frame_quality q USING (cam_id, utc) WHERE COALESCE(q.usable, 1) = 1").fetchall()
    df = pd.DataFrame([dict(r) for r in rows])
    out = []
    for (cam, d), g in df.groupby(["cam_id", "local_date"]):
        offs = np.sort(g["offset_min"].to_numpy(float))
        nearest = float(np.min(np.abs(offs))) if len(offs) else np.inf
        inside = offs[(offs >= WINDOW[0]) & (offs <= WINDOW[1])]
        pts = np.concatenate([[WINDOW[0]], inside, [WINDOW[1]]])
        gap = float(np.max(np.diff(pts)))
        status = "missed" if nearest > PEAK else ("sparse" if gap > MAX_GAP else "full")
        out.append(dict(cam_id=cam, local_date=d, n_frames=int(len(offs)), nearest_min=round(nearest, 1),
                        max_gap_min=round(gap, 1), coverage=status))
    return pd.DataFrame(out)


def main():
    t = coverage_table()
    print(t["coverage"].value_counts().to_string())
    print(pd.crosstab(t["cam_id"], t["coverage"]).to_string())


if __name__ == "__main__":
    main()
