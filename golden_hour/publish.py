"""Publish forecast files to cloud storage or the GitHub Pages checkout."""
from __future__ import annotations

import logging
import os
import subprocess
from datetime import date

from .config import REPO_DIR

log = logging.getLogger("publish")


INTERRUPTED = 0xC000013A   # Windows STATUS_CONTROL_C_EXIT: the child's console was closed / the machine was suspending
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def run_step(py: str, step: list[str], retries: int = 1) -> subprocess.CompletedProcess:
    """Run one pipeline step without a console window; retry if Windows interrupted it (e.g. waking from sleep)."""
    for attempt in range(retries + 1):
        r = subprocess.run([py, *step], cwd=REPO_DIR, capture_output=True, text=True, creationflags=NO_WINDOW)
        if r.returncode != INTERRUPTED:
            return r
        log.warning("%s interrupted (attempt %d), retrying", " ".join(step), attempt + 1)
    return r


def git(*a):
    return subprocess.run(["git", *a], cwd=REPO_DIR, capture_output=True, text=True)


def publish(message: str | None = None) -> bool:
    if bucket := os.environ.get("GOLDEN_HOUR_PUBLISH_BUCKET"):
        names = ("nowcast.json",) if message == "satellite update" else ("rays.json", "data.json")
        for name in names:
            subprocess.run(
                ["gcloud", "storage", "cp", "--cache-control=no-cache",
                 str(REPO_DIR / "docs" / name), f"gs://{bucket}/{name}"],
                check=True,
            )
        return True

    git("add", "docs", "reports")
    if git("diff", "--cached", "--quiet").returncode == 0:
        return False
    today = date.today()
    git("commit", "-m", message or f"forecast for {today:%b} {today.day}".lower())
    r = git("push")
    log.log(logging.INFO if r.returncode == 0 else logging.ERROR, "publish -> %s", r.stderr.strip()[-300:])
    return r.returncode == 0
