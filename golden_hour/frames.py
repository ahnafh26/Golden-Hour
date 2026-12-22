"""Shared logic: which frames to keep for a sunset, and saving them."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

from . import db, http
from .config import FRAMES_DIR
from .sources import Frame
from .sun import sunset_azimuth, sunset_utc

DENSE_WINDOW = (-20, 30)    # minutes around sunset for 10-minute cameras
SPARSE_WINDOW = (-45, 45)   # hourly cameras: take whatever falls near sunset


def window(cam, local_date: date, dense: bool):
    ss = sunset_utc(cam.lat, cam.lon, local_date)
    lo, hi = DENSE_WINDOW if dense else SPARSE_WINDOW
    return ss, ss + timedelta(minutes=lo), ss + timedelta(minutes=hi)


def frame_path(cam_id: str, local_date: date, t: datetime) -> Path:
    return FRAMES_DIR / cam_id / local_date.isoformat() / f"{t.strftime('%H%M%S')}Z.jpg"


def save_frame(cam, local_date: date, sunset: datetime, fr: Frame, origin: str,
               content: bytes | None = None) -> bool:
    p = frame_path(cam.id, local_date, fr.utc)
    if p.exists():
        return True
    if content is None:
        content = http.get_image(fr.url)
    if content is None:
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)
    db.conn().execute(
        "INSERT OR REPLACE INTO frames VALUES (?,?,?,?,?,?,?,?)",
        (cam.id, local_date.isoformat(), fr.utc.isoformat(), (fr.utc - sunset).total_seconds() / 60,
         str(p), fr.url, len(content), origin))
    db.conn().commit()
    return True


def mark_night(cam, local_date: date, status: str, n: int, error: str | None = None):
    ss = sunset_utc(cam.lat, cam.lon, local_date)
    db.conn().execute(
        "INSERT OR REPLACE INTO nights (cam_id, local_date, sunset_utc, azimuth, status, n_frames, error)"
        " VALUES (?,?,?,?,?,?,?)",
        (cam.id, local_date.isoformat(), ss.isoformat(), sunset_azimuth(cam.lat, local_date), status, n, error))
    db.conn().commit()
