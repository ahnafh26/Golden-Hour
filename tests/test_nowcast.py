"""Satellite and HRDPS inputs: no peeking past the cutoff, right pixels, unknown stays unknown."""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pytest

from golden_hour import nowcast
from golden_hour.sun import sunset_utc
from golden_hour.weather import geometry, goes, hrdps

UTC = timezone.utc
D = date(2026, 12, 20)
BARRIE = (44.389, -79.690)


def _scan(start, delay_min=5):
    return {"key": "k", "start": start, "created": start + timedelta(minutes=delay_min)}


def test_goes_pixel_matches_noaa_worked_example():
    # GOES-R Product User Guide: 33.846162 N, 84.690932 W is x -0.024052, y 0.095340 rad
    r, c = goes.pixel(33.846162, -84.690932)
    assert (int(r), int(c)) == (round((goes.Y0 - 0.095340) / goes.STEP), round((-0.024052 - goes.X0) / goes.STEP))


def test_pick_never_uses_a_scan_published_after_the_cutoff():
    t = datetime(2026, 12, 20, 20, 40, tzinfo=UTC)
    scans = [_scan(t - timedelta(minutes=m)) for m in (0, 3, 7, 12, 17)]
    assert goes.pick(scans, t)["start"] == t - timedelta(minutes=12)   # 7 min old: created 2 min ago, inside the lag
    assert goes.pick([_scan(t - timedelta(minutes=45))], t) is None    # stale
    assert goes.pick([_scan(t - timedelta(minutes=20), 25)], t) is None   # scanned in time but published late


def test_cutoff_is_an_hour_or_more_before_sunset():
    t0, t1 = goes.cutoffs(*BARRIE, D)
    assert timedelta(minutes=60) <= sunset_utc(*BARRIE, D) - t0 < timedelta(minutes=70)
    assert t0 - t1 == timedelta(hours=1)


def test_satellite_moves_to_goes19_in_april_2025():
    assert "goes16" in goes.bucket(datetime(2025, 4, 1, tzinfo=UTC)) and "goes19" in goes.bucket(datetime(2025, 5, 1, tzinfo=UTC))


def _sky(v):
    return np.full((125, 500), v, np.int16)


def test_goes_features_clear_low_and_unknown():
    clear, low = goes.features(_sky(0), _sky(1500), *BARRIE, D), goes.features(_sky(1500), None, *BARRIE, D)
    assert clear["g_clear_path"] == 1 and clear["g_low_path"] == 0 and clear["g_low_path_d1h"] == -1
    assert low["g_low_0"] == 1 and low["g_canvas_0"] == 0 and math.isnan(low["g_low_path_d1h"])
    assert all(math.isnan(v) for v in goes.features(_sky(goes.NO_DATA), None, *BARRIE, D).values())
    assert set(clear) == set(goes.ALL_KEYS)


class _Model:
    def predict_proba(self, X):
        return np.column_stack([1 - X[:, 1], X[:, 1]])


def _tonight():
    pts = dict(lat=[BARRIE[0], 48.38], lon=[BARRIE[1], -89.25], X=np.array([[5.0], [5.0]]), p=np.array([0.3, 0.3]))
    return {"date": D.isoformat(), "features": ["T_0"], "groups": {"grid": pts}}


def test_nowcast_updates_only_places_whose_cutoff_has_passed(monkeypatch):
    now = goes.cutoffs(*BARRIE, D)[0] + timedelta(minutes=5)      # Thunder Bay's sunset is ~40 min later
    monkeypatch.setattr(goes, "scans_for", lambda ts: {t: _scan(t) for t in ts})
    monkeypatch.setattr(goes, "fetch", lambda s: "x")
    monkeypatch.setattr(goes, "load", lambda p: _sky(0))
    b = {"features": ["T_0", "g_clear_path"], "model": _Model(), "model_version": "v"}
    p = nowcast.update(_tonight(), b, now)["p"]["grid"]
    assert p[0] == 1.0 and p[1] == -1
    assert nowcast.update(_tonight(), b, now - timedelta(hours=2)) is None
    monkeypatch.setattr(goes, "fetch", lambda s: None)            # no usable scan: leave the forecast alone
    assert nowcast.update(_tonight(), b, now) is None
    with pytest.raises(ValueError):
        nowcast.update(_tonight(), {**b, "features": ["hr_L_0"]}, now)


def test_hrdps_agreement_levels_and_unknown():
    g = dict(T_0=50, T_near=50, T_mid=50, T_far=50)
    lev = lambda a, b: hrdps.agreement(hrdps.gap({"ca_cloud_0": a, "ca_cloud_path": b}, g))  # noqa: E731
    assert (lev(55, 55), lev(80, 60), lev(100, 0), lev(math.nan, 50)) == (0, 1, 2, -1)


def test_widest_gap():
    o = np.zeros(9, bool); o[1] = True; o[4:7] = True
    assert geometry.widest_gap(o) == (30.0, 10.0)
    assert geometry.widest_gap(np.zeros(9, bool)) == (0.0, 90.0)
