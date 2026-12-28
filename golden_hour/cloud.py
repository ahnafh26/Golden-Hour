"""Hand newly trained models to the cloud worker, and bring back what it forecast.

The laptop trains, the worker makes the live forecast. A new set of models only goes live if the worker itself
accepts it: intact files, same code and scikit-learn, scores that haven't dropped, odds close to the current
model's, and a full rehearsal forecast that passes the site's own checks. Otherwise the current models stay.

    python -m golden_hour.cloud send       # laptop: upload the models and ask the worker to install them
    python -m golden_hour.cloud pull       # laptop: fetch the worker's forecasts, so verify.py can score them
    python -m golden_hour.cloud install    # worker: check state/incoming.tar.gz and swap it in
    python -m golden_hour.cloud rollback   # worker: go back to the previous models
    python -m golden_hour.cloud pack       # worker: collect the forecasts for pull

The laptop finds the worker through GOLDEN_HOUR_WORKER=project/zone/instance in .env; without it, send and pull
do nothing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

import joblib
import numpy as np
import sklearn

from .config import CAMERAS_FILE, DATA_DIR, REPO_DIR

log = logging.getLogger("cloud")
MODELS, PREVIOUS = DATA_DIR / "models", DATA_DIR / "models_previous"
STAGE, INCOMING = DATA_DIR / "stage", DATA_DIR / "incoming.tar.gz"
PULLED = DATA_DIR / "cloud"          # forecasts, nowcasts and sunsethue answers brought back from the worker
NAMES = ("lead0", "lead0_gfs", "lead1", "lead1_gfs", "lead2", "nowcast")
# the code a saved model depends on: if it differs, the worker needs updating before it can take new models
CODE = ("golden_hour/model/ensemble.py", "golden_hour/weather/features.py", "golden_hour/weather/goes.py",
        "golden_hour/nowcast.py", "golden_hour/predict.py")
# out-of-fold ROC-AUC sits near 0.744 / 0.722 / 0.688 and moves about 0.002 from day to day
FLOOR = {"lead0": 0.73, "lead1": 0.705, "lead2": 0.67, "nowcast": 0.73}
MAX_AUC_DROP, MAX_BRIER_RISE, MIN_ROWS, MAX_SHIFT = 0.01, 0.003, 0.98, 0.08
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class Rejected(RuntimeError):
    pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def code_id() -> str:
    h = hashlib.sha256()
    for p in [*(REPO_DIR / c for c in CODE), CAMERAS_FILE]:
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:16]


def load_all(folder: Path) -> dict:
    return {n: joblib.load(folder / f"{n}.joblib") for n in NAMES}


def versions(bundles: dict) -> dict:
    return {n: b["model_version"] for n, b in bundles.items()}


# ---- checks (worker) ----

def check_manifest(folder: Path, manifest: dict):
    if manifest["sklearn"] != sklearn.__version__:
        raise Rejected(f"trained with scikit-learn {manifest['sklearn']}, the worker has {sklearn.__version__}")
    if manifest["code"] != code_id():
        raise Rejected("the worker's code is not the code these models were trained with - update the worker first")
    for n in NAMES:
        p = folder / f"{n}.joblib"
        if not p.exists() or _sha(p) != manifest["sha256"].get(n):
            raise Rejected(f"{n} is missing or damaged")


def check_scores(new: dict, live: dict):
    """Against fixed floors as well as the live model, so small drops can't add up day after day."""
    for n, floor in FLOOR.items():
        a, b = new[n], live.get(n) or {}
        m, old = a.get("oof_calibrated") or {}, b.get("oof_calibrated") or {}
        if not m.get("roc_auc", 0) >= floor:
            raise Rejected(f"{n}: ROC-AUC {m.get('roc_auc')} is under the floor of {floor}")
        if a["rows"] < MIN_ROWS * b.get("rows", 0):
            raise Rejected(f"{n}: only {a['rows']} evenings, the live one had {b['rows']}")
        if old and m["roc_auc"] < old["roc_auc"] - MAX_AUC_DROP:
            raise Rejected(f"{n}: ROC-AUC fell {old['roc_auc']:.3f} -> {m['roc_auc']:.3f}")
        if old and m["brier"] > old["brier"] + MAX_BRIER_RISE:
            raise Rejected(f"{n}: Brier rose {old['brier']:.4f} -> {m['brier']:.4f}")


def check_odds(new: dict, live: dict, tonight: dict | None):
    """Every model gives usable odds, and nearly the same ones as the live model for tonight's real weather."""
    for n in NAMES:
        cols = new[n]["features"]
        p = new[n]["model"].predict_proba(np.zeros((1, len(cols))))[:, 1]
        if not (np.isfinite(p).all() and 0 <= p[0] <= 1):
            raise Rejected(f"{n}: unusable odds")
        if tonight is None or n not in live or live[n]["features"] != cols or not set(cols) <= set(tonight["features"]):
            continue
        at = [tonight["features"].index(c) for c in cols]
        X = np.vstack([np.asarray(g["X"], float)[np.asarray(g["p"]) >= 0] for g in tonight["groups"].values()])[:, at]
        if not len(X):
            continue
        a, b = (m[n]["model"].predict_proba(X)[:, 1] for m in (new, live))
        shift = float(np.abs(a - b).mean())
        log.info("%s: odds move %.1f points on average (%d places)", n, 100 * shift, len(X))
        if not shift <= MAX_SHIFT:
            raise Rejected(f"{n}: odds moved {100 * shift:.0f} points on average for the same weather")


def rehearse(stage: Path):
    """Make a whole forecast with the new models in a scratch folder and run the site's checks on it."""
    for p in DATA_DIR.iterdir():   # same weather cache, separate models and forecasts
        if p.is_dir() and p.name in ("weather", "geo", "frames"):
            (stage / p.name).symlink_to(p, target_is_directory=True)
    env = {**os.environ, "GOLDEN_HOUR_DATA": str(stage)}
    test = "from golden_hour import site; f = site.latest_forecast(); site.validate(site.export(f), site.export_rays(f))"
    for args in (["-m", "golden_hour.predict"], ["-c", test]):
        r = subprocess.run([sys.executable, *args], cwd=REPO_DIR, env=env, capture_output=True, text=True, timeout=1200)
        if r.returncode:
            raise Rejected(f"rehearsal forecast failed: {r.stderr.strip()[-300:]}")


def swap(new: Path):
    """The caller holds the pipeline lock, so no forecast is reading the models."""
    shutil.rmtree(PREVIOUS, ignore_errors=True)
    if MODELS.exists():
        os.replace(MODELS, PREVIOUS)
    try:
        os.replace(new, MODELS)
    except OSError:
        os.replace(PREVIOUS, MODELS)
        raise


def install() -> dict:
    from .joblock import pipeline_lock
    with pipeline_lock(wait=True, timeout=1200, poll=5):
        if not MODELS.exists() and PREVIOUS.exists():   # power cut in the middle of an earlier swap
            os.replace(PREVIOUS, MODELS)
        shutil.rmtree(STAGE, ignore_errors=True)
        folder = STAGE / "models"
        folder.mkdir(parents=True)
        try:
            with tarfile.open(INCOMING) as t:
                t.extractall(folder, filter="data")
            manifest = json.loads((folder / "manifest.json").read_text())
            check_manifest(folder, manifest)
            new, live = load_all(folder), load_all(MODELS)
            if versions(new) == versions(live):
                log.info("these models are already live")
                return versions(live)
            check_scores(new, live)
            t = DATA_DIR / "forecast" / "tonight_features.joblib"
            check_odds(new, live, joblib.load(t) if t.exists() else None)
            del live
            rehearse(STAGE)
            swap(folder)
            log.info("installed %s", versions(new))
            return versions(new)
        finally:
            shutil.rmtree(STAGE, ignore_errors=True)   # removes the links, not what they point to
            INCOMING.unlink(missing_ok=True)


def rollback() -> dict:
    from .joblock import pipeline_lock
    with pipeline_lock(wait=True, timeout=1200, poll=5):
        if not PREVIOUS.exists():
            raise Rejected("no previous models to go back to")
        tmp = DATA_DIR / "models_undone"
        shutil.rmtree(tmp, ignore_errors=True)
        os.replace(MODELS, tmp)
        os.replace(PREVIOUS, MODELS)
        os.replace(tmp, PREVIOUS)
        return versions(load_all(MODELS))


def slim(fc: dict) -> dict:
    """Only what the checks need: each camera's odds, without the map grids."""
    keep = ("date", "forecast_hour", "model_version", "cams")
    return {**{k: fc[k] for k in ("generated", "issued", "gfs_run") if k in fc},
            "nights": [{k: n[k] for k in keep if k in n} for n in fc["nights"]]}


def pack() -> Path:
    out, tmp = DATA_DIR / "outgoing.tar.gz", DATA_DIR / "outgoing"
    shutil.rmtree(tmp, ignore_errors=True)
    for kind in ("forecast", "nowcast", "sunsethue"):
        (tmp / kind).mkdir(parents=True)
        for f in sorted((DATA_DIR / kind).glob("*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            (tmp / kind / f.name).write_text(json.dumps(slim(d) if kind == "forecast" else d), encoding="utf-8")
    with tarfile.open(out, "w:gz") as t:
        t.add(tmp, arcname=".")
    shutil.rmtree(tmp)
    return out


# ---- laptop ----

def _gcloud(verb: str, *args: str, tries: int = 3) -> str:
    project, zone, _ = os.environ["GOLDEN_HOUR_WORKER"].split("/")
    cmd = [shutil.which("gcloud") or "gcloud", "compute", verb, *args, f"--project={project}", f"--zone={zone}",
           "--tunnel-through-iap", "--quiet"]
    for i in range(tries):
        r = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW,
                           timeout=2400)
        if r.returncode == 0:
            return r.stdout + r.stderr
        if "cloud: rejected" in r.stdout + r.stderr:   # an answer, not a connection problem
            break
        log.warning("gcloud %s failed (try %d)", verb, i + 1)
        if i + 1 < tries:
            time.sleep(20)
    raise RuntimeError(f"gcloud {verb}: {(r.stdout + r.stderr).strip()[-400:]}")


def _worker(command: str) -> str:
    return _gcloud("ssh", os.environ["GOLDEN_HOUR_WORKER"].split("/")[2],
                   f"--command=cd golden-hour/app && GOLDEN_HOUR_DATA=$HOME/golden-hour/state .venv/bin/python -m golden_hour.cloud {command}")


def send():
    host = os.environ["GOLDEN_HOUR_WORKER"].split("/")[2]
    receipt = DATA_DIR / "live_models.json"
    have = versions(load_all(MODELS))
    if receipt.exists() and json.loads(receipt.read_text()) == have:
        log.info("no new models since the last upload")
        return
    manifest = {"sklearn": sklearn.__version__, "code": code_id(), "versions": have,
                "sha256": {n: _sha(MODELS / f"{n}.joblib") for n in NAMES}}
    box = DATA_DIR / "upload"
    box.mkdir(exist_ok=True)
    try:
        (box / "manifest.json").write_text(json.dumps(manifest))
        with tarfile.open(box / "incoming.tar.gz", "w:gz", compresslevel=5) as t:
            t.add(box / "manifest.json", "manifest.json")
            for n in NAMES:
                t.add(MODELS / f"{n}.joblib", f"{n}.joblib")
        log.info("uploading %.0f MB", (box / "incoming.tar.gz").stat().st_size / 1e6)
        _gcloud("scp", str(box / "incoming.tar.gz"), f"{host}:golden-hour/state/incoming.tar.gz")
        out = _worker("install")
    finally:
        shutil.rmtree(box, ignore_errors=True)
    receipt.write_text(json.dumps(have))
    log.info("live on the worker: %s", out.strip()[-300:])


def pull():
    host = os.environ["GOLDEN_HOUR_WORKER"].split("/")[2]
    _worker("pack")
    PULLED.mkdir(exist_ok=True)
    f = PULLED / "outgoing.tar.gz"
    _gcloud("scp", f"{host}:golden-hour/state/outgoing.tar.gz", str(f))
    with tarfile.open(f) as t:
        t.extractall(PULLED, filter="data")
    f.unlink()
    log.info("have %s", {k: len(list((PULLED / k).glob("*.json"))) for k in ("forecast", "nowcast", "sunsethue")})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["send", "pull", "install", "rollback", "pack"])
    cmd = ap.parse_args().cmd
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if cmd in ("send", "pull") and not os.environ.get("GOLDEN_HOUR_WORKER"):
        log.info("no GOLDEN_HOUR_WORKER in .env - skipping")
        return
    try:
        globals()[cmd]()
    except Rejected as e:
        raise SystemExit(f"cloud: rejected, keeping the current models: {e}")


if __name__ == "__main__":
    main()
