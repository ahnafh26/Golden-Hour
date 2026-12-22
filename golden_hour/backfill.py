"""Download historical frames around every sunset in each camera's archive.

Resumable: finished nights are recorded in the index and skipped next run.

    python -m golden_hour.backfill                 # all archive cameras
    python -m golden_hour.backfill --cams blue_village,ottawa_f14w --since 2024-01-01
"""
from __future__ import annotations

import argparse
import logging
import shutil
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from . import db
from .cameras import load_cameras
from .config import DATA_DIR
from .frames import mark_night, save_frame, window
from .sources import adapter

log = logging.getLogger("backfill")
MIN_FREE_GB = 15
# GFS forecasts are only easily available from 2015 (NCAR) / 2021 (AWS); older frames can't be paired.
EARLIEST = date(2015, 1, 15)
_stop = threading.Event()


def disk_ok() -> bool:
    free = shutil.disk_usage(DATA_DIR).free / 1e9
    if free < MIN_FREE_GB:
        log.error("only %.1f GB free - stopping backfill", free)
        _stop.set()
        return False
    return True


def do_night(cam, d: date, mod, pool: ThreadPoolExecutor) -> str:
    ss, lo, hi = window(cam, d, mod.DENSE)
    frames = mod.list_frames(cam, lo, hi)
    if not mod.DENSE and len(frames) > 3:  # keep the 3 nearest sunset
        frames = sorted(sorted(frames, key=lambda f: abs(f.utc - ss))[:3], key=lambda f: f.utc)
    if not frames:
        mark_night(cam, d, "empty", 0)
        return "empty"
    ok = sum(pool.map(lambda f: save_frame(cam, d, ss, f, "archive"), frames))
    mark_night(cam, d, "done" if ok else "error", ok, None if ok else "downloads failed")
    return "done" if ok else "error"


def run_source(source: str, tasks: list, delay: float):
    mod = adapter(source)
    counts = defaultdict(int)
    with ThreadPoolExecutor(4) as pool:
        for i, (cam, d) in enumerate(tasks):
            if _stop.is_set() or (i % 50 == 0 and not disk_ok()):
                break
            try:
                res = do_night(cam, d, mod, pool)
            except Exception as e:  # noqa: BLE001 - keep going, retry next run
                res = "error"
                log.warning("%s %s failed: %r", cam.id, d, e)
                try:
                    mark_night(cam, d, "error", 0, repr(e)[:300])
                except Exception:  # noqa: BLE001 - e.g. DB locked; night stays pending and is retried
                    pass
            counts[res] += 1
            if i % 100 == 0:
                log.info("%s: %d/%d nights (%s) - last %s %s", source, i, len(tasks), dict(counts), cam.id, d)
            time.sleep(delay)
    log.info("%s finished: %s", source, dict(counts))


def build_tasks(cams, since: date | None, until: date, retry_errors: bool):
    by_source = defaultdict(list)
    for cam in cams:
        if not cam.archive_start:
            continue
        status = db.night_status(cam.id)
        start = max(cam.archive_start, since or EARLIEST, EARLIEST)
        end = min(cam.archive_end or until, until)
        d = end
        while d >= start:
            st = status.get(d.isoformat())
            if st is None or (retry_errors and st == "error"):
                by_source[cam.source].append((cam, d))
            d -= timedelta(days=1)
    for src in by_source:  # newest first; same date across cams adjacent (shares GLERL day pages)
        by_source[src].sort(key=lambda t: (t[1], t[0].id), reverse=True)
    return by_source


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cams", help="comma-separated camera ids")
    ap.add_argument("--since", type=date.fromisoformat)
    ap.add_argument("--until", type=date.fromisoformat, default=date.today() - timedelta(days=1))
    ap.add_argument("--retry-errors", action="store_true")
    ap.add_argument("--limit", type=int, help="max nights per source (testing)")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(DATA_DIR / "backfill.log")])
    cams = load_cameras()
    if args.cams:
        want = set(args.cams.split(","))
        cams = [c for c in cams if c.id in want]
    tasks = build_tasks(cams, args.since, args.until, args.retry_errors)
    delays = {"skaping": 0.3, "glerl": 0.5, "phenocam": 0.2}
    threads = []
    for src, t in tasks.items():
        if args.limit:
            t = t[: args.limit]
        log.info("%s: %d nights queued", src, len(t))
        th = threading.Thread(target=run_source, args=(src, t, delays.get(src, 0.5)), name=src)
        th.start()
        threads.append(th)
    for th in threads:
        th.join()


if __name__ == "__main__":
    from .keepawake import keep_awake
    with keep_awake():  # the main thread waits on the workers, so it holds the no-sleep request
        main()
