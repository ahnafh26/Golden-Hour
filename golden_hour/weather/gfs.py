"""Download NOAA GFS 0.25 deg forecast fields from the AWS open-data bucket.

Only the needed GRIB messages are fetched (HTTP byte ranges via the .idx sidecar)
and cropped to a Great Lakes / Quebec box, then cached as .npz:

    weather/gfs/<run_date>_<HH>z_f<FFF>.npz   arrays: LCDC MCDC HCDC TCDC RH2 PWAT, lat, lon

GFS v16 (2021-03-22 onward) carries instantaneous low/mid/high cloud layers;
earlier runs don't, so the archive starts there.

    python -m golden_hour.weather.gfs --start 2021-03-23 --end 2026-12-21 --lead-days 0
"""
from __future__ import annotations

import argparse
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from .. import http
from ..config import WEATHER_DIR

log = logging.getLogger("gfs")
_ECCODES_LOCK = threading.Lock()
BUCKET = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
FIRST_DATE = date(2021, 3, 23)
GFS_DIR = WEATHER_DIR / "gfs"
GFS_DIR.mkdir(parents=True, exist_ok=True)

# (name, idx variable, idx level) - instantaneous fields only
FIELDS = [
    ("LCDC", "LCDC", "low cloud layer"),
    ("MCDC", "MCDC", "middle cloud layer"),
    ("HCDC", "HCDC", "high cloud layer"),
    ("TCDC", "TCDC", "entire atmosphere"),
    ("RH2", "RH", "2 m above ground"),
    ("PWAT", "PWAT", "entire atmosphere (considered as a single layer)"),
]
# Crop box covering all cameras plus 700 km toward the west
LAT_MAX, LAT_MIN = 54.0, 36.0
LON_MIN, LON_MAX = -100.0, -66.0
RES = 0.25


def _url(run: date, hour: int, fhour: int) -> str:
    sub = "atmos/" if run >= date(2021, 3, 22) else ""
    return f"{BUCKET}/gfs.{run:%Y%m%d}/{hour:02d}/{sub}gfs.t{hour:02d}z.pgrb2.0p25.f{fhour:03d}"


def cache_path(run: date, hour: int, fhour: int) -> Path:
    return GFS_DIR / f"{run:%Y%m%d}_{hour:02d}z_f{fhour:03d}.npz"


def _ranges(idx_text: str, fhour: int) -> dict[str, tuple[int, int | None]]:
    lines = [l.split(":") for l in idx_text.strip().splitlines()]
    want = {(v, lev): name for name, v, lev in FIELDS}
    fc = f"{fhour} hour fcst" if fhour else "anl"
    out = {}
    for i, parts in enumerate(lines):
        if len(parts) < 6:
            continue
        key = (parts[3], parts[4])
        if key in want and parts[5] == fc:
            start = int(parts[1])
            end = int(lines[i + 1][1]) - 1 if i + 1 < len(lines) else None
            out[want[key]] = (start, end)
    return out


def _decode(grib: bytes) -> np.ndarray:
    import eccodes
    if not (grib[:4] == b"GRIB" and grib[-4:] == b"7777"):
        raise ValueError("truncated GRIB message")
    with _ECCODES_LOCK:  # ecCodes is not thread-safe
        gid = eccodes.codes_new_from_message(grib)
        try:
            ni, nj = eccodes.codes_get(gid, "Ni"), eccodes.codes_get(gid, "Nj")
            vals = eccodes.codes_get_values(gid).reshape(nj, ni)
        finally:
            eccodes.codes_release(gid)
    # global 0.25 grid: lat 90 -> -90, lon 0 -> 359.75
    r0, r1 = int((90 - LAT_MAX) / RES), int((90 - LAT_MIN) / RES) + 1
    c0, c1 = int((LON_MIN % 360) / RES), int((LON_MAX % 360) / RES) + 1
    return vals[r0:r1, c0:c1].astype(np.float32)


def fetch(run: date, hour: int, fhour: int) -> Path | None:
    out = cache_path(run, hour, fhour)
    if out.exists():
        return out
    url = _url(run, hour, fhour)
    r = http.get(url + ".idx")
    if r is None or not r.ok:
        log.warning("no index %s (%s)", url, getattr(r, "status_code", "net"))
        return None
    rng = _ranges(r.text, fhour)
    missing = [n for n, *_ in FIELDS if n not in rng]
    if missing:
        log.warning("%s missing fields %s", url, missing)
        return None
    arrays = {}
    for name, (a, b) in rng.items():
        hdr = {"Range": f"bytes={a}-{'' if b is None else b}"}
        for _attempt in range(3):
            g = http.get(url, headers=hdr, timeout=90)
            if g is None or g.status_code not in (200, 206):
                continue
            try:
                arrays[name] = _decode(g.content).astype(np.float16)
                break
            except ValueError:
                continue
        if name not in arrays:
            log.warning("fetch/decode failed %s %s", url, name)
            return None
    lat = np.arange(LAT_MAX, LAT_MIN - 1e-6, -RES)[: arrays["LCDC"].shape[0]]
    lon = np.arange(LON_MIN, LON_MAX + 1e-6, RES)[: arrays["LCDC"].shape[1]]
    np.savez_compressed(out, lat=lat, lon=lon, **arrays)
    return out


def fhour_for(run_date: date, run_hour: int, valid: datetime) -> int:
    run_dt = datetime(run_date.year, run_date.month, run_date.day, run_hour, tzinfo=timezone.utc)
    return int(round((valid - run_dt).total_seconds() / 3600))


def target_valid_time(local_date: date) -> datetime:
    """Representative sunset time (UTC) across the camera network for a date, rounded to the hour."""
    from ..sun import sunset_utc
    t = sunset_utc(45.5, -79.0, local_date)  # middle of the network
    return (t + timedelta(minutes=30)).replace(minute=0, second=0, microsecond=0)


def plan(local_date: date, lead_days: int, run_hour: int = 12, offset_hours: int = 0):
    """offset_hours < 0 gives the same run a few hours before sunset (for cloud trend features)."""
    run = local_date - timedelta(days=lead_days)
    return run, run_hour, fhour_for(run, run_hour, target_valid_time(local_date)) + offset_hours


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=date.fromisoformat, default=FIRST_DATE)
    ap.add_argument("--end", type=date.fromisoformat, default=date.today() - timedelta(days=1))
    ap.add_argument("--lead-days", type=int, default=0, help="0 = 12Z run same day (~10 h ahead), 1 = ~34 h, 2 = ~58 h")
    ap.add_argument("--offset-hours", type=int, default=0, help="e.g. -3 for 3 h before sunset")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(WEATHER_DIR.parent / "weather.log")])
    days = []
    d = a.end
    while d >= max(a.start, FIRST_DATE):
        days.append(d)
        d -= timedelta(days=1)
    jobs = [plan(d, a.lead_days, offset_hours=a.offset_hours) for d in days]
    jobs = [j for j in jobs if not cache_path(*j).exists()]
    log.info("lead %d: %d forecast files to fetch", a.lead_days, len(jobs))
    ok = 0
    with ThreadPoolExecutor(a.workers) as ex:
        for i, res in enumerate(ex.map(lambda j: fetch(*j), jobs)):
            ok += res is not None
            if i % 100 == 0:
                log.info("  %d/%d (ok %d)", i, len(jobs), ok)
    log.info("done: %d/%d ok", ok, len(jobs))


if __name__ == "__main__":
    main()
