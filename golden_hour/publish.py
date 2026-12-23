"""Commit and push the refreshed site files (docs/, reports/) so GitHub Pages serves them."""
from __future__ import annotations

import logging
import subprocess
from datetime import date

from .config import REPO_DIR

log = logging.getLogger("publish")


def git(*a):
    return subprocess.run(["git", *a], cwd=REPO_DIR, capture_output=True, text=True)


def publish(message: str | None = None) -> bool:
    git("add", "docs", "reports")
    if git("diff", "--cached", "--quiet").returncode == 0:
        return False
    today = date.today()
    git("commit", "-m", message or f"forecast for {today:%b} {today.day}".lower())
    r = git("push")
    log.log(logging.INFO if r.returncode == 0 else logging.ERROR, "publish -> %s", r.stderr.strip()[-300:])
    return r.returncode == 0
