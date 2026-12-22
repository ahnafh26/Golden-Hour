"""Load the hand ratings from the calibration sheets into the labels table as 'human:sheet'.

Training prefers human labels over Claude and auto ones, and the labeller grader compares against them.
Tiers map onto the same 0-1 score the Claude grades use (good = score >= 0.6 in training):

    good -> 0.8   okay -> 0.5   bad -> 0.1   cant -> unusable

An evening rated twice (the consistency repeats) gets the mean of its scores, so okay+good counts as
good and bad+good doesn't.

    python -m golden_hour.label.human          # reads <data>/calibration/ratings*.json
"""
from __future__ import annotations

import json
from collections import defaultdict

from .. import db
from ..config import DATA_DIR

LABELER = "human:sheet"   # human:me is the older one-at-a-time label UI
SCORE = {"good": 0.8, "okay": 0.5, "bad": 0.1}


def load_ratings() -> dict:
    """(cam_id, local_date) -> {"tiers": [...], "split": practice|exam}; the first sheet counts as practice."""
    out: dict = defaultdict(lambda: {"tiers": [], "split": "practice"})
    for p in sorted((DATA_DIR / "calibration").glob("ratings*.json")):
        for r in json.loads(p.read_text()):
            if not r.get("tier"):
                continue
            e = out[(r["cam_id"], r["local_date"])]
            e["tiers"].append(r["tier"])
            if r.get("split"):
                e["split"] = r["split"]
    return dict(out)


def main():
    ratings = load_ratings()
    con = db.conn()
    con.execute("DELETE FROM labels WHERE labeler=?", (LABELER,))
    n_good = 0
    for (cam, d), e in ratings.items():
        scores = [SCORE[t] for t in e["tiers"] if t in SCORE]
        usable = int(bool(scores))
        score = sum(scores) / len(scores) if scores else None
        n_good += bool(score is not None and score >= 0.6)
        con.execute("INSERT INTO labels (cam_id, local_date, labeler, usable, score, json) VALUES (?,?,?,?,?,?)",
                    (cam, d, LABELER, usable, score, json.dumps(e)))
    con.commit()
    print(f"{len(ratings)} rated evenings stored as {LABELER} ({n_good} good)")


if __name__ == "__main__":
    main()
