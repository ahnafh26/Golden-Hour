"""Forecast sunset quality at Ontario spots for tonight and the next two evenings.

Uses the newest GFS cycle available on AWS, the sun-ray features, and the model
trained for the matching lead time (0 = same day, 1 = tomorrow, 2 = day after).

    python -m golden_hour.predict              # prints a table, writes forecast/<date>.json + latest.html
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import logging
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import joblib
import numpy as np

from . import http, nowcast
from .cameras import load_cameras
from .config import DATA_DIR
from .sun import sunset_utc
from .weather import gfs
from .weather import smoke
from .weather.sector import sector_cols
from .weather import hrdps, hrrr
from .weather.water import water_fraction
from .weather.features import (DISTANCES, FEATURE_VERSION, local_ray_features, ray_profile, smoke_features,
                               time_weights)

log = logging.getLogger("predict")
LOCAL = ZoneInfo("America/Toronto")
UTC = timezone.utc
OUT_DIR = DATA_DIR / "forecast"
OUT_DIR.mkdir(exist_ok=True)

SPOTS = [  # (name, lat, lon) - places with an open view to the west/southwest/northwest
    ("Toronto - Humber Bay Park", 43.622, -79.477), ("Burlington Pier", 43.321, -79.799),
    ("Niagara-on-the-Lake", 43.258, -79.071), ("Port Stanley", 42.662, -81.214),
    ("Windsor Riverfront", 42.320, -83.040), ("Sarnia - Point Edward", 43.000, -82.410),
    ("Grand Bend", 43.313, -81.759), ("Goderich", 43.743, -81.720), ("Kincardine", 44.177, -81.638),
    ("Sauble Beach", 44.633, -81.270), ("Tobermory", 45.255, -81.665), ("Wasaga Beach", 44.520, -80.015),
    ("Blue Mountain / Collingwood", 44.502, -80.313), ("Barrie waterfront", 44.389, -79.690),
    ("Parry Sound", 45.343, -80.035), ("Killbear Park", 45.356, -80.212), ("Algonquin (Hwy 60)", 45.553, -78.601),
    ("London", 42.983, -81.250), ("Kingston waterfront", 44.229, -76.481), ("Ottawa - Britannia Beach", 45.364, -75.799),
    ("Sudbury - Ramsey Lake", 46.477, -80.968), ("Sault Ste. Marie", 46.512, -84.335),
    ("Thunder Bay - Marina Park", 48.434, -89.218), ("Manitoulin - Gore Bay", 45.915, -82.466),
]


# every 0.25 deg over southern + northwestern Ontario, so the site can answer "what about where I am".
# stops at -91 so the 700 km sun ray still lands inside the GFS crop.
GRID = dict(lat0=41.5, lon0=-91.0, step=0.25, nlat=37, nlon=69)
# ~5 km points over populated southern Ontario (Windsor - Ottawa - Muskoka), only when the HRRR 3 km near field
# is in use - that's the only input with detail finer than the 25 km grid, so a finer grid elsewhere would
# just repeat the same numbers
FINE_GRID = dict(lat0=42.0, lon0=-83.2, step=0.05, nlat=73, nlon=155)


OOD_MAX = 0.05            # refuse a point if more than this share of its ray falls outside the weather crop
TRAIN_LEAD_HOURS = {0: 10, 1: 34, 2: 58}   # forecast hours the per-lead models were trained on (12Z runs)
# how much the sky differs across rays at -20/0/+20 deg (low cloud toward sun + high/mid canvas ranges).
# Quartile edges from training evenings; on held-out evenings AUC fell 0.73 -> 0.68 from the lowest to the
# highest quartile and Brier rose 0.159 -> 0.169, so it feeds the page's confidence indicator.
SPREAD_EDGES = [9.0, 20.9, 37.1]


def _load(path) -> dict:
    z = np.load(path)
    return {k: z[k].astype(np.float32) for k in z.files}


def fetch_grids(run_date: date, run_hour: int, sunsets: list[datetime]) -> dict:
    """Every hourly valid time needed to bracket these sunsets, from one (already published) run."""
    lo = min(sunsets).replace(minute=0, second=0, microsecond=0)
    hi = max(sunsets).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    grids, t = {}, lo
    while t <= hi:
        fh = gfs.fhour_for(run_date, run_hour, t)
        if 0 <= fh <= 120:
            path = gfs.fetch(run_date, run_hour, fh)
            if path is not None:
                grids[t] = _load(path)
            else:
                log.warning("missing GFS %s %02dZ f%03d", run_date, run_hour, fh)
        t += timedelta(hours=1)
    return grids


def local_profile(grids: dict, lat: float, lon: float, d: date) -> dict | None:
    weights, _ = time_weights(sunset_utc(lat, lon, d), list(grids))
    if not weights:
        return None
    parts = [ray_profile(grids[t], lat, lon, d) for t, _ in weights]
    return {k: sum(pp[k] * w for pp, (_, w) in zip(parts, weights)) for k in parts[0]}


def _keep(keep: dict | None, name: str, pts, rows, p, features):
    """Remember tonight's model inputs so nowcast.py can add the satellite without redoing the forecast."""
    if keep is not None:
        X = np.array([[np.nan] * len(features) if f is None else [f[c] for c in features] for f in rows], dtype=np.float32)
        keep[name] = dict(lat=[float(a) for a, _ in pts], lon=[float(b) for _, b in pts], X=X, p=np.asarray(p, float))


def grid_forecast(grids: dict, bundle, d: date, lead_days: int, hgrids: dict | None = None,
                  ca_grids: dict | None = None, keep: dict | None = None) -> tuple[dict, dict]:
    """Chance + main reasons for every grid point at that point's own sunset. -1 marks a point we can't
    forecast (no bracketing forecast hour, or its sunward ray leaves the weather crop)."""
    g = GRID
    lats = g["lat0"] + g["step"] * np.arange(g["nlat"])
    lons = g["lon0"] + g["step"] * np.arange(g["nlon"])
    rows, prof = [], {"L": [], "M": [], "H": []}
    stats = {"time_interp": 0, "time_nearest": 0, "no_forecast_hour": 0, "out_of_domain": 0}
    zeros = np.zeros(len(DISTANCES))
    for lat in lats:
        for lon in lons:
            f = local_ray_features(grids, float(lat), float(lon), d)
            if f is None:
                stats["no_forecast_hour"] += 1
            elif f["ood_frac"] > OOD_MAX:
                stats["out_of_domain"] += 1
                f = None
            else:
                stats["time_" + f["time_status"]] += 1
                f.update(smoke_features(float(lat), float(lon), d, lead_days))
                f["water_50km"] = water_fraction(float(lat), float(lon), d)
                if hgrids:
                    f.update(hrrr.local_near_features(hgrids, float(lat), float(lon), d))
                sc = sector_cols(grids, float(lat), float(lon), d)
                if ca_grids:
                    f["ca_q"] = hrdps.agreement(hrdps.gap(hrdps.features(ca_grids, float(lat), float(lon), d), f))
                f["sector_spread"] = (sc["sec_range_low_horizon_mean"] + sc["sec_range_canvas_100"]) if sc else np.nan
            rows.append(f)
            pr = local_profile(grids, float(lat), float(lon), d) if f is not None else None
            for k in prof:
                prof[k].append(pr[k] if pr is not None else zeros)
    ok = [i for i, f in enumerate(rows) if f is not None]
    p = np.full(len(rows), -1.0)
    if ok:
        X = np.array([[rows[i][c] for c in bundle["features"]] for i in ok], dtype=float)
        p[ok] = bundle["model"].predict_proba(X)[:, 1]
    col = lambda k: [int(round(f[k])) if f is not None and np.isfinite(f[k]) else -1 for f in rows]  # noqa: E731
    # cloud along the sun ray, point-major then distance, packed as base64 bytes (0-100) to keep it small
    pack = lambda a: base64.b64encode(np.clip(np.round(np.array(a)), 0, 100).astype(np.uint8).tobytes()).decode()  # noqa: E731
    rays = {"dist": [int(x) for x in DISTANCES], **{k: pack(v) for k, v in prof.items()}}
    out = dict(**g, p=[int(round(x * 100)) if x >= 0 else -1 for x in p], high_mid=col("canvas_100"),
               low_sun=col("low_horizon_mean"), low_over=col("low_overhead"), smoke=col("smoke_near"),
               water=[int(round(100 * f["water_50km"])) if f is not None else -1 for f in rows],
               **({"ca_q": [f["ca_q"] if f is not None else -1 for f in rows]} if ca_grids else {}),
               spread_q=[int(np.searchsorted(SPREAD_EDGES, f["sector_spread"])) if f is not None and np.isfinite(f.get("sector_spread", np.nan)) else -1
                         for f in rows], rays=rays)
    _keep(keep, "grid", [(a, b) for a in lats for b in lons], rows, p, bundle["features"])
    return out, stats


def fine_forecast(grids: dict, hgrids: dict, bundle, d: date, lead_days: int, keep: dict | None = None) -> dict:
    """Chance + reasons on FINE_GRID (no cloud profiles or sector spread - the page takes those from the
    25 km cell). -1 marks points that can't be forecast."""
    g = FINE_GRID
    rows = []
    for i in range(g["nlat"]):
        for j in range(g["nlon"]):
            lat, lon = g["lat0"] + g["step"] * i, g["lon0"] + g["step"] * j
            f = local_ray_features(grids, lat, lon, d)
            if f is None or f["ood_frac"] > OOD_MAX:
                rows.append(None)
                continue
            f.update(smoke_features(lat, lon, d, lead_days))
            f["water_50km"] = water_fraction(lat, lon, d)
            f.update(hrrr.local_near_features(hgrids, lat, lon, d))
            rows.append(f)
    ok = [k for k, f in enumerate(rows) if f is not None]
    p = np.full(len(rows), -1.0)
    if ok:
        X = np.array([[rows[k][c] for c in bundle["features"]] for k in ok], dtype=float)
        p[ok] = bundle["model"].predict_proba(X)[:, 1]
    col = lambda k: [int(round(f[k])) if f is not None and np.isfinite(f[k]) else -1 for f in rows]  # noqa: E731
    _keep(keep, "fine", [(g["lat0"] + g["step"] * i, g["lon0"] + g["step"] * j) for i in range(g["nlat"]) for j in range(g["nlon"])],
          rows, p, bundle["features"])
    return dict(**g, p=[int(round(x * 100)) if x >= 0 else -1 for x in p], high_mid=col("canvas_100"),
                low_sun=col("low_horizon_mean"), low_over=col("low_overhead"), smoke=col("smoke_near"),
                water=[int(round(100 * f["water_50km"])) if f is not None else -1 for f in rows],
                hr_low_near=col("hr_L_near"), hr_canvas=col("hr_canvas_100"))


def latest_cycle(now: datetime) -> tuple[date, int] | None:
    """Most recent GFS cycle whose files are published (~4-5 h after cycle time)."""
    t = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    for back in range(0, 30):
        c = t - timedelta(hours=back)
        if c.hour % 6:
            continue
        url = gfs._url(c.date(), c.hour, 72)
        r = http.request("HEAD", url + ".idx")
        if r is not None and r.ok:
            return c.date(), c.hour
    return None


def latest_hrrr_cycle(now: datetime, max_fh: int) -> tuple[date, int] | None:
    """Newest 00/06/12/18Z HRRR run already published that reaches max_fh (those runs go out 48 h)."""
    if max_fh > 48:
        return None
    t = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    for back in range(0, 30):
        c = t - timedelta(hours=back)
        if c.hour % 6:
            continue
        r = http.request("HEAD", hrrr.url(c.date(), c.hour, 48) + ".idx")
        if r is not None and r.ok:
            return c.date(), c.hour
    return None


def fetch_hrrr(sunsets: list[datetime], now: datetime) -> tuple[dict, str]:
    """{valid_time: cropped hrrr grid} bracketing these sunsets, plus a note for the forecast metadata."""
    lo = min(sunsets).replace(minute=0, second=0, microsecond=0)
    hi = max(sunsets).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    cyc = latest_hrrr_cycle(now, 48)
    if cyc is None:
        return {}, "unavailable"
    run_date, run_hour = cyc
    run_dt = datetime(run_date.year, run_date.month, run_date.day, run_hour, tzinfo=UTC)
    grids, t = {}, lo
    while t <= hi:
        fh = int(round((t - run_dt).total_seconds() / 3600))
        if not 0 <= fh <= 48:
            return {}, f"run {run_date} {run_hour:02d}Z doesn't reach this evening"
        p = hrrr.fetch(run_date, run_hour, fh)
        if p is None:
            return {}, f"run {run_date} {run_hour:02d}Z f{fh:02d} missing"
        z = np.load(p)
        grids[t] = {k: z[k] for k in z.files}
        t += timedelta(hours=1)
    return grids, f"NOAA HRRR 3 km, run {run_date} {run_hour:02d}Z"


def load_model(lead: int, gfs_only: bool = False):
    if gfs_only and (DATA_DIR / "models" / f"lead{lead}_gfs.joblib").exists():
        return joblib.load(DATA_DIR / "models" / f"lead{lead}_gfs.joblib")
    p = DATA_DIR / "models" / f"lead{lead}.joblib"
    if not p.exists():
        for alt in (0, 1, 2):  # fall back to any trained model
            q = DATA_DIR / "models" / f"lead{alt}.joblib"
            if q.exists():
                return joblib.load(q)
        return None
    return joblib.load(p)


def forecast(days: int = 3) -> dict:
    now = datetime.now(UTC)
    cyc = latest_cycle(now)   # newest run whose files are already published, so nothing from the future
    if cyc is None:
        raise RuntimeError("no GFS cycle found")
    run_date, run_hour = cyc
    run_dt = datetime(run_date.year, run_date.month, run_date.day, run_hour, tzinfo=UTC)
    today = now.astimezone(LOCAL).date()
    out = {"generated": now.isoformat(timespec="minutes"), "gfs_run": f"{run_date} {run_hour:02d}Z",
           "issued": now.isoformat(timespec="minutes"), "run": run_dt.isoformat(timespec="minutes"),
           "source": "NOAA GFS 0.25 deg (~25 km)", "feature_version": FEATURE_VERSION, "nights": []}
    g = GRID
    pts = [(g["lat0"] + g["step"] * i, g["lon0"] + g["step"] * j) for i in range(g["nlat"]) for j in range(g["nlon"])]
    for k in range(days):
        d = today + timedelta(days=k)
        lead_days = max(0, (d - today).days)
        everyone = pts + [(la, lo) for _, la, lo in SPOTS] + [(c.lat, c.lon) for c in load_cameras()]
        sunsets = [sunset_utc(la, lo, d) for la, lo in everyone]
        if max(sunsets) < now - timedelta(minutes=30):
            continue  # every sunset tonight has passed
        grids = fetch_grids(run_date, run_hour, sunsets)
        if not grids:
            log.warning("no GFS hours for %s from run %s %02dZ", d, run_date, run_hour)
            continue
        fhs = sorted(gfs.fhour_for(run_date, run_hour, t) for t in grids)
        mid_fh = (fhs[0] + fhs[-1]) / 2
        lead = min(TRAIN_LEAD_HOURS, key=lambda L: abs(TRAIN_LEAD_HOURS[L] - mid_fh))
        hg, hrrr_note = ({}, "not used beyond 48 h") if lead == 2 else fetch_hrrr(sunsets, now)
        use_hr = bool(hg)
        bundle = load_model(lead, gfs_only=(lead != 2 and not use_hr))
        if lead != 2 and not use_hr:
            hrrr_note += " - using the gfs-only fallback model"
        smoke_day = d - timedelta(days=1 + lead_days)
        smoke_ok = smoke.density_at(smoke_day, [45.0], [-79.0]) is not None

        def feats(lat, lon):
            f = local_ray_features(grids, lat, lon, d)
            if f is None or f["ood_frac"] > OOD_MAX:
                return None
            f.update(smoke_features(lat, lon, d, lead_days))
            f["water_50km"] = water_fraction(lat, lon, d)
            if use_hr:
                f.update(hrrr.local_near_features(hg, lat, lon, d))
            return f

        def prob(f):
            if bundle is None or f is None:
                return None
            return float(bundle["model"].predict_proba(np.array([[f[c] for c in bundle["features"]]]))[0, 1])

        keep = {} if k == 0 and bundle is not None else None   # tonight only, for the last-hour satellite update
        spots, spot_f = [], []
        for name, lat, lon in SPOTS:
            f = feats(lat, lon)
            pr = prob(f)
            spot_f.append((f, pr))
            ss = sunset_utc(lat, lon, d).astimezone(LOCAL)
            spots.append(dict(name=name, lat=lat, lon=lon, sunset_local=ss.strftime("%H:%M"),
                              p_good=None if pr is None else round(pr, 3),
                              rule_score=None if f is None else round(f["rule_score"], 3),
                              high_mid_cloud=None if f is None else round(f["canvas_100"]),
                              low_cloud_horizon=None if f is None else round(f["low_horizon_mean"]),
                              low_cloud_overhead=None if f is None else round(f["low_overhead"])))
        spots.sort(key=lambda s: -(s["p_good"] if s["p_good"] is not None else -1))
        if keep is not None:
            _keep(keep, "spots", [(a, b) for _, a, b in SPOTS], [f for f, _ in spot_f],
                  [-1 if q is None else q for _, q in spot_f], bundle["features"])
            keep["spots"]["names"] = [s[0] for s in SPOTS]
        cam_f = []
        cams = []  # the webcams themselves, so the forecast can be checked against what they saw
        for cam in load_cameras():
            if bundle is None or not (cam.live or cam.archive):
                continue
            f = feats(cam.lat, cam.lon)
            pr = prob(f)
            if pr is not None:
                cam_f.append((cam, f, pr))
                cams.append(dict(cam_id=cam.id, p_good=round(pr, 3), rule_score=round(f["rule_score"], 3),
                                 lead_hours=round(gfs.fhour_for(run_date, run_hour, sunset_utc(cam.lat, cam.lon, d)), 1)))
        night = {"date": str(d), "forecast_hour": round(mid_fh), "model_lead": lead,
                 "lead_hours": [fhs[0], fhs[-1]], "train_lead_hours": TRAIN_LEAD_HOURS[lead],
                 "valid_times": [t.isoformat(timespec="minutes") for t in sorted(grids)],
                 "model_version": bundle.get("model_version") if bundle else None,
                 "smoke": f"NOAA HMS analysis {smoke_day}" if smoke_ok else "missing (shown as unknown)",
                 "hrrr": hrrr_note,
                 "spots": spots, "cams": cams}
        if bundle is not None:
            # canada's model as a second opinion, tonight only (that's what reports/hrdps_test.json tested)
            ca, night["hrdps"] = hrdps.latest(now, sunsets) if k == 0 else ({}, "tonight only")
            night["grid"], night["coverage"] = grid_forecast(grids, bundle, d, lead_days, hg if use_hr else None, ca, keep)
            if use_hr:
                night["fine"] = fine_forecast(grids, hg, bundle, d, lead_days, keep)
        if keep is not None:
            _keep(keep, "cams", [(c.lat, c.lon) for c, _, _ in cam_f], [f for _, f, _ in cam_f], [q for _, _, q in cam_f], bundle["features"])
            keep["cams"]["names"] = [c.id for c, _, _ in cam_f]
            nowcast.save_tonight(str(d), bundle["features"], keep)
        out["nights"].append(night)
    return out


def render_html(fc: dict) -> str:
    def color(p):
        if p is None:
            return "#666"
        return "#b33" if p >= 0.6 else "#d80" if p >= 0.45 else "#556"
    parts = [f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
             f"<title>Golden Hour forecast</title><body style='font-family:system-ui;background:#111;color:#eee;margin:16px'>"
             f"<h1>Golden Hour - Ontario sunset forecast</h1><p>GFS run {fc['gfs_run']} - generated {fc['generated']} UTC</p>"]
    for n in fc["nights"]:
        parts.append(f"<h2>{n['date']}</h2><table style='border-collapse:collapse'>"
                     "<tr><th align=left>Spot</th><th>Sunset</th><th>Chance of a good sunset</th>"
                     "<th>High/mid cloud</th><th>Low cloud toward sun</th><th>Low cloud overhead</th></tr>")
        for s in n["spots"]:
            p = s["p_good"]
            parts.append(f"<tr><td>{html.escape(s['name'])}</td><td>{s['sunset_local']}</td>"
                         f"<td style='background:{color(p)};text-align:center'>{'' if p is None else f'{p:.0%}'}</td>"
                         f"<td align=center>{s['high_mid_cloud']}%</td><td align=center>{s['low_cloud_horizon']}%</td>"
                         f"<td align=center>{s['low_cloud_overhead']}%</td></tr>")
        parts.append("</table>")
    return "".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=3)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    fc = forecast(a.days)
    stamp = datetime.now(LOCAL).strftime("%Y-%m-%d_%H%M")
    (OUT_DIR / f"{stamp}.json").write_text(json.dumps(fc, indent=1))
    (OUT_DIR / "latest.html").write_text(render_html(fc), encoding="utf-8")
    for n in fc["nights"]:
        print(f"\n{n['date']}  (GFS {fc['gfs_run']} f{n['forecast_hour']:03d}, model lead {n['model_lead']})")
        for s in n["spots"][:10]:
            p = "  - " if s["p_good"] is None else f"{s['p_good']:4.0%}"
            print(f"  {p}  {s['name']:<32} sunset {s['sunset_local']}  hi/mid {s['high_mid_cloud']:>3}%  "
                  f"low->sun {s['low_cloud_horizon']:>3}%")
    print(f"\nHTML: {OUT_DIR / 'latest.html'}")


if __name__ == "__main__":
    main()
