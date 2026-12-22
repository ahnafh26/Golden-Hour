"""Pick and prepare the frames that represent one camera-evening."""
from __future__ import annotations

import io

from PIL import Image

from .. import db
from ..cameras import Camera
from ..sky import load_calibration, pano_column

TARGET_OFFSETS = [-10, 0, 10, 20]   # minutes from sunset
MAX_WIDTH = 1280


def night_frames(cam_id: str, local_date: str, usable_only: bool = True) -> list[dict]:
    """Up to 4 frames nearest the target offsets (usable ones only, if scored)."""
    rows = db.conn().execute(
        "SELECT f.utc, f.offset_min, f.path, COALESCE(q.usable, 1) AS usable FROM frames f "
        "LEFT JOIN frame_quality q USING (cam_id, utc) WHERE f.cam_id=? AND f.local_date=? ORDER BY f.utc",
        (cam_id, local_date)).fetchall()
    rows = [dict(r) for r in rows if (r["usable"] or not usable_only)]
    if len(rows) <= len(TARGET_OFFSETS):
        return rows
    chosen = []
    for t in TARGET_OFFSETS:
        best = min((r for r in rows if r not in chosen), key=lambda r: abs(r["offset_min"] - t))
        chosen.append(best)
    return sorted(chosen, key=lambda r: r["utc"])


def view_image(cam: Camera, path: str, azimuth: float | None) -> Image.Image:
    """Frame as shown to a labeller: panoramas cropped to +/-60 deg around the sun, all resized."""
    img = Image.open(path).convert("RGB")
    if cam.pano and azimuth is not None:
        cx = pano_column(cam.id, azimuth, load_calibration())
        if cx is not None:
            w, h = img.size
            y1 = min(1.0, (cam.sky or [0, 0, 1, 0.3])[3] + 0.3)
            half = 60 / 360
            a, b = int((cx - half) * w), int((cx + half) * w)
            if a < 0 or b > w:
                import numpy as np
                arr = np.asarray(img)[: int(y1 * h)]
                img = Image.fromarray(arr[:, np.arange(a, b) % w])
            else:
                img = img.crop((a, 0, b, int(y1 * h)))
    if img.width > MAX_WIDTH:
        img = img.resize((MAX_WIDTH, int(img.height * MAX_WIDTH / img.width)))
    return img


def jpeg_bytes(img: Image.Image, quality: int = 85) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return buf.getvalue()
