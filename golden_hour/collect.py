"""Collect live frames around tonight's sunset.

Designed to be run every few minutes by a scheduler (see scripts/install_task.ps1).
Outside every camera's sunset window it exits immediately without network calls.

    python -m golden_hour.collect --once          # one pass (what the scheduler runs)
    python -m golden_hour.collect --loop          # keep running, pass every 3 minutes
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .cameras import load_cameras
from .config import DATA_DIR
from .frames import save_frame
from .sources import Frame, adapter
from .sun import sunset_utc
from . import http

log = logging.getLogger("collect")
LOCAL = ZoneInfo("America/Toronto")
UTC = timezone.utc
LIVE_WINDOW = (-30, 40)
STATE = DATA_DIR / "collect_state.json"


def _state() -> dict:
    try:
        return json.loads(STATE.read_text())
    except Exception:  # noqa: BLE001
        return {}


def pass_once(now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    local_date = now.astimezone(LOCAL).date()
    state = _state()
    saved = 0
    for cam in load_cameras():
        if not cam.live:
            continue
        ss = sunset_utc(cam.lat, cam.lon, local_date)
        if not (ss + timedelta(minutes=LIVE_WINDOW[0]) <= now <= ss + timedelta(minutes=LIVE_WINDOW[1])):
            continue
        try:
            fr = adapter(cam.source).latest_frame(cam)
            if fr is None:
                continue
            content = http.get_image(fr.url)
            if content is None:
                log.warning("%s: no image", cam.id)
                continue
            digest = hashlib.sha1(content).hexdigest()
            if state.get(cam.id) == digest:  # camera hasn't refreshed yet
                continue
            if cam.source == "direct_jpg":
                fr = Frame(now.replace(microsecond=0), fr.url)
            if save_frame(cam, local_date, ss, fr, "live", content=content):
                state[cam.id] = digest
                saved += 1
        except Exception as e:  # noqa: BLE001
            log.warning("%s: %r", cam.id, e)
    STATE.write_text(json.dumps(state))
    if saved:
        log.info("saved %d live frames", saved)
    return saved


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--once", action="store_true")
    g.add_argument("--loop", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(DATA_DIR / "collect.log"), logging.StreamHandler()])
    if args.loop:
        while True:
            pass_once()
            time.sleep(180)
    else:
        pass_once()


if __name__ == "__main__":
    main()
