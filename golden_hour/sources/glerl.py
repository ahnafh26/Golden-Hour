"""NOAA GLERL ReCON lighthouse cameras.

Archive: one HTML page per station per UTC day listing every view's JPEGs
(webcam<view>_<YYYYMMDD>_<HHMM>.jpg, UTC). Capture minute varies, so we parse.
"""
from __future__ import annotations

import re
import threading
from collections import OrderedDict
from datetime import datetime, timedelta, timezone

from .. import http
from . import Frame

DENSE = False
UTC = timezone.utc
BASE = "https://www.glerl.noaa.gov"
_RX = re.compile(r'href="(/res/recon/data/[^"]+/webcam(\d+)_(\d{8})_(\d{4})\.jpg)"')

_cache: OrderedDict = OrderedDict()
_lock = threading.Lock()


def _day_page(code: str, day) -> str:
    k = (code, day)
    with _lock:
        if k in _cache:
            _cache.move_to_end(k)
            return _cache[k]
    r = http.get(f"{BASE}/res/recon/browsewebcam-{code}.php",
                 params={"year": day.year, "month": day.month, "day": day.day})
    if r is None or not r.ok:
        raise RuntimeError(f"glerl page failed {code} {day}")
    with _lock:
        _cache[k] = r.text
        while len(_cache) > 64:
            _cache.popitem(last=False)
    return r.text


def list_frames(cam, start_utc: datetime, end_utc: datetime) -> list[Frame]:
    days = {start_utc.date(), end_utc.date()}
    out = set()
    for day in sorted(days):
        ymd = day.strftime("%Y%m%d")
        for path, view, d, hm in _RX.findall(_day_page(cam.code, day)):
            if int(view) != int(cam.view) or d != ymd:  # pages can show a nearby date when empty
                continue
            t = datetime.strptime(d + hm, "%Y%m%d%H%M").replace(tzinfo=UTC)
            if start_utc <= t <= end_utc:
                out.add(Frame(t, BASE + path))
    return sorted(out, key=lambda f: f.utc)


def latest_frame(cam) -> Frame | None:
    url = cam.extra.get("live_url")
    if not url:
        now = datetime.now(UTC)
        fr = list_frames(cam, now - timedelta(hours=2), now)
        return fr[-1] if fr else None
    r = http.request("HEAD", url)
    t = datetime.now(UTC)
    if r is not None and r.headers.get("Last-Modified"):
        from email.utils import parsedate_to_datetime
        t = parsedate_to_datetime(r.headers["Last-Modified"]).astimezone(UTC)
    return Frame(t, url)
