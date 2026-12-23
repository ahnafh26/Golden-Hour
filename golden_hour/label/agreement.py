"""Agreement between two human raters on the same evenings (and the AI labeller vs each of them).

The second rater's file (rater2.json from `calibrate --second-rater`) is stored as human:rater2. It is only
used here, never for training, so it stays an independent check.

    python -m golden_hour.label.agreement
"""
from __future__ import annotations

import json

import numpy as np

from .. import db
from ..config import DATA_DIR

ORDER = {"bad": 0, "okay": 1, "good": 2}


def cohen_kappa(a, b) -> float:
    a, b = np.asarray(a), np.asarray(b)
    cats = np.union1d(a, b)
    po = np.mean(a == b)
    pe = sum(np.mean(a == c) * np.mean(b == c) for c in cats)
    return float((po - pe) / (1 - pe)) if pe < 1 else 1.0


def weighted_kappa(a, b, k=3) -> float:
    """Quadratic-weighted kappa on the ordered bad < okay < good scale."""
    a, b = np.asarray(a), np.asarray(b)
    O = np.zeros((k, k))
    for x, y in zip(a, b):
        O[x, y] += 1
    W = np.array([[(i - j) ** 2 / (k - 1) ** 2 for j in range(k)] for i in range(k)])
    E = np.outer(O.sum(1), O.sum(0)) / O.sum()
    return float(1 - (W * O).sum() / (W * E).sum())


def load_rater2() -> int:
    path = DATA_DIR / "calibration" / "rater2.json"
    if not path.exists():
        return 0
    con = db.conn()
    con.execute("DELETE FROM labels WHERE labeler='human:rater2'")
    n = 0
    for r in json.loads(path.read_text()):
        t = r.get("tier")
        if t:
            score = {"good": 0.8, "okay": 0.5, "bad": 0.1}.get(t)
            con.execute("INSERT INTO labels (cam_id, local_date, labeler, usable, score, json) VALUES (?,?,?,?,?,?)",
                        (r["cam_id"], r["local_date"], "human:rater2", int(score is not None), score, json.dumps({"tiers": [t]})))
            n += 1
    con.commit()
    return n


def tiers(labeler: str) -> dict:
    out = {}
    for r in db.conn().execute("SELECT cam_id, local_date, json FROM labels WHERE labeler=?", (labeler,)).fetchall():
        js = json.loads(r["json"] or "{}")
        t = (js.get("tiers") or [js.get("tier")])[0]
        if t in ORDER:
            out[(r["cam_id"], r["local_date"])] = t
    return out


def main():
    n = load_rater2()
    a, b = tiers("human:sheet"), tiers("human:rater2")
    both = sorted(set(a) & set(b))
    if not both:
        print("no second-rater ratings yet: build the sheet with `python -m golden_hour.label.calibrate --second-rater`,"
              " have someone rate it, save rater2.json into <data>/calibration/, then rerun this")
        return
    x, y = [ORDER[a[k]] for k in both], [ORDER[b[k]] for k in both]
    gx, gy = [v == 2 for v in x], [v == 2 for v in y]
    print(f"{len(both)} evenings rated by both ({n} loaded)")
    print(f"  good vs not: agreement {np.mean(np.array(gx) == np.array(gy)):.0%}, Cohen kappa {cohen_kappa(gx, gy):.2f}")
    print(f"  3-level: exact agreement {np.mean(np.array(x) == np.array(y)):.0%}, quadratic-weighted kappa {weighted_kappa(x, y):.2f}")


if __name__ == "__main__":
    main()
