"""Cameras that only expose a current JPEG (no archive)."""
from __future__ import annotations

from datetime import datetime, timezone

from . import Frame

DENSE = True


def list_frames(cam, start_utc, end_utc):
    return []  # no archive


def latest_frame(cam) -> Frame | None:
    return Frame(datetime.now(timezone.utc), cam.live_url)
