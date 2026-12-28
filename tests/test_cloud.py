"""New models only go live if they pass; anything else leaves the current ones alone."""
import json
import tarfile

import joblib
import numpy as np
import pytest
import sklearn

from golden_hour import cloud


class Fixed:
    def __init__(self, p):
        self.p = p

    def predict_proba(self, X):
        return np.column_stack([np.full(len(X), 1 - self.p), np.full(len(X), self.p)])


def bundles(tag, p=0.25, auc=0.76, brier=0.15, rows=11000):
    return {n: {"model": Fixed(p), "features": ["a", "b"], "model_version": f"{tag}-{n}", "rows": rows,
                "oof_calibrated": {"roc_auc": auc, "brier": brier}} for n in cloud.NAMES}


def write(folder, bs):
    folder.mkdir(parents=True, exist_ok=True)
    for n, b in bs.items():
        joblib.dump(b, folder / f"{n}.joblib")


@pytest.fixture
def worker(tmp_path, monkeypatch):
    for k, v in dict(DATA_DIR=tmp_path, MODELS=tmp_path / "models", PREVIOUS=tmp_path / "models_previous",
                     STAGE=tmp_path / "stage", INCOMING=tmp_path / "incoming.tar.gz").items():
        monkeypatch.setattr(cloud, k, v)
    from golden_hour import joblock
    monkeypatch.setattr(joblock.pipeline_lock.__wrapped__, "__defaults__", (True, 10, 1, tmp_path / "lock"))
    monkeypatch.setattr(cloud, "rehearse", lambda stage: None)
    write(tmp_path / "models", bundles("old"))
    (tmp_path / "forecast").mkdir()
    joblib.dump({"features": ["a", "b"], "groups": {"grid": {"X": np.ones((5, 2)), "p": [.2, .2, -1, .3, .3]}}},
                tmp_path / "forecast" / "tonight_features.joblib")

    def deliver(bs, **change):
        src = tmp_path / "src"
        write(src, bs)
        m = {"sklearn": sklearn.__version__, "code": cloud.code_id(),
             "sha256": {n: cloud._sha(src / f"{n}.joblib") for n in cloud.NAMES}, **change}
        (src / "manifest.json").write_text(json.dumps(m))
        with tarfile.open(cloud.INCOMING, "w:gz") as t:
            for f in src.iterdir():
                t.add(f, f.name)
    return deliver


def live():
    return cloud.load_all(cloud.MODELS)["lead0"]["model_version"]


def test_good_models_go_live_and_can_be_rolled_back(worker):
    worker(bundles("new", p=0.27))
    cloud.install()
    assert live() == "new-lead0" and not cloud.STAGE.exists() and not cloud.INCOMING.exists()
    cloud.rollback()
    assert live() == "old-lead0"


@pytest.mark.parametrize("bad, why", [
    (dict(auc=0.60), "floor"), (dict(auc=0.745), "ROC-AUC fell"), (dict(brier=0.16), "Brier rose"),
    (dict(rows=5000), "evenings"), (dict(p=0.60), "odds moved"), (dict(p=float("nan")), "unusable"),
    (dict(auc=float("nan")), "floor")])
def test_worse_or_odd_models_are_refused(worker, bad, why):
    worker(bundles("new", **bad))
    with pytest.raises(cloud.Rejected, match=why):
        cloud.install()
    assert live() == "old-lead0" and not cloud.STAGE.exists()


@pytest.mark.parametrize("change, why", [
    (dict(sklearn="0.1"), "scikit-learn"), (dict(code="x"), "update the worker"), (dict(sha256={}), "damaged")])
def test_mismatched_or_damaged_uploads_are_refused(worker, change, why):
    worker(bundles("new"), **change)
    with pytest.raises(cloud.Rejected, match=why):
        cloud.install()
    assert live() == "old-lead0"


def test_a_failed_rehearsal_keeps_the_current_models(worker, monkeypatch):
    def fail(stage):
        raise cloud.Rejected("rehearsal forecast failed")
    monkeypatch.setattr(cloud, "rehearse", fail)
    worker(bundles("new"))
    with pytest.raises(cloud.Rejected):
        cloud.install()
    assert live() == "old-lead0"


def test_slim_keeps_what_the_checks_read():
    fc = {"generated": "g", "issued": "i", "gfs_run": "r", "nights": [
        {"date": "d", "forecast_hour": 5, "model_version": "v", "cams": [1], "grid": {"p": [1] * 999}}]}
    assert cloud.slim(fc)["nights"] == [{"date": "d", "forecast_hour": 5, "model_version": "v", "cams": [1]}]
