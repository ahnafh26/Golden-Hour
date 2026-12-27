"""NOAA GOES-East cloud-top heights: what the clouds are actually doing shortly before sunset.

The ABI cloud-top height product (ACHAC, ~10 km, every 5 minutes, ~0.3 MB) says for every pixel whether there
is cloud and how high its top is. Sampled along the sunward ray (and a fan around it) about an hour before
sunset it replaces "what the model thought this morning" with "what is there now".

Only scans that were already published at the cutoff are used (the creation time in the file name plus
PUBLISH_LAG), for training and live alike, so a backtest can't peek ahead.

Known limits: a satellite sees cloud *tops*, so low cloud under a high deck is invisible; heights are not
parallax-corrected (a 10 km high cloud sits up to ~15 km off, about one pixel); lookups are nearest-pixel.

    python -m golden_hour.weather.goes                     # backfill every labelled evening
"""
from __future__ import annotations

import argparse
import io
import logging
import math
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from .. import http
from ..config import DATA_DIR, WEATHER_DIR
from ..sun import destination, sunset_azimuth, sunset_utc

log = logging.getLogger("goes")
UTC = timezone.utc
PRODUCT = "ABI-L2-ACHAC"
GOES19_EAST = datetime(2025, 4, 7, 15, tzinfo=UTC)   # GOES-19 took over GOES-East from GOES-16
CUTOFF_MIN = 60                       # minutes before the local sunset the nowcast is issued for
LOOKBACK_MIN = 60                     # earlier scan used to see whether cloud is building or clearing
PUBLISH_LAG = timedelta(minutes=3)    # file created -> safely downloadable
MAX_AGE = timedelta(minutes=30)       # older than this at the cutoff = no usable scan
GOES_DIR = WEATHER_DIR / "goes"

# fixed-grid geometry shared by both satellites' CONUS sector (checked against every file)
X0, Y0, STEP = -0.10122, 0.1281, 0.00028
LON_ORIGIN, HEIGHT, R_EQ, R_POL = -75.0, 35786023.0, 6378137.0, 6356752.31414
ROWS = slice(0, 125)                  # north edge (~52N) down to ~36N: Ontario, the cameras and their sun rays
NO_DATA, CLEAR = -1, 0                # stored values; anything > 0 is a cloud-top height in metres
NAME = re.compile(r"_s(\d{13})\d_e\d{14}_c(\d{13})\d\.nc$")


# ---------------------------------------------------------------- scans

def bucket(t: datetime) -> str:
    return f"https://noaa-goes{'19' if t >= GOES19_EAST else '16'}.s3.amazonaws.com"


def _stamp(s: str) -> datetime:
    return datetime.strptime(s, "%Y%j%H%M%S").replace(tzinfo=UTC)


def parse_key(key: str) -> dict | None:
    m = NAME.search(key)
    return {"key": key, "start": _stamp(m[1]), "created": _stamp(m[2])} if m else None


def list_hour(hour: datetime) -> list[dict]:
    """Every scan started in this UTC hour. Raises on a network failure so 'no scans' always means that."""
    r = http.get(f"{bucket(hour)}/?list-type=2&prefix={PRODUCT}/{hour:%Y/%j/%H}/", timeout=30)
    if r is None or not r.ok:
        raise ConnectionError(f"GOES listing failed for {hour:%Y-%m-%d %H}Z")
    return [s for s in map(parse_key, re.findall(r"<Key>([^<]+)</Key>", r.text)) if s]


def pick(scans: list[dict], cutoff: datetime) -> dict | None:
    """Newest scan that was already published at the cutoff and isn't stale."""
    ok = [s for s in scans if s["created"] + PUBLISH_LAG <= cutoff and cutoff - s["start"] <= MAX_AGE]
    return max(ok, key=lambda s: s["start"]) if ok else None


def cache_path(start: datetime) -> Path:
    return GOES_DIR / f"{start:%Y}" / f"{start:%Y%m%d_%H%M}.npz"


def decode(blob: bytes) -> np.ndarray:
    """int16 grid: NO_DATA, CLEAR or cloud-top height (m)."""
    import h5py
    with h5py.File(io.BytesIO(blob), "r") as f:
        x, y = f["x"], f["y"]
        origin = (x[0] * x.attrs["scale_factor"][0] + x.attrs["add_offset"][0],
                  y[0] * y.attrs["scale_factor"][0] + y.attrs["add_offset"][0],
                  f["goes_imager_projection"].attrs["longitude_of_projection_origin"][0])
        if f["HT"].shape != (300, 500) or not np.allclose(origin, (X0, Y0, LON_ORIGIN), atol=1e-5):
            raise ValueError(f"unexpected GOES grid {f['HT'].shape} {origin}")
        raw, q = f["HT"][ROWS], f["DQF"][ROWS]
        scale, fill = f["HT"].attrs["scale_factor"][0], f["HT"].attrs["_FillValue"][0]
    out = np.full(raw.shape, NO_DATA, np.int16)
    out[(raw == fill) & (q == 3)] = CLEAR            # no retrieval because there is no cloud
    has = (raw != fill) & (q != 255)
    out[has] = np.clip(raw[has] * scale, 1, 30000).astype(np.int16)
    return out


def fetch(scan: dict) -> Path | None:
    out = cache_path(scan["start"])
    if out.exists():
        return out
    r = http.get(f"{bucket(scan['start'])}/{scan['key']}", timeout=60)
    if r is None or not r.ok:
        return None
    try:
        h = decode(r.content)
    except (OSError, ValueError, KeyError) as e:
        log.warning("bad GOES file %s: %r", scan["key"], e)
        return None
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(f".{os.getpid()}.tmp")
    with open(tmp, "wb") as f:
        np.savez_compressed(f, h=h, created=scan["created"].isoformat())
    os.replace(tmp, out)
    return out


@lru_cache(maxsize=64)
def load(path: Path) -> np.ndarray:
    return np.load(path)["h"]


# ---------------------------------------------------------------- geometry + features

def pixel(lat, lon) -> tuple[np.ndarray, np.ndarray]:
    """Fixed-grid row/column for lat/lon (GOES-R product user guide, sweep axis x)."""
    lat, lon = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float) - LON_ORIGIN)
    e2 = 1 - (R_POL / R_EQ) ** 2
    phi = np.arctan((R_POL / R_EQ) ** 2 * np.tan(lat))
    rc = R_POL / np.sqrt(1 - e2 * np.cos(phi) ** 2)
    sx = HEIGHT + R_EQ - rc * np.cos(phi) * np.cos(lon)
    sy = -rc * np.cos(phi) * np.sin(lon)
    sz = rc * np.sin(phi)
    x, y = np.arcsin(-sy / np.sqrt(sx ** 2 + sy ** 2 + sz ** 2)), np.arctan(sz / sx)
    return np.rint((Y0 - y) / STEP).astype(int), np.rint((x - X0) / STEP).astype(int)


def sample(h: np.ndarray, lat, lon) -> np.ndarray:
    """Cloud-top height in metres (0 = clear, NaN = outside the image or no data)."""
    r, c = pixel(lat, lon)
    ok = (r >= 0) & (r < h.shape[0]) & (c >= 0) & (c < h.shape[1])
    out = np.full(np.shape(r), np.nan)
    out[ok] = h[r[ok], c[ok]]
    out[out < 0] = np.nan
    return out


LOW_M, HIGH_M = 3000, 6000
KM = np.arange(0, 501, 20, dtype=float)
FAN = np.array([-20.0, -10.0, 0.0, 10.0, 20.0])
TREND = ("g_low_0", "g_low_path", "g_cloud_0", "g_canvas_0", "g_clear_path")


@lru_cache(maxsize=4096)
def _fan_points(lat: float, lon: float, d: date) -> tuple[np.ndarray, np.ndarray]:
    az = sunset_azimuth(lat, d)
    p = np.array([[destination(lat, lon, az + a, k) for k in KM] for a in FAN])
    return p[..., 0], p[..., 1]


def _mean(a: np.ndarray) -> float:
    return float(np.nanmean(a)) if np.isfinite(a).sum() >= max(1, a.size // 2) else math.nan


def _snapshot(h: np.ndarray, lat: float, lon: float, d: date) -> dict:
    v = sample(h, *_fan_points(lat, lon, d))
    seen = np.isfinite(v)
    as_share = lambda m: np.where(seen, m, np.nan).astype(float)  # noqa: E731
    low, cloud, clear = as_share((v > 0) & (v < LOW_M)), as_share(v > 0), as_share(v == 0)
    canvas, high = as_share(v >= LOW_M), as_share(v >= HIGH_M)
    band = lambda a, lo, hi: a[:, (KM >= lo) & (KM <= hi)]  # noqa: E731
    mid = len(FAN) // 2
    path = band(clear, 100, 400)
    first = np.where(clear[mid] == 1)[0]
    ray_clear = np.array([_mean(r) for r in path])
    return {
        "g_low_0": _mean(band(low, 0, 60)), "g_low_near": _mean(band(low, 60, 160)), "g_low_path": _mean(band(low, 100, 400)),
        "g_cloud_0": _mean(band(cloud, 0, 60)), "g_canvas_0": _mean(band(canvas, 0, 100)), "g_canvas_near": _mean(band(canvas, 100, 200)),
        "g_high_0": _mean(band(high, 0, 100)), "g_high_path": _mean(band(high, 100, 400)), "g_clear_path": _mean(path),
        "g_clear_ray": float(ray_clear[mid]), "g_gap_rays": float((ray_clear >= 0.5).mean()) if np.isfinite(ray_clear).all() else math.nan,
        "g_first_clear_km": (float(KM[first[0]]) if len(first) else 600.0) if np.isfinite(clear[mid]).mean() > .5 else math.nan,
        "g_top_0": _mean(np.where(band(v, 0, 100) > 0, band(v, 0, 100), 0.0)) if np.isfinite(band(v, 0, 100)).all() else math.nan,
    }


KEYS = ["g_low_0", "g_low_near", "g_low_path", "g_cloud_0", "g_canvas_0", "g_canvas_near", "g_high_0", "g_high_path",
        "g_clear_path", "g_clear_ray", "g_gap_rays", "g_first_clear_km", "g_top_0"]
ALL_KEYS = KEYS + [f"{k}_d1h" for k in TREND]


def features(now: np.ndarray | None, earlier: np.ndarray | None, lat: float, lon: float, d: date) -> dict:
    """Satellite features at the cutoff plus their change over the previous hour; NaN when unknown."""
    a = _snapshot(now, lat, lon, d) if now is not None else dict.fromkeys(KEYS, math.nan)
    b = _snapshot(earlier, lat, lon, d) if earlier is not None else dict.fromkeys(KEYS, math.nan)
    return {**a, **{f"{k}_d1h": a[k] - b[k] for k in TREND}}


# ---------------------------------------------------------------- backfill

def cutoffs(lat: float, lon: float, d: date) -> tuple[datetime, datetime]:
    """(cutoff, cutoff - LOOKBACK), floored to 10 minutes so nearby cameras share scans."""
    t = sunset_utc(lat, lon, d) - timedelta(minutes=CUTOFF_MIN)
    t = t.replace(minute=t.minute // 10 * 10, second=0, microsecond=0)
    return t, t - timedelta(minutes=LOOKBACK_MIN)


def scans_for(ts: list[datetime]) -> dict[datetime, dict | None]:
    hours = {(t - timedelta(minutes=m)).replace(minute=0, second=0, microsecond=0) for t in ts for m in (0, 30)}
    found = [s for h in sorted(hours) for s in list_hour(h)]
    return {t: pick(found, t) for t in ts}


def _day(job) -> list[dict]:
    d, cams = job
    want = {c: cutoffs(la, lo, d) for c, la, lo in cams}
    try:
        scans = scans_for(sorted({t for pair in want.values() for t in pair}))
    except ConnectionError as e:
        log.warning("%s", e)
        return []
    paths = {t: fetch(s) if s else None for t, s in scans.items()}
    rows = []
    for c, la, lo in cams:
        if any(scans[t] and not paths[t] for t in want[c]):
            continue   # a scan exists but the download failed: leave it out so the next run tries again
        h0, h1 = (np.load(paths[t])["h"] if paths[t] else None for t in want[c])
        rows.append({"cam_id": c, "local_date": d.isoformat(), "g_scan": scans[want[c][0]]["start"].isoformat() if paths[want[c][0]] else "",
                     **features(h0, h1, la, lo, d)})
    return rows


def features_file() -> Path:
    return DATA_DIR / "features_goes.csv"


def build(base: pd.DataFrame, workers: int = 24) -> pd.DataFrame:
    """Satellite features for each camera-evening in base; evenings already done are kept."""
    from ..cameras import load_cameras
    cams = {c.id: c for c in load_cameras()}
    old = pd.read_csv(features_file(), keep_default_na=True) if features_file().exists() else pd.DataFrame(columns=["cam_id", "local_date"])
    have = set(zip(old.cam_id, old.local_date))
    todo: dict[str, list] = {}
    for c, ds in sorted(set(zip(base.cam_id, base.local_date)) - have):
        if c in cams:
            todo.setdefault(ds, []).append((c, cams[c].lat, cams[c].lon))
    log.info("%d evenings on %d dates to fetch", sum(map(len, todo.values())), len(todo))
    rows: list[dict] = []

    def save():
        out = pd.concat([old, pd.DataFrame(rows)], ignore_index=True) if rows else old
        tmp = features_file().with_suffix(".tmp")
        out.sort_values(["local_date", "cam_id"]).to_csv(tmp, index=False)
        os.replace(tmp, features_file())
        return out

    with ThreadPoolExecutor(workers) as ex:
        for i, r in enumerate(ex.map(_day, [(date.fromisoformat(k), v) for k, v in sorted(todo.items(), reverse=True)]), 1):
            rows += r
            if i % 200 == 0:
                log.info("  %d/%d dates", i, len(todo)); save()
    return save()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2021-03-23")
    ap.add_argument("--workers", type=int, default=24)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    base = pd.read_csv(DATA_DIR / "features_lead0.csv", usecols=["cam_id", "local_date"])
    out = build(base[base.local_date >= a.start], a.workers)
    log.info("%d rows, %.1f%% with a usable scan", len(out), 100 * out["g_cloud_0"].notna().mean())


if __name__ == "__main__":
    main()
