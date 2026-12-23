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

from . import http
from .cameras import load_cameras
from .config import DATA_DIR
from .sun import sunset_utc
from .weather import gfs
from .weather.features import DISTANCES, TREND_HOURS, ray_features, ray_profile, smoke_features, trend_features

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


def grid_forecast(grid, bundle, d: date, lead_days: int) -> dict:
    """Chance of a good sunset + the main reasons, for every grid point. Values are ints to keep the json small."""
    g = GRID
    lats = g["lat0"] + g["step"] * np.arange(g["nlat"])
    lons = g["lon0"] + g["step"] * np.arange(g["nlon"])
    rows, prof = [], {"L": [], "M": [], "H": []}
    for lat in lats:
        for lon in lons:
            f = ray_features(grid, float(lat), float(lon), d)
            f.update(smoke_features(float(lat), float(lon), d, lead_days))
            rows.append(f)
            for k, v in ray_profile(grid, float(lat), float(lon), d).items():
                prof[k].append(v)
    X = np.array([[f[c] for c in bundle["features"]] for f in rows], dtype=float)
    p = bundle["model"].predict_proba(X)[:, 1]
    col = lambda k: [int(round(f[k])) if np.isfinite(f[k]) else -1 for f in rows]  # noqa: E731
    # cloud along the sun ray, point-major then distance, packed as base64 bytes (0-100) to keep it small
    pack = lambda a: base64.b64encode(np.clip(np.round(np.array(a)), 0, 100).astype(np.uint8).tobytes()).decode()  # noqa: E731
    rays = {"dist": [int(x) for x in DISTANCES], **{k: pack(v) for k, v in prof.items()}}
    return dict(**g, p=[int(round(x * 100)) for x in p], high_mid=col("canvas_100"),
                low_sun=col("low_horizon_mean"), low_over=col("low_overhead"), smoke=col("smoke_near"), rays=rays)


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


def load_model(lead: int):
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
    cyc = latest_cycle(now)
    if cyc is None:
        raise RuntimeError("no GFS cycle found")
    run_date, run_hour = cyc
    today = now.astimezone(LOCAL).date()
    out = {"generated": now.isoformat(timespec="minutes"), "gfs_run": f"{run_date} {run_hour:02d}Z", "nights": []}
    for k in range(days):
        d = today + timedelta(days=k)
        valid = gfs.target_valid_time(d)
        if valid < now - timedelta(hours=1):
            continue  # tonight's sunset already passed
        fh = gfs.fhour_for(run_date, run_hour, valid)
        if fh < 0 or fh > 120:
            continue
        p = gfs.fetch(run_date, run_hour, fh)
        if p is None:
            log.warning("could not fetch GFS %s %02dZ f%03d", run_date, run_hour, fh)
            continue
        z = np.load(p)
        grid = {kk: z[kk].astype(np.float32) for kk in z.files}
        p3 = gfs.fetch(run_date, run_hour, fh + TREND_HOURS) if fh + TREND_HOURS >= 0 else None
        grid3 = None
        if p3 is not None:
            z3 = np.load(p3)
            grid3 = {kk: z3[kk].astype(np.float32) for kk in z3.files}

        def feats(lat, lon):
            f = ray_features(grid, lat, lon, d)
            f.update(trend_features(f, ray_features(grid3, lat, lon, d) if grid3 is not None else None))
            f.update(smoke_features(lat, lon, d, max(0, (d - today).days)))
            return f
        lead = int(np.clip(round((fh - 10) / 24), 0, 2))
        bundle = load_model(lead)
        spots = []
        for name, lat, lon in SPOTS:
            f = feats(lat, lon)
            prob = float(bundle["model"].predict_proba(np.array([[f[c] for c in bundle["features"]]]))[0, 1]) \
                if bundle else None
            ss = sunset_utc(lat, lon, d).astimezone(LOCAL)
            spots.append(dict(name=name, lat=lat, lon=lon, sunset_local=ss.strftime("%H:%M"),
                              p_good=None if prob is None else round(prob, 3), rule_score=round(f["rule_score"], 3),
                              high_mid_cloud=round(f["canvas_100"]), low_cloud_horizon=round(f["low_horizon_mean"]),
                              low_cloud_overhead=round(f["low_overhead"])))
        spots.sort(key=lambda s: -(s["p_good"] if s["p_good"] is not None else s["rule_score"]))
        cams = []  # the webcams themselves, so the forecast can be checked against what they saw
        for cam in load_cameras():
            if bundle is None or not (cam.live or cam.archive):
                continue
            f = feats(cam.lat, cam.lon)
            prob = float(bundle["model"].predict_proba(np.array([[f[c] for c in bundle["features"]]]))[0, 1])
            cams.append(dict(cam_id=cam.id, p_good=round(prob, 3), rule_score=round(f["rule_score"], 3)))
        night = {"date": str(d), "forecast_hour": fh, "model_lead": lead, "spots": spots, "cams": cams}
        if bundle is not None:
            night["grid"] = grid_forecast(grid, bundle, d, max(0, (d - today).days))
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
