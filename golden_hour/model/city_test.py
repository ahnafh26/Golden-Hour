"""Does it work in a dense city? Predict one site as if the model had never seen it.

For each quarter the model trains on every other site, up to a week before the quarter starts, then predicts the
city. The default is the Montreal tower camera, which looks at the sunset over the downtown skyline.

    python -m golden_hour.model.city_test            # writes reports/city_test.json
"""

import argparse
import json
from datetime import datetime

import pandas as pd

from . import evaluate as E

LIMITS = "one city, seen from a tower above the rooftops, so it doesn't cover a street-level view"


def predict_unseen(df: pd.DataFrame, cols: list[str], site: str) -> pd.DataFrame:
    rows = []
    for lo, hi in E.quarters(df):
        gap = (pd.Timestamp(lo) - pd.Timedelta(days=E.GAP_DAYS)).strftime("%Y-%m-%d")
        te = df[(df["site"] == site) & (df["local_date"] >= lo) & (df["local_date"] < hi)]
        tr = df[(df["site"] != site) & (df["local_date"] < gap)]
        if len(te) < 20 or len(tr) < 500:
            continue
        out = te[["cam_id", "site", "local_date", "season", "good", "rule_score"]].copy()
        vp, vy = E.inner_oof(tr, cols)
        out["p"] = E.Calibrator("platt").fit(vp, vy).predict(E.fit_predict(tr, te, cols))
        rows.append(out)
    return pd.concat(rows, ignore_index=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="montreal")
    a = ap.parse_args()
    df = E.load_dataset(0)
    pred = predict_unseen(df, E.feature_cols(df), a.site)
    y, blocks = pred["good"].values, E._blocks(pred)
    rep = {"generated": datetime.now().isoformat(timespec="minutes"), "site": a.site, "lead_days": 0, "limits": LIMITS,
           "evenings": len(pred), "from": pred["local_date"].min(), "to": pred["local_date"].max(), "good_rate": round(float(y.mean()), 4)}
    for name, col in (("model", "p"), ("cloud_rule", "rule_score")):
        m = E.with_ci(y, pred[col].values, blocks, 1000)
        rep[name] = {"roc_auc": round(m["roc_auc"], 4), "ci95": [round(v, 4) for v in m["ci95"]["roc_auc"]]}
    rep["reliability"] = E.reliability(y, pred["p"].values, bins=5)
    out = E.REPO_DIR / "reports" / "city_test.json"
    out.write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
