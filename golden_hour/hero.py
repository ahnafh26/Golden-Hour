"""Background photos for the forecast card, one set per forecast tier.

Each photo is a real evening from our own webcams, picked by hand from evenings whose rubric grade fits the
tier (grey: grade < 0.1, muted: 0.3-0.45, good: 0.6-0.75, vivid: >= 0.9). The page shows a photo from the tier
that matches the forecast and credits the camera and date, so it never passes off a stock photo as the forecast.

Run by hand; the selection only changes when someone edits PICKS:

    python -m golden_hour.hero          # -> docs/hero/*.jpg + docs/hero.json
"""
from __future__ import annotations

import json
import shutil

from . import db
from .cameras import load_cameras
from .config import REPO_DIR
from .label.frames_for_night import jpeg_bytes, view_image

OUT = REPO_DIR / "docs"
IMG_DIR = OUT / "hero"
TIERS = ("grey", "muted", "good", "vivid")
PICKS = {
    "grey": [("white_shoal_wsw", "2025-12-06"), ("montreal_tower", "2025-05-20"), ("white_shoal_wsw", "2022-12-15")],
    "muted": [("white_shoal_wsw", "2020-12-01"), ("toledo_nw", "2022-10-02"), ("montreal_tower", "2024-12-22")],
    "good": [("white_shoal_wsw", "2021-09-22"), ("white_shoal_wsw", "2024-03-28"), ("toledo_nw", "2026-12-07")],
    "vivid": [("stannard_nnw", "2025-11-18"), ("toledo_nw", "2026-04-04"), ("montreal_tower", "2024-06-04")],
}
GLERL_BANNER = 0.04   # NOAA GLERL frames carry a caption bar across the top


def _frame(cam_id: str, local_date: str):
    return db.conn().execute(
        "SELECT f.path, n.azimuth FROM frames f JOIN frame_quality q USING (cam_id, utc) "
        "JOIN nights n USING (cam_id, local_date) WHERE f.cam_id=? AND f.local_date=? AND q.usable=1 "
        "ORDER BY ABS(f.offset_min - 8) LIMIT 1", (cam_id, local_date)).fetchone()


def build() -> dict:
    cams = {c.id: c for c in load_cameras()}
    if IMG_DIR.exists():
        shutil.rmtree(IMG_DIR)
    IMG_DIR.mkdir(parents=True)
    out = {t: [] for t in TIERS}
    for tier in TIERS:
        for i, (cam_id, d) in enumerate(PICKS[tier]):
            fr = _frame(cam_id, d)
            if fr is None:
                continue
            cam = cams[cam_id]
            img = view_image(cam, fr["path"], fr["azimuth"])
            if cam.source == "glerl":
                img = img.crop((0, int(img.height * GLERL_BANNER), img.width, img.height))
            name = f"{tier}-{i}.jpg"
            (IMG_DIR / name).write_bytes(jpeg_bytes(img, 78))
            out[tier].append(dict(src=f"hero/{name}", place=cam.name, date=d))
    return out


def main():
    out = build()
    (OUT / "hero.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    size = sum(p.stat().st_size for p in IMG_DIR.glob("*.jpg")) / 1e6
    print({t: len(v) for t, v in out.items()}, f"{size:.1f} MB")


if __name__ == "__main__":
    main()
