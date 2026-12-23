"""Defensible evaluation of the sunset model.

Evenings close in time share weather, and cameras at the same site share a sky, so plain random splits
overstate skill. Every scheme here holds out whole blocks:

- rolling origin: test on each quarter, train only on evenings at least GAP_DAYS before it
- leave site out: test on one site (all its cameras), train on the other sites
- site + future: test on one site in a recent quarter, train on the other sites before that quarter

Metrics on the pooled held-out predictions: ROC-AUC, PR-AUC, Brier, log loss, reliability bins, and
precision/recall at a threshold chosen on validation data inside the training window (never the test set).
Confidence intervals come from a grouped bootstrap that resamples whole (site, week) blocks.
Baselines: the training-window prevalence and the hand-written cloud rule.

Calibration is fitted out-of-fold inside each training window (isotonic and Platt) and applied to the test
block, so the calibrated numbers are honest too. The reserved human exam set is scored last, once.

    python -m golden_hour.model.evaluate              # lead 0 in full, leads 1-2 rolling only
    python -m golden_hour.model.evaluate --quick      # fewer bootstrap draws, lead 0 only
"""
from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score

from ..config import REPO_DIR
from .data import feature_cols, load_dataset, reserved_exam
from .ensemble import Calibrator, Ensemble

log = logging.getLogger("evaluate")
REPORT_JSON = REPO_DIR / "reports" / "evaluation.json"
REPORT_MD = REPO_DIR / "reports" / "evaluation.md"
GAP_DAYS = 7          # buffer between training and test so one weather system doesn't sit in both
FIRST_TEST = "2024-01-01"
EPS = 1e-4


# ---------------------------------------------------------------- models

def make_model(class_weight=None, seed=0):
    from .train import make_gb, make_rf
    return Ensemble([make_rf(class_weight=class_weight, seed=seed), make_gb(seed=seed)])


def fit_predict(train: pd.DataFrame, test: pd.DataFrame, cols, class_weight=None) -> np.ndarray:
    m = make_model(class_weight).fit(train[cols].values, train["good"].values)
    return m.predict_proba(test[cols].values)[:, 1]


def inner_oof(train: pd.DataFrame, cols, class_weight=None, k=3) -> tuple[np.ndarray, np.ndarray]:
    """Out-of-fold predictions inside a training window: chronological chunks, each predicted by a model
    trained only on the chunks before it (with the same gap). Used to fit calibration and pick thresholds."""
    dates = np.sort(train["local_date"].unique())
    edges = [dates[int(len(dates) * i / (k + 1))] for i in range(1, k + 1)] + [None]
    ps, ys = [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        gap = (pd.Timestamp(lo) - timedelta(days=GAP_DAYS)).strftime("%Y-%m-%d")
        tr = train[train["local_date"] < gap]
        te = train[(train["local_date"] >= lo) & ((train["local_date"] < hi) if hi is not None else True)]
        if len(tr) < 300 or te["good"].nunique() < 2:
            continue
        ps.append(fit_predict(tr, te, cols, class_weight)); ys.append(te["good"].values)
    return (np.concatenate(ps), np.concatenate(ys)) if ps else (np.array([]), np.array([]))


def best_threshold(p, y) -> float:
    """Threshold maximising F1 on validation predictions."""
    best, bt = -1.0, 0.5
    for t in np.unique(np.round(p, 3)):
        pred = p >= t
        tp = (pred & (y == 1)).sum()
        if pred.sum() == 0 or tp == 0:
            continue
        prec, rec = tp / pred.sum(), tp / (y == 1).sum()
        f1 = 2 * prec * rec / (prec + rec)
        if f1 > best:
            best, bt = f1, float(t)
    return bt


# ---------------------------------------------------------------- metrics

def _blocks(df: pd.DataFrame) -> np.ndarray:
    week = pd.to_datetime(df["local_date"]).dt.strftime("%G-%V")
    return (df["site"].astype(str) + "|" + week).values


def point_metrics(y, p) -> dict:
    out = {"n": int(len(y)), "prevalence": float(np.mean(y))}
    if len(np.unique(y)) > 1:
        out["roc_auc"] = float(roc_auc_score(y, p))
        out["pr_auc"] = float(average_precision_score(y, p))
    if np.all((p >= 0) & (p <= 1)):
        out["brier"] = float(brier_score_loss(y, p))
        out["log_loss"] = float(log_loss(y, np.clip(p, EPS, 1 - EPS), labels=[0, 1]))
    return out


def with_ci(y, p, blocks, n_boot=300, seed=0) -> dict:
    """Point metrics plus 95% intervals from a bootstrap over whole (site, week) blocks."""
    out = point_metrics(y, p)
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(blocks, return_inverse=True)
    idx_by = [np.where(inv == i)[0] for i in range(len(uniq))]
    draws: dict = {k: [] for k in ("roc_auc", "pr_auc", "brier", "log_loss")}
    for _ in range(n_boot):
        take = np.concatenate([idx_by[i] for i in rng.integers(0, len(uniq), len(uniq))])
        m = point_metrics(y[take], p[take])
        for k in draws:
            if k in m:
                draws[k].append(m[k])
    out["ci95"] = {k: [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
                   for k, v in draws.items() if len(v) > 20}
    out["n_blocks"] = int(len(uniq))
    return out


def reliability(y, p, bins=10) -> list[dict]:
    """Equal-count bins: mean forecast vs observed frequency."""
    order = np.argsort(p)
    out = []
    for chunk in np.array_split(order, bins):
        if len(chunk):
            out.append({"mean_p": round(float(p[chunk].mean()), 4), "observed": round(float(y[chunk].mean()), 4),
                        "n": int(len(chunk))})
    return out


def at_threshold(y, p, thr) -> dict:
    pred = p >= thr
    tp = int((pred & (y == 1)).sum())
    return {"threshold": round(float(thr), 4), "precision": tp / max(1, int(pred.sum())),
            "recall": tp / max(1, int((y == 1).sum())), "called_good": int(pred.sum())}


# ---------------------------------------------------------------- schemes

def quarters(df: pd.DataFrame, start: str = FIRST_TEST) -> list[tuple[str, str]]:
    last = pd.Timestamp(df["local_date"].max())
    out, t = [], pd.Timestamp(start)
    while t <= last:
        nxt = t + pd.DateOffset(months=3)
        out.append((t.strftime("%Y-%m-%d"), nxt.strftime("%Y-%m-%d")))
        t = nxt
    return out


def rolling(df: pd.DataFrame, cols, class_weights=(None,), calibrate=True) -> pd.DataFrame:
    """Held-out predictions for every quarter from FIRST_TEST on (one row per test evening)."""
    rows = []
    for lo, hi in quarters(df):
        gap = (pd.Timestamp(lo) - timedelta(days=GAP_DAYS)).strftime("%Y-%m-%d")
        tr, te = df[df["local_date"] < gap], df[(df["local_date"] >= lo) & (df["local_date"] < hi)]
        if len(tr) < 500 or len(te) == 0:
            continue
        out = te[["cam_id", "site", "local_date", "season", "good", "rule_score"]].copy()
        out["prevalence"] = tr["good"].mean()
        for cw in class_weights:
            tag = "bal" if cw == "balanced" else "none"
            out[f"raw_{tag}"] = fit_predict(tr, te, cols, cw)
            if calibrate:
                vp, vy = inner_oof(tr, cols, cw)
                if len(vp) > 200 and len(np.unique(vy)) > 1:
                    for kind in ("isotonic", "platt"):
                        cal = Calibrator(kind).fit(vp, vy)
                        out[f"{kind}_{tag}"] = cal.predict(out[f"raw_{tag}"].values)
                        out[f"thr_{kind}_{tag}"] = best_threshold(cal.predict(vp), vy)
        rows.append(out)
        log.info("  quarter %s: train %d, test %d", lo, len(tr), len(te))
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def leave_site_out(df: pd.DataFrame, cols) -> pd.DataFrame:
    rows = []
    for site in sorted(df["site"].unique()):
        te, tr = df[df["site"] == site], df[df["site"] != site]
        if len(te) < 100:
            continue
        out = te[["cam_id", "site", "local_date", "season", "good", "rule_score"]].copy()
        out["prevalence"] = tr["good"].mean()
        out["raw_none"] = fit_predict(tr, te, cols)
        rows.append(out)
    return pd.concat(rows, ignore_index=True)


def site_future(df: pd.DataFrame, cols, n_quarters=4) -> pd.DataFrame:
    """Unseen site AND future dates: train on other sites before the quarter, test this site in it."""
    rows = []
    for lo, hi in quarters(df)[-n_quarters:]:
        gap = (pd.Timestamp(lo) - timedelta(days=GAP_DAYS)).strftime("%Y-%m-%d")
        for site in sorted(df["site"].unique()):
            te = df[(df["site"] == site) & (df["local_date"] >= lo) & (df["local_date"] < hi)]
            tr = df[(df["site"] != site) & (df["local_date"] < gap)]
            if len(te) < 20 or len(tr) < 500:
                continue
            out = te[["cam_id", "site", "local_date", "season", "good", "rule_score"]].copy()
            out["prevalence"] = tr["good"].mean()
            out["raw_none"] = fit_predict(tr, te, cols)
            rows.append(out)
    return pd.concat(rows, ignore_index=True)


def summarise(pred: pd.DataFrame, cols_p: list[str], n_boot: int) -> dict:
    y, blocks = pred["good"].values, _blocks(pred)
    res = {"n": int(len(pred)), "prevalence": float(y.mean()), "sites": int(pred["site"].nunique()),
           "baselines": {"prevalence": with_ci(y, pred["prevalence"].values, blocks, n_boot),
                         "cloud_rule": with_ci(y, pred["rule_score"].values, blocks, n_boot)}}
    for c in cols_p:
        if c not in pred:
            continue
        p = pred[c].values
        r = with_ci(y, p, blocks, n_boot)
        r["reliability"] = reliability(y, p)
        if "brier" in r and "brier" in res["baselines"]["prevalence"]:
            r["brier_skill_vs_prevalence"] = 1 - r["brier"] / res["baselines"]["prevalence"]["brier"]
        thr_col = "thr_" + c
        if thr_col in pred:
            # each test row carries the threshold picked on its own training window's validation data
            pr = pred[c].values >= pred[thr_col].values
            tp = int((pr & (y == 1)).sum())
            r["at_validation_threshold"] = {"precision": tp / max(1, int(pr.sum())), "recall": tp / max(1, int(y.sum())),
                                            "called_good": int(pr.sum()), "median_threshold": float(pred[thr_col].median())}
        res[c] = r
    return res


def breakdown(pred: pd.DataFrame, col: str, by: str) -> dict:
    out = {}
    for k, g in pred.groupby(by):
        m = point_metrics(g["good"].values, g[col].values)
        if m["n"] >= 50:
            out[str(k)] = {kk: (round(v, 4) if isinstance(v, float) else v) for kk, v in m.items()}
    return out


def human_exam(lead: int, cols, calibrator: Calibrator | None) -> dict:
    """The reserved hand-rated exam evenings, scored once with a model that never saw them."""
    full = load_dataset(lead, include_reserved=True)
    res = reserved_exam()
    is_exam = np.array([(c, d) in res for c, d in zip(full["cam_id"], full["local_date"])])
    tr, te = full[~is_exam], full[is_exam]
    te = te[te["labeler"] == "human:sheet"]
    if len(te) < 10:
        return {"n": int(len(te)), "note": "not enough reserved human evenings with weather features"}
    p = fit_predict(tr, te, cols)
    out = {"raw": point_metrics(te["good"].values, p)}
    if calibrator is not None:
        out["calibrated"] = point_metrics(te["good"].values, calibrator.predict(p))
    out["note"] = "small sample (one rater); treat as a sanity check, not a headline number"
    return out


# ---------------------------------------------------------------- report

def run(leads=(0, 1, 2), n_boot=300, full_lead0=True) -> dict:
    report = {"generated": datetime.now().isoformat(timespec="seconds"), "gap_days": GAP_DAYS,
              "first_test": FIRST_TEST, "bootstrap": f"{n_boot} draws over (site, ISO week) blocks", "leads": {}}
    for lead in leads:
        df = load_dataset(lead)
        cols = feature_cols(df)
        log.info("lead %d: %d rows, %d sites, prevalence %.3f", lead, len(df), df["site"].nunique(), df["good"].mean())
        full = full_lead0 and lead == 0
        roll = rolling(df, cols, class_weights=("balanced", None) if full else (None,))
        pcols = [c for c in roll.columns if c.split("_")[0] in ("raw", "isotonic", "platt")]
        entry = {"rows": int(len(df)), "label_sources": df["labeler"].value_counts().to_dict(),
                 "rolling_origin": summarise(roll, pcols, n_boot),
                 "by_season": breakdown(roll, "platt_none", "season"), "by_site": breakdown(roll, "platt_none", "site")}
        if full:
            entry["leave_site_out"] = summarise(leave_site_out(df, cols), ["raw_none"], n_boot)
            entry["site_and_future"] = summarise(site_future(df, cols), ["raw_none"], n_boot)
            vp, vy = inner_oof(df, cols)
            entry["human_exam"] = human_exam(lead, cols, Calibrator("platt").fit(vp, vy) if len(vp) else None)
        report["leads"][str(lead)] = entry
    return report


def _fmt(m: dict, k: str) -> str:
    if k not in m:
        return "-"
    ci = m.get("ci95", {}).get(k)
    return f"{m[k]:.3f}" + (f" [{ci[0]:.3f}, {ci[1]:.3f}]" if ci else "")


def write_markdown(rep: dict):
    L = ["# evaluation", "", f"generated {rep['generated']} - {rep['bootstrap']}; train/test gap {rep['gap_days']} days.",
         "All numbers are on held-out evenings. Brackets are 95% grouped-bootstrap intervals.", ""]
    for lead, e in rep["leads"].items():
        L += [f"## lead {lead} ({e['rows']} labelled evenings)", ""]
        for scheme in ("rolling_origin", "leave_site_out", "site_and_future"):
            s = e.get(scheme)
            if not s:
                continue
            L += [f"### {scheme.replace('_', ' ')} - n {s['n']}, prevalence {s['prevalence']:.3f}, sites {s['sites']}", "",
                  "| predictor | ROC-AUC | PR-AUC | Brier | log loss |", "|---|---|---|---|---|"]
            rows = [("prevalence (baseline)", s["baselines"]["prevalence"]), ("cloud rule (baseline)", s["baselines"]["cloud_rule"])]
            rows += [(k, v) for k, v in s.items() if isinstance(v, dict) and k not in ("baselines",) and "n" in v]
            for name, m in rows:
                L.append(f"| {name} | {_fmt(m, 'roc_auc')} | {_fmt(m, 'pr_auc')} | {_fmt(m, 'brier')} | {_fmt(m, 'log_loss')} |")
            L.append("")
        ro = e.get("rolling_origin", {})
        best = ro.get("platt_none")
        if best:
            L += ["### calibrated model (platt): reliability on held-out evenings", "",
                  "equal-count bins; a well-calibrated forecast has observed close to forecast.", "",
                  "| forecast (mean) | observed | evenings |", "|---|---|---|"]
            L += [f"| {b['mean_p']:.2f} | {b['observed']:.2f} | {b['n']} |" for b in best.get("reliability", [])]
            t = best.get("at_validation_threshold")
            if t:
                L += ["", f"at the threshold picked on each training window's own validation data (median "
                          f"{t['median_threshold']:.2f}, max F1): precision {t['precision']:.2f}, recall {t['recall']:.2f} "
                          f"({t['called_good']} evenings called good). never tuned on the test evenings.", ""]
            if "brier_skill_vs_prevalence" in best:
                L += [f"Brier skill vs the training-window prevalence: {best['brier_skill_vs_prevalence']:.1%}", ""]
        if "human_exam" in e:
            L += ["### reserved human exam", "", "```", json.dumps(e["human_exam"], indent=1), "```", ""]
    L += ["cloud rule Brier/log loss are not meaningful (it is a score, not a probability).", ""]
    # keep the hand-written investigations section across regenerations
    if REPORT_MD.exists():
        old = REPORT_MD.read_text(encoding="utf-8")
        if "## investigations" in old:
            L += [old[old.index("## investigations"):].rstrip(), ""]
    REPORT_MD.write_text("\n".join(L), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--from-json", action="store_true", help="rewrite evaluation.md from the saved json, no refit")
    a = ap.parse_args()
    if a.from_json:
        write_markdown(json.loads(REPORT_JSON.read_text(encoding="utf-8")))
        print(REPORT_MD.read_text(encoding="utf-8")[:4000])
        return
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    rep = run(leads=(0,) if a.quick else (0, 1, 2), n_boot=100 if a.quick else 300)
    REPORT_JSON.parent.mkdir(exist_ok=True)
    REPORT_JSON.write_text(json.dumps(rep, indent=1, default=float), encoding="utf-8")
    write_markdown(rep)
    print(REPORT_MD.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
