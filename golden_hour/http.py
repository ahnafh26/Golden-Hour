"""Shared HTTP session with polite retries."""
from __future__ import annotations

import threading
import time

import requests

from .config import USER_AGENT

_local = threading.local()


def session() -> requests.Session:
    s = getattr(_local, "s", None)
    if s is None:
        s = requests.Session()
        s.headers["User-Agent"] = USER_AGENT
        _local.s = s
    return s


def request(method: str, url: str, *, retries: int = 4, timeout: float = 45, **kw) -> requests.Response | None:
    """Return a response (any status) or None after repeated network failures.

    Backs off on 429 / 5xx.
    """
    delay = 2.0
    for attempt in range(retries):
        try:
            r = session().request(method, url, timeout=timeout, **kw)
        except requests.RequestException:
            time.sleep(delay); delay *= 2
            continue
        if r.status_code == 429 or r.status_code >= 500:
            wait = float(r.headers.get("Retry-After", delay)) if r.headers.get("Retry-After", "").isdigit() else delay
            time.sleep(min(wait, 120)); delay *= 2
            continue
        return r
    return None


def get(url: str, **kw):
    return request("GET", url, **kw)


def post(url: str, **kw):
    return request("POST", url, **kw)


def get_image(url: str, **kw) -> bytes | None:
    r = get(url, **kw)
    if r is None or not r.ok or not r.headers.get("Content-Type", "").startswith("image"):
        return None
    if len(r.content) < 2000:  # placeholders / broken images
        return None
    return r.content
