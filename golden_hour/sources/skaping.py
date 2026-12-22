"""Skaping panoramas (ski hills, Montreal). Archive timestamps are Europe/Paris.

The public player page embeds an API key (SkapingAPI.setConfig); the player
POSTs to /media/search with a datetime range.
"""
from __future__ import annotations

import re
import threading
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from .. import http
from . import Frame

DENSE = True
PARIS = ZoneInfo("Europe/Paris")
UTC = timezone.utc
SIZE = "large"  # 4768x720 panorama, ~600 KB

_keys: dict[str, str] = {}
_lock = threading.Lock()


def _key(player: str) -> str:
    with _lock:
        if player not in _keys:
            r = http.get(player)
            if r is None or not r.ok:
                raise RuntimeError(f"player page failed: {player}")
            m = re.search(r"SkapingAPI\.setConfig\('[^']+',\s*'([^']+)'\)", r.text)
            if not m:
                raise RuntimeError(f"no API key in player page: {player}")
            _keys[player] = m.group(1)
        return _keys[player]


def _search(cam, start_paris: datetime, end_paris: datetime) -> list[dict]:
    r = http.post("https://api.skaping.com/media/search", data={
        "api_key": _key(cam.player), "types": "image", "_n": 1440,
        "start": start_paris.strftime("%Y-%m-%d %H:%M:%S"),
        "end": end_paris.strftime("%Y-%m-%d %H:%M:%S"),
    })
    if r is None or not r.ok:
        raise RuntimeError(f"skaping search failed ({getattr(r, 'status_code', 'net')})")
    return r.json().get("medias") or []


def list_frames(cam, start_utc: datetime, end_utc: datetime) -> list[Frame]:
    medias = _search(cam, start_utc.astimezone(PARIS), end_utc.astimezone(PARIS))
    out = []
    for m in medias:
        t = datetime.strptime(m["date"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=PARIS).astimezone(UTC)
        url = (m.get("urls") or {}).get(SIZE) or m.get("src")
        if start_utc <= t <= end_utc and url:
            out.append(Frame(t, url))
    return sorted(out, key=lambda f: f.utc)


def latest_frame(cam) -> Frame | None:
    now = datetime.now(UTC)
    from datetime import timedelta
    frames = list_frames(cam, now - timedelta(minutes=30), now + timedelta(minutes=1))
    return frames[-1] if frames else None
