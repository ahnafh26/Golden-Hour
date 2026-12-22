"""PhenoCam Network. Monthly image lists via /api/siteimagelist/<site>/<y>/<m>/.

Filenames carry local *standard* time (no DST): for Ontario that's UTC-5.
"""
from __future__ import annotations

import json
import re
import threading
import time
from datetime import datetime, timedelta, timezone

from .. import http
from ..config import DATA_DIR
from . import Frame

DENSE = False
UTC = timezone.utc
STD = timezone(timedelta(hours=-5))
_RX = re.compile(r"_(\d{4})_(\d{2})_(\d{2})_(\d{6})\.jpg$")
_CACHE_DIR = DATA_DIR / "cache" / "phenocam"
_lock = threading.Lock()


def _month(site: str, y: int, m: int) -> list[str]:
    f = _CACHE_DIR / f"{site}_{y}_{m:02d}.json"
    if f.exists():
        return json.loads(f.read_text())
    with _lock:
        r = http.get(f"https://phenocam.nau.edu/api/siteimagelist/{site}/{y}/{m:02d}/")
        time.sleep(1.0)  # API rate-limits bursts
    if r is None or not r.ok:
        raise RuntimeError(f"phenocam list failed {site} {y}-{m}")
    urls = r.json().get("imagelist", [])
    now = datetime.now(UTC)
    if (y, m) < (now.year, now.month):  # only cache complete months
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(urls))
    return urls


def list_frames(cam, start_utc: datetime, end_utc: datetime) -> list[Frame]:
    out = []
    months = {(start_utc.astimezone(STD).year, start_utc.astimezone(STD).month),
              (end_utc.astimezone(STD).year, end_utc.astimezone(STD).month)}
    for y, m in sorted(months):
        for u in _month(cam.phenosite, y, m):
            mm = _RX.search(u)
            if not mm:
                continue
            t = datetime.strptime("".join(mm.groups()), "%Y%m%d%H%M%S").replace(tzinfo=STD).astimezone(UTC)
            if start_utc <= t <= end_utc:
                out.append(Frame(t, u))
    return sorted(out, key=lambda f: f.utc)


def latest_frame(cam) -> Frame | None:
    return Frame(datetime.now(UTC), f"https://phenocam.nau.edu/data/latest/{cam.phenosite}.jpg")
