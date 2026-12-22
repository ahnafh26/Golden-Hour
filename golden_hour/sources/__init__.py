"""Archive / live adapters.

Every adapter exposes:
    list_frames(cam, start_utc, end_utc) -> list[Frame]   # archived frames in a UTC window
    latest_frame(cam) -> Frame | None                      # live, if supported
and a ``DENSE`` flag: True when frames are <= ~10 min apart (keep the whole
window), False when sparse (keep frames nearest sunset).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Frame:
    utc: datetime
    url: str


def adapter(source: str):
    from . import direct_jpg, glerl, phenocam, skaping
    return {"skaping": skaping, "glerl": glerl, "phenocam": phenocam, "direct_jpg": direct_jpg}[source]
