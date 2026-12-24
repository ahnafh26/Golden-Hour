"""Correctness tests: timing, lead selection, holdout isolation, coverage, missing data, calibration, publishing.

    C:/Users/ahnaf/golden-hour-data/.venv/Scripts/python -m pytest -q
"""
from __future__ import annotations

import base64
import json
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from golden_hour.sun import sunset_utc
from golden_hour.weather import features as F
from golden_hour.weather import gfs

UTC = timezone.utc
TORONTO = ZoneInfo("America/Toronto")


# ---------------------------------------------------------------- sunset timing / time zones

@pytest.mark.parametrize("d, expect_local", [(date(2026, 6, 21), "21:0"), (date(2026, 12, 21), "16:4")])
def test_toronto_sunset_local_time(d, expect_local):
    # published Toronto sunsets: ~21:03 EDT on the June solstice, ~16:43 EST on the December solstice
    local = sunset_utc(43.65, -79.38, d).astimezone(TORONTO).strftime("%H:%M")
    assert local.startswith(expect_local), local


def test_dst_change_keeps_utc_continuous():
    # Canadian DST starts 2026-03-08: the local clock jumps an hour, UTC sunset moves by ~1 minute a day
    before, after = sunset_utc(43.65, -79.38, date(2026, 3, 7)), sunset_utc(43.65, -79.38, date(2026, 3, 9))
    utc_minutes = lambda t: t.hour * 60 + t.minute  # noqa: E731
    assert abs(utc_minutes(after) - utc_minutes(before)) < 5
    jump = (after.astimezone(TORONTO).hour * 60 + after.astimezone(TORONTO).minute) - \
           (before.astimezone(TORONTO).hour * 60 + before.astimezone(TORONTO).minute)
    assert 55 <= jump <= 65


def test_sunset_later_to_the_west():
    d = date(2026, 9, 1)
    assert sunset_utc(48.4, -89.2, d) > sunset_utc(45.4, -75.7, d)   # Thunder Bay after Ottawa (UTC)


# ---------------------------------------------------------------- forecast hour weights

def _t(h, m=0):
    return datetime(2026, 12, 21, h, m, tzinfo=UTC)


def test_time_weights_interpolates_between_bracketing_hours():
    w, status = F.time_weights(_t(21, 45), [_t(21), _t(22), _t(23)])
    assert status == "interp"
    assert dict(w) == pytest.approx({_t(21): 0.25, _t(22): 0.75})


def test_time_weights_nearest_and_missing():
    w, status = F.time_weights(_t(23, 40), [_t(21), _t(22), _t(23)])
    assert status == "nearest" and w == [(_t(23), 1.0)]
    assert F.time_weights(_t(23, 40) + timedelta(hours=1), [_t(21), _t(22)]) == ([], "missing")


def test_time_weights_ignores_gaps_longer_than_an_hour():
    w, status = F.time_weights(_t(22, 30), [_t(21), _t(23, 59)])
    assert status != "interp"


def test_lead_selection_uses_actual_lead_hours():
    from golden_hour.predict import TRAIN_LEAD_HOURS
    pick = lambda fh: min(TRAIN_LEAD_HOURS, key=lambda L: abs(TRAIN_LEAD_HOURS[L] - fh))  # noqa: E731
    assert pick(9) == 0 and pick(21) == 0 and pick(23) == 1 and pick(45) == 1 and pick(70) == 2


def test_fhour_for():
    assert gfs.fhour_for(date(2026, 12, 21), 12, _t(22)) == 10


# ---------------------------------------------------------------- coverage edges / missing data

def _grid(val=50.0):
    lat = np.arange(54.0, 35.99, -0.25)
    lon = np.arange(-100.0, -65.99, 0.25)
    g = {k: np.full((len(lat), len(lon)), val, np.float32) for k in ("LCDC", "MCDC", "HCDC", "TCDC", "RH2", "PWAT")}
    g["lat"], g["lon"] = lat.astype(np.float32), lon.astype(np.float32)
    return g


def test_ood_fraction_zero_inside_and_positive_near_edge():
    d = date(2026, 6, 21)
    assert F.ray_features(_grid(), 44.0, -79.0, d)["ood_frac"] == 0
    # summer sunset is to the WNW: from just inside the western edge the ray leaves the crop
    assert F.ray_features(_grid(), 50.0, -99.0, d)["ood_frac"] > 0.5


def test_missing_smoke_is_unknown_not_clear(monkeypatch):
    from golden_hour.weather import smoke
    monkeypatch.setattr(smoke, "density_at", lambda *a, **k: None)
    f = F.smoke_features(44.0, -79.0, date(2026, 7, 1), 0)
    assert all(np.isnan(v) for v in f.values())


def test_local_ray_features_records_bookkeeping():
    d = date(2026, 12, 21)
    T = gfs.target_valid_time(d)
    grids = {T + timedelta(hours=o): _grid() for o in (-1, 0, 1)}
    f = F.local_ray_features(grids, 43.65, -79.38, d)
    assert f["time_status"] in ("interp", "nearest") and abs(f["valid_offset_min"]) < 90
    assert F.local_ray_features({}, 43.65, -79.38, d) is None


# ---------------------------------------------------------------- holdout isolation

@pytest.fixture
def fake_df():
    rng = np.random.default_rng(0)
    dates = pd.date_range("2022-01-01", "2025-06-30", freq="D").strftime("%Y-%m-%d")
    rows = []
    for d in dates:
        for site in ("a", "b", "c"):
            rows.append(dict(cam_id=site + "1", site=site, local_date=d, season="winter",
                             good=int(rng.random() < 0.25), rule_score=rng.random(), x=rng.random()))
    return pd.DataFrame(rows)


def test_rolling_never_trains_on_future_or_gap(monkeypatch, fake_df):
    from golden_hour.model import evaluate as E
    seen = []

    def spy(train, test, cols, class_weight=None):
        seen.append((train["local_date"].max(), test["local_date"].min()))
        return np.full(len(test), 0.25)
    monkeypatch.setattr(E, "fit_predict", spy)
    E.rolling(fake_df, ["x"], calibrate=True)
    assert seen
    for train_max, test_min in seen:
        assert (pd.Timestamp(test_min) - pd.Timestamp(train_max)).days > E.GAP_DAYS - 1


def test_site_holdouts_never_share_a_site(monkeypatch, fake_df):
    from golden_hour.model import evaluate as E
    seen = []

    def spy(train, test, cols, class_weight=None):
        seen.append((set(train["site"]), set(test["site"]), train["local_date"].max(), test["local_date"].min()))
        return np.full(len(test), 0.25)
    monkeypatch.setattr(E, "fit_predict", spy)
    E.leave_site_out(fake_df, ["x"])
    E.site_future(fake_df, ["x"])
    assert seen
    for tr_sites, te_sites, *_ in seen:
        assert not (tr_sites & te_sites)
    for tr_sites, te_sites, tr_max, te_min in seen[3:]:          # site_future folds are also in the future
        assert pd.Timestamp(te_min) - pd.Timestamp(tr_max) >= pd.Timedelta(days=E.GAP_DAYS - 1)


def test_reserved_exam_is_excluded(monkeypatch):
    from golden_hour.model import data
    monkeypatch.setattr(data, "reserved_exam", lambda: {("cam", "2025-01-02")})
    feats = pd.DataFrame({"cam_id": ["cam", "cam"], "local_date": ["2025-01-01", "2025-01-02"], "x": [1, 2]})
    labels = pd.DataFrame({"cam_id": ["cam", "cam"], "local_date": ["2025-01-01", "2025-01-02"],
                           "labeler": ["claude:x", "human:sheet"], "score": [0.8, 0.8], "good": [1, 1], "src_rank": [1, 0]})
    monkeypatch.setattr(data.pd, "read_csv", lambda *a, **k: feats)
    import golden_hour.model.train as T
    import golden_hour.label.coverage as C
    monkeypatch.setattr(T, "load_labels", lambda: labels)
    monkeypatch.setattr(C, "coverage_table", lambda: pd.DataFrame(
        {"cam_id": ["cam", "cam"], "local_date": ["2025-01-01", "2025-01-02"], "coverage": ["full", "full"]}))
    df = data.load_dataset(0)
    assert list(df["local_date"]) == ["2025-01-01"]


def test_missed_coverage_is_excluded(monkeypatch):
    from golden_hour.model import data
    import golden_hour.model.train as T
    import golden_hour.label.coverage as C
    monkeypatch.setattr(data, "reserved_exam", lambda: set())
    feats = pd.DataFrame({"cam_id": ["cam"] * 3, "local_date": ["2025-01-01", "2025-01-02", "2025-01-03"], "x": [1, 2, 3]})
    labels = feats[["cam_id", "local_date"]].assign(labeler="claude:x", score=0.8, good=1, src_rank=1)
    monkeypatch.setattr(data.pd, "read_csv", lambda *a, **k: feats)
    monkeypatch.setattr(T, "load_labels", lambda: labels)
    monkeypatch.setattr(C, "coverage_table", lambda: pd.DataFrame(
        {"cam_id": ["cam", "cam"], "local_date": ["2025-01-01", "2025-01-02"], "coverage": ["full", "missed"]}))
    assert list(data.load_dataset(0)["local_date"]) == ["2025-01-01"]   # missed and unknown coverage dropped


# ---------------------------------------------------------------- calibration isolation

def test_inner_oof_only_predicts_chunks_from_earlier_training(monkeypatch, fake_df):
    from golden_hour.model import evaluate as E
    seen = []

    def spy(train, test, cols, class_weight=None):
        seen.append((train["local_date"].max(), test["local_date"].min()))
        return np.full(len(test), 0.25)
    monkeypatch.setattr(E, "fit_predict", spy)
    p, y = E.inner_oof(fake_df, ["x"])
    assert len(p) == len(y) > 0
    for tr_max, te_min in seen:
        assert tr_max < te_min


def test_calibrator_is_monotone_and_bounded():
    from golden_hour.model.ensemble import Calibrator
    rng = np.random.default_rng(1)
    p = rng.random(2000)
    y = (rng.random(2000) < p * 0.6).astype(int)
    for kind in ("platt", "isotonic"):
        c = Calibrator(kind).fit(p, y)
        out = c.predict(np.linspace(0, 1, 50))
        assert np.all(np.diff(out) >= -1e-9) and out.min() >= 0 and out.max() <= 1


# ---------------------------------------------------------------- publishing

def _fc(cells_ok=True):
    g = {"lat0": 41.5, "lon0": -91.0, "step": 0.25, "nlat": 2, "nlon": 2, "p": [10, 20, -1, 30],
         "high_mid": [1, 2, 3, 4], "low_sun": [1, 2, 3, 4], "low_over": [1, 2, 3, 4], "smoke": [0, 0, -1, 0]}
    n_rays = 4 * 13 if cells_ok else 7
    raw = base64.b64encode(bytes(n_rays)).decode()
    g["rays"] = {"dist": list(range(13)), "L": raw, "M": raw, "H": raw}
    return {"generated": "2026-12-23T08:24+00:00", "issued": "2026-12-23T08:24+00:00", "run": "2026-12-23T00:00+00:00",
            "gfs_run": "2026-12-23 00Z", "nights": [{"date": "2026-12-23", "spots": [], "grid": g, "lead_hours": [20, 23]}]}


def test_publish_writes_matching_versions(tmp_path):
    from golden_hour import site
    site.publish(_fc(), docs=tmp_path)
    data, rays = json.loads((tmp_path / "data.json").read_text()), json.loads((tmp_path / "rays.json").read_text())
    assert data["version"] == rays["version"] and "2026-12-23" in rays["nights"]
    assert data["nights"][0]["lead_hours"] == [20, 23]


def test_publish_refuses_broken_forecast_and_keeps_old(tmp_path):
    from golden_hour import site
    site.publish(_fc(), docs=tmp_path)
    before = (tmp_path / "data.json").read_text()
    with pytest.raises(site.InvalidForecast):
        site.publish(_fc(cells_ok=False), docs=tmp_path)
    assert (tmp_path / "data.json").read_text() == before


# ---------------------------------------------------------------- versioning

def test_rubric_and_camera_versions_are_stable_hashes():
    from golden_hour.label.schema import RUBRIC_VERSION
    from golden_hour.versions import cameras_version
    assert RUBRIC_VERSION.startswith("rubric-") and len(RUBRIC_VERSION) == len("rubric-") + 8
    assert cameras_version() == cameras_version() and cameras_version().startswith("cams-")


def test_ai_labels_record_rubric_version(monkeypatch):
    from golden_hour.label import claude
    stored = {}

    class Con:
        def execute(self, sql, args):
            stored["json"] = json.loads(args[-1])
        def commit(self):
            pass
    monkeypatch.setattr(claude.db, "conn", lambda: Con())
    monkeypatch.setattr(claude, "example_nights", lambda: [("cam", "2025-01-01", "good")])
    claude._store("cam", "2025-01-02", "claude-haiku-5-5", {"usable": True, "tier": "good", "intensity": 3, "extent": 2,
                                                             "clarity": 3})
    assert stored["json"]["rubric_version"].startswith("rubric-") and stored["json"]["examples"] == ["cam/2025-01-01"]


def test_kappa_known_values():
    from golden_hour.label.agreement import cohen_kappa, weighted_kappa
    assert cohen_kappa([1, 1, 0, 0], [1, 1, 0, 0]) == 1.0
    assert abs(cohen_kappa([1, 0, 1, 0], [1, 1, 0, 0])) < 1e-9          # chance-level agreement
    assert weighted_kappa([0, 1, 2], [0, 1, 2]) == 1.0
    assert weighted_kappa([0, 0, 2, 2], [0, 1, 2, 1]) > weighted_kappa([0, 0, 2, 2], [2, 1, 0, 1])


def test_open_water_toward_sunset():
    from golden_hour.weather.water import water_fraction
    assert water_fraction(43.743, -81.72, date(2026, 6, 21)) > 0.9      # goderich looks west over lake huron
    assert water_fraction(45.42, -75.70, date(2026, 6, 21)) == 0.0      # ottawa: no big lake to the west


def test_run_step_retries_interrupted_child(monkeypatch):
    from golden_hour import publish as P
    codes = iter([P.INTERRUPTED, 0])
    monkeypatch.setattr(P.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": next(codes)})())
    assert P.run_step("py", ["-m", "x"]).returncode == 0


def test_hrrr_unavailable_means_explicit_fallback(monkeypatch):
    from golden_hour import predict as P
    monkeypatch.setattr(P, "latest_hrrr_cycle", lambda now, max_fh: None)
    grids, note = P.fetch_hrrr([_t(21, 40), _t(22, 10)], _t(15))
    assert grids == {} and note == "unavailable"
    assert P.latest_hrrr_cycle.__code__ is not None


def test_hrrr_samples_outside_crop_are_nan():
    from golden_hour.weather import hrrr
    if not hrrr.GRID_FILE.exists():
        pytest.skip("no hrrr grid downloaded")
    v = hrrr._sample(np.ones_like(hrrr.grid()["lat"]), [43.65, 56.0], [-79.38, -87.6])
    assert v[0] == 1 and np.isnan(v[1])     # toronto inside, fort severn outside -> NaN, not clamped


def test_report_regeneration_keeps_investigations(tmp_path, monkeypatch):
    from golden_hour.model import evaluate as E
    md = tmp_path / "evaluation.md"
    md.write_text("# old\n\n## investigations\n- a finding\n", encoding="utf-8")
    monkeypatch.setattr(E, "REPORT_MD", md)
    rep = {"generated": "x", "bootstrap": "b", "gap_days": 7, "leads": {"0": {"rows": 1, "rolling_origin": {
        "n": 1, "prevalence": 0.2, "sites": 1, "baselines": {"prevalence": {"n": 1}, "cloud_rule": {"n": 1}},
        "platt_none": {"n": 1, "reliability": [{"mean_p": 0.1, "observed": 0.1, "n": 5}]}}}}}
    E.write_markdown(rep)
    out = md.read_text(encoding="utf-8")
    assert "a finding" in out and "reliability" in out


def _try_lock_in_child(path):
    import subprocess
    from pathlib import Path
    import sys
    code = ("import sys; from golden_hour.joblock import pipeline_lock, Busy\n"
            "try:\n    with pipeline_lock(wait=False, path=sys.argv[1]): sys.exit(0)\n"
            "except Busy:\n    sys.exit(3)\n")
    return subprocess.run([sys.executable, "-c", code, str(path)], cwd=Path(__file__).resolve().parent.parent).returncode


def test_pipeline_lock_is_exclusive_and_released(tmp_path):
    from golden_hour.joblock import pipeline_lock
    p = tmp_path / "pipeline.lock"
    with pipeline_lock(wait=False, path=p):
        assert _try_lock_in_child(p) == 3       # a second job is refused while the first runs
    assert _try_lock_in_child(p) == 0           # and gets it once the first is done


def test_save_model_leaves_no_partial_file(tmp_path):
    from golden_hour.model.train import save_model
    import joblib
    out = tmp_path / "lead0.joblib"
    save_model({"a": 1}, out)
    assert joblib.load(out) == {"a": 1} and not list(tmp_path.glob("*.tmp"))
