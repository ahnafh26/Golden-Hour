"""Load the camera registry (cameras.yaml)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

import yaml

from .config import CAMERAS_FILE


@dataclass
class Camera:
    id: str
    name: str
    site: str
    source: str
    lat: float
    lon: float
    facing: float = 270
    pano: bool = False
    archive: list | None = None
    live: bool = False
    status: str = "candidate"
    sky: list | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def archive_start(self) -> date | None:
        return _d(self.archive[0]) if self.archive else None

    @property
    def archive_end(self) -> date | None:
        return _d(self.archive[1]) if self.archive and self.archive[1] else None

    def __getattr__(self, item):  # allow cam.player, cam.code, ...
        extra = self.__dict__.get("extra", {})
        if item in extra:
            return extra[item]
        raise AttributeError(item)


def _d(v) -> date:
    return v if isinstance(v, date) else date.fromisoformat(str(v))


_FIELDS = set(Camera.__dataclass_fields__) - {"extra"}


def load_cameras(path=CAMERAS_FILE) -> list[Camera]:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)["cameras"]
    cams = []
    for c in raw:
        known = {k: v for k, v in c.items() if k in _FIELDS}
        extra = {k: v for k, v in c.items() if k not in _FIELDS}
        cams.append(Camera(**known, extra=extra))
    return cams


def get_camera(cam_id: str) -> Camera:
    for c in load_cameras():
        if c.id == cam_id:
            return c
    raise KeyError(cam_id)
