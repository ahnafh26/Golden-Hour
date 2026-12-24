"""One pipeline job at a time.

The daily job and the forecast refresh both run predict and commit to git, and the refresh reads the model
files the daily job rewrites. After the machine sleeps through their start times, Windows starts both at
once on wake. They take this lock: the daily job waits for a running refresh, a refresh skips while the daily
job runs (the daily job publishes a fresh forecast at the end anyway).

The OS releases the lock when the process exits, so a crashed job never leaves it stuck.
"""
from __future__ import annotations

import contextlib
import sys
import time

from .config import DATA_DIR

LOCK_FILE = DATA_DIR / "pipeline.lock"


class Busy(RuntimeError):
    pass


def _try_lock(f) -> bool:
    f.seek(0)
    try:
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _unlock(f):
    f.seek(0)
    if sys.platform == "win32":
        import msvcrt
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(f.fileno(), fcntl.LOCK_UN)


@contextlib.contextmanager
def pipeline_lock(wait: bool = True, timeout: float = 3 * 3600, poll: float = 30, path=LOCK_FILE):
    f = open(path, "a+")
    start = time.monotonic()
    try:
        while not _try_lock(f):
            if not wait or time.monotonic() - start > timeout:
                raise Busy(f"another pipeline job holds {path}")
            time.sleep(poll)
        try:
            yield
        finally:
            _unlock(f)
    finally:
        f.close()
