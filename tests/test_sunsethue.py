from golden_hour.sunsethue import _trained_day, pair, score


def _sh(fetched, cam, events):
    return {"fetched": fetched, "cams": {cam: {"data": [
        {"type": "sunset", "model_data": True, "quality": q, "time": t} for t, q in events]}}}


def _ours(issued, cam, nights):
    return {"issued": issued, "nights": [{"date": d, "model_version": "20261225-1156-L0",
                                          "cams": [{"cam_id": cam, "p_good": p}]} for d, p in nights]}


def test_pair_matches_close_forecasts_and_counts_lead_days():
    sh = _sh("2026-12-26T17:10:00+00:00", "c1",
             [("2026-12-26T21:46:00Z", 0.1), ("2026-12-27T21:47:00Z", 0.5), ("2026-12-29T21:47:00Z", 0.9)])
    ours = _ours("2026-12-26T17:05+00:00", "c1", [("2026-12-26", 0.2), ("2026-12-27", 0.4)])
    rows = pair([sh], [ours])
    assert [(r["date"], r["lead_day"], r["ours"], r["sunsethue"]) for r in rows] == [
        ("2026-12-26", 0, 0.2, 0.1), ("2026-12-27", 1, 0.4, 0.5)]   # no forecast of ours for the 29th


def test_pair_skips_forecasts_far_apart_and_keeps_first_fetch():
    ours = _ours("2026-12-26T12:00+00:00", "c1", [("2026-12-26", 0.2)])
    late = _sh("2026-12-26T17:00:00+00:00", "c1", [("2026-12-26T21:46:00Z", 0.1)])
    assert pair([late], [ours]) == []
    a = _sh("2026-12-26T12:30:00+00:00", "c1", [("2026-12-26T21:46:00Z", 0.1)])
    b = _sh("2026-12-26T13:00:00+00:00", "c1", [("2026-12-26T21:46:00Z", 0.7)])
    rows = pair([b, a], [ours])
    assert len(rows) == 1 and rows[0]["sunsethue"] == 0.1


def test_trained_day():
    assert _trained_day("20261225-1156-L0") == "2026-12-25"
    assert _trained_day("") == ""


def test_score_excludes_training_days_and_ranks_both():
    rows, labels = [], {}
    for i in range(12):
        d = f"2026-12-{10 + i:02d}"
        good = i % 2
        labels[("c1", d)] = good
        rows.append(dict(cam_id="c1", date=d, lead_day=0, ours=0.8 if good else 0.1,
                         sunsethue=0.5, model_version="20261212-0000-L0"))
    res = score(rows, labels, n_boot=200)
    assert res[0]["n"] == 9                       # the 10th-12th are on/before the training day
    assert res[0]["ours"] == 1.0 and res[0]["sunsethue"] == 0.5
    assert res[1]["n"] == 0 and res[1]["ours"] is None
