"""SQLite index of downloaded frames and processed nights."""
from __future__ import annotations

import sqlite3
import threading

from .config import INDEX_DB

SCHEMA = """
CREATE TABLE IF NOT EXISTS nights (
    cam_id TEXT, local_date TEXT, sunset_utc TEXT, azimuth REAL,
    status TEXT,            -- done | empty | error
    n_frames INTEGER, error TEXT, updated TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (cam_id, local_date)
);
CREATE TABLE IF NOT EXISTS frames (
    cam_id TEXT, local_date TEXT, utc TEXT, offset_min REAL,
    path TEXT, url TEXT, bytes INTEGER, origin TEXT,
    PRIMARY KEY (cam_id, utc)
);
CREATE TABLE IF NOT EXISTS frame_quality (
    cam_id TEXT, utc TEXT, usable INTEGER, reason TEXT,
    brightness REAL, saturation REAL, colorfulness REAL, warm_frac REAL, metrics TEXT,
    PRIMARY KEY (cam_id, utc)
);
CREATE TABLE IF NOT EXISTS labels (
    cam_id TEXT, local_date TEXT, labeler TEXT,   -- 'human:<name>' or 'claude:<model>'
    usable INTEGER, score REAL, json TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (cam_id, local_date, labeler)
);
CREATE INDEX IF NOT EXISTS frames_night ON frames(cam_id, local_date);
"""

_local = threading.local()


def conn() -> sqlite3.Connection:
    c = getattr(_local, "c", None)
    if c is None:
        c = sqlite3.connect(INDEX_DB, timeout=60)
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
        cols = {r[1] for r in c.execute("PRAGMA table_info(frame_quality)")}
        if "metrics" not in cols:
            c.execute("ALTER TABLE frame_quality ADD COLUMN metrics TEXT")
        c.row_factory = sqlite3.Row
        _local.c = c
    return c


def night_status(cam_id: str) -> dict[str, str]:
    rows = conn().execute("SELECT local_date, status FROM nights WHERE cam_id=?", (cam_id,))
    return {r["local_date"]: r["status"] for r in rows}
