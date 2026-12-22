"""Grade a labeller against the hand ratings (human:sheet).

Plain agreement is misleading because most evenings aren't good (saying "not good" every time already
scores ~80%), so the headline numbers are:

    catch rate - of the evenings I called good, how many the labeller also called good   (recall)
    hit rate   - of the evenings the labeller called good, how many I agreed with        (precision)

Tune on --split practice, report on --split exam once.

    python -m golden_hour.label.grade                              # the auto colour labels, all splits
    python -m golden_hour.label.grade --labeler claude:claude-haiku-5-5 --split practice
"""
from __future__ import annotations

import argparse
import json

import numpy as np
from sklearn.metrics import roc_auc_score

from .. import db
from ..model.train import AUTO_GOOD_PCT, GOOD_GRADE
from .human import LABELER as HUMAN


def _is_good(labeler: str, usable: int, score) -> bool:
    if not usable or score is None:
        return False
    return score >= (AUTO_GOOD_PCT if labeler.startswith("auto") else GOOD_GRADE)


def grade(labeler: str, split: str = "all") -> dict:
    con = db.conn()
    rows = con.execute(
        "SELECT h.cam_id, h.local_date, h.score AS hs, h.json AS hj, o.usable AS ou, o.score AS os "
        "FROM labels h JOIN labels o ON o.cam_id=h.cam_id AND o.local_date=h.local_date AND o.labeler=? "
        "WHERE h.labeler=? AND h.usable=1", (labeler, HUMAN)).fetchall()
    rows = [r for r in rows if split == "all" or json.loads(r["hj"])["split"] == split]
    if not rows:
        return {"n": 0}
    y = np.array([r["hs"] >= GOOD_GRADE for r in rows])
    p = np.array([_is_good(labeler, r["ou"], r["os"]) for r in rows])
    s = np.array([(r["os"] if r["ou"] and r["os"] is not None else 0.0) for r in rows])
    out = dict(n=len(rows), good=int(y.sum()), called_good=int(p.sum()),
               catch_rate=float((p & y).sum() / max(1, y.sum())),
               hit_rate=float((p & y).sum() / max(1, p.sum())),
               agreement=float((p == y).mean()))
    if 0 < y.sum() < len(y):
        out["auc"] = float(roc_auc_score(y, s))
    out["misses"] = [(r["cam_id"], r["local_date"]) for r, yy, pp in zip(rows, y, p) if yy and not pp]
    out["false_alarms"] = [(r["cam_id"], r["local_date"]) for r, yy, pp in zip(rows, y, p) if pp and not yy]
    return out


def self_consistency() -> tuple[int, int]:
    """How often the repeated evenings got the same good / not-good call: the ceiling for any labeller."""
    same = n = 0
    for (hj,) in db.conn().execute("SELECT json FROM labels WHERE labeler=?", (HUMAN,)).fetchall():
        tiers = json.loads(hj)["tiers"]
        if len(tiers) > 1:
            n += 1
            same += len({t == "good" for t in tiers}) == 1
    return same, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labeler", default="auto:color-v1")
    ap.add_argument("--split", default="all", choices=["all", "practice", "exam"])
    ap.add_argument("--show", action="store_true", help="list the misses and false alarms")
    a = ap.parse_args()
    r = grade(a.labeler, a.split)
    if not r["n"]:
        print("no overlap with the hand ratings yet")
        return
    same, n = self_consistency()
    print(f"{a.labeler} vs {HUMAN} ({a.split}, {r['n']} evenings, {r['good']} good)")
    print(f"  catch rate {r['catch_rate']:.0%}   hit rate {r['hit_rate']:.0%}   agreement {r['agreement']:.0%}"
          + (f"   AUC {r['auc']:.2f}" if "auc" in r else ""))
    if n:
        print(f"  (my own consistency on {n} repeats: {same}/{n} = {same / n:.0%})")
    if a.show:
        print("  missed:", r["misses"])
        print("  false alarms:", r["false_alarms"])


if __name__ == "__main__":
    main()
