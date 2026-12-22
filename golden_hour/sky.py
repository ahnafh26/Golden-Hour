"""Sky crop, frame quality gate, colour metrics, and panorama azimuth calibration.

    python -m golden_hour.sky calibrate        # fit azimuth->column for 360 panoramas
    python -m golden_hour.sky score            # gate + colour metrics for every unscored frame
    python -m golden_hour.sky preview CAM      # contact sheet of crops for a camera

Colour metrics give an automatic, weak "how colourful was the sunset" signal per
night (used for the v0 model until hand/Claude labels exist).
"""
from __future__ import annotations

import argparse
import json
import logging
import math
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime
from pathlib import Path

import numpy as np
from PIL import Image

from . import db
from .cameras import Camera, load_cameras
from .config import DATA_DIR, REPO_DIR
from .sun import solar_elevation, sunset_azimuth

log = logging.getLogger("sky")
CALIB_FILE = REPO_DIR / "calibration.json"
PANO_HALF_WIDTH_DEG = 45


# ---------------------------------------------------------------- crop

def load_calibration() -> dict:
    try:
        return json.loads(CALIB_FILE.read_text())
    except FileNotFoundError:
        return {}


def pano_column(cam_id: str, azimuth: float, calib: dict) -> float | None:
    """Fractional x position of a compass bearing in a 360 panorama."""
    c = calib.get(cam_id)
    if not c:
        return None
    return (c["offset"] + c["sign"] * azimuth / 360.0) % 1.0


def sky_crop(img: Image.Image, cam: Camera, azimuth: float | None = None, calib: dict | None = None) -> Image.Image:
    x0, y0, x1, y1 = cam.sky or [0, 0, 1, 0.5]
    w, h = img.size
    band = img.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)))
    if cam.pano and azimuth is not None:
        calib = calib if calib is not None else load_calibration()
        cx = pano_column(cam.id, azimuth, calib)
        if cx is not None:
            half = PANO_HALF_WIDTH_DEG / 360.0
            bw = band.width
            a, b = int((cx - half) * bw), int((cx + half) * bw)
            if a < 0 or b > bw:  # window wraps around the panorama seam
                arr = np.asarray(band)
                cols = np.arange(a, b) % bw
                return Image.fromarray(arr[:, cols])
            return band.crop((a, 0, b, band.height))
    return band


# ---------------------------------------------------------------- metrics

def metrics(crop: Image.Image) -> dict:
    """Brightness / saturation / colourfulness / fraction of warm sunset hues in a sky crop."""
    small = crop.convert("RGB")
    small.thumbnail((400, 400))
    rgb = np.asarray(small, dtype=np.float32) / 255.0
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = rgb.max(-1), rgb.min(-1)
    v = mx
    s = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0)
    # hue in degrees
    d = np.maximum(mx - mn, 1e-6)
    hue = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    # Hasler & Suesstrunk colourfulness
    rg, yb = r - g, 0.5 * (r + g) - b
    colorful = math.hypot(rg.std(), yb.std()) + 0.3 * math.hypot(rg.mean(), yb.mean())
    vivid = (s > 0.25) & (v > 0.15)
    warm = vivid & ((hue < 50) | (hue > 280))           # red / orange / pink / magenta / purple
    gold = vivid & (hue >= 50) & (hue < 65)
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    chroma = np.abs(r - g) + np.abs(g - b) + np.abs(r - b)
    return dict(
        brightness=float(v.mean()), saturation=float(s.mean()), colorfulness=float(colorful),
        warm_frac=float(warm.mean()), gold_frac=float(gold.mean()),
        warm_sat=float(s[warm].mean()) if warm.any() else 0.0,
        contrast=float(lum.std()), chroma=float(chroma.mean()),
    )


def gate(m: dict, elevation: float | None) -> tuple[bool, str]:
    """Is this frame usable for judging the sunset?"""
    if m["chroma"] < 0.02:
        return False, "greyscale"            # IR night mode or B/W
    if m["brightness"] < 0.07:
        return False, "too_dark"
    if m["brightness"] > 0.97 and m["contrast"] < 0.02:
        return False, "blown_out"
    if m["contrast"] < 0.012 and m["saturation"] < 0.06:
        return False, "fog_or_blank"
    if elevation is not None and elevation < -9:
        return False, "night"
    return True, "ok"


# ---------------------------------------------------------------- scoring frames

def _score_one(args):
    cam_dict, utc, path, az = args
    cam = Camera(**cam_dict)
    try:
        img = Image.open(path)
        img.load()
    except Exception:  # noqa: BLE001
        return cam.id, utc, 0, "unreadable", None
    crop = sky_crop(img, cam, az, _CALIB)
    m = metrics(crop)
    elev = solar_elevation(cam.lat, cam.lon, datetime.fromisoformat(utc))
    ok, why = gate(m, elev)
    return cam.id, utc, int(ok), why, m


_CALIB = load_calibration()


def score_all(workers: int = 8, rescore: bool = False):
    cams = {c.id: c for c in load_cameras()}
    q = ("SELECT f.cam_id, f.local_date, f.utc, f.path, n.azimuth FROM frames f "
         "LEFT JOIN nights n USING (cam_id, local_date)"
         + ("" if rescore else " LEFT JOIN frame_quality q USING (cam_id, utc) WHERE q.utc IS NULL"))
    rows = db.conn().execute(q).fetchall()
    log.info("scoring %d frames", len(rows))
    jobs = []
    for r in rows:
        cam = cams.get(r["cam_id"])
        if cam is None:
            continue
        cd = {k: getattr(cam, k) for k in Camera.__dataclass_fields__}
        az = r["azimuth"]
        if az is None:  # live frames have no backfill night row
            az = sunset_azimuth(cam.lat, date.fromisoformat(r["local_date"]))
        jobs.append((cd, r["utc"], r["path"], az))
    con = db.conn()
    with ProcessPoolExecutor(workers) as ex:
        for i, (cam_id, utc, ok, why, m) in enumerate(ex.map(_score_one, jobs, chunksize=32)):
            m = m or {}
            con.execute("INSERT OR REPLACE INTO frame_quality VALUES (?,?,?,?,?,?,?,?,?)",
                        (cam_id, utc, ok, why, m.get("brightness"), m.get("saturation"),
                         m.get("colorfulness"), m.get("warm_frac"), json.dumps(m)))
            if i % 200 == 0:  # short write transactions so the backfill never waits on the lock
                con.commit()
            if i % 2000 == 0:
                log.info("  %d/%d", i, len(jobs))
    con.commit()


# ---------------------------------------------------------------- panorama calibration

def calibrate(min_nights: int = 40) -> dict:
    """Fit x = offset + sign*az/360 (mod 1) per 360-panorama from where the sky is brightest at sunset.

    On clear evenings the sun (or the brightest glow) sits at the sunset azimuth, so the
    brightest sky column across many nights traces the azimuth->pixel mapping.
    """
    calib = load_calibration()
    for cam in load_cameras():
        if not cam.pano:
            continue
        rows = db.conn().execute(
            "SELECT f.path, n.azimuth FROM frames f JOIN nights n USING (cam_id, local_date) "
            "WHERE f.cam_id=? AND f.offset_min BETWEEN -20 AND 0", (cam.id,)).fetchall()
        pts = []
        for r in rows:
            try:
                img = Image.open(r["path"]).convert("L")
            except Exception:  # noqa: BLE001
                continue
            x0, y0, x1, y1 = cam.sky or [0, 0, 1, 0.3]
            w, h = img.size
            band = np.asarray(img.crop((0, int(y0 * h), w, int(y1 * h))).resize((720, 40)), dtype=np.float32)
            prof = band.mean(0)
            prof = np.convolve(np.r_[prof[-15:], prof, prof[:15]], np.ones(31) / 31, mode="same")[15:-15]
            peak = int(prof.argmax())
            prominence = (prof.max() - np.median(prof)) / (prof.std() + 1e-6)
            if prominence > 2.0:  # a distinct bright spot (sun / glow), not uniform overcast
                pts.append((peak / 720.0, r["azimuth"], prominence))
        nights = len(pts)
        if nights < min_nights:
            log.info("%s: only %d clear-sun frames, need %d - skipping", cam.id, nights, min_nights)
            continue
        best = None
        for sign in (1, -1):
            off = np.array([(x - sign * az / 360.0) % 1.0 for x, az, _ in pts])
            wts = np.array([p for *_, p in pts])
            ang = off * 2 * np.pi
            mean = math.atan2((wts * np.sin(ang)).sum(), (wts * np.cos(ang)).sum())
            R = math.hypot((wts * np.sin(ang)).sum(), (wts * np.cos(ang)).sum()) / wts.sum()
            if best is None or R > best[2]:
                best = (sign, (mean / (2 * np.pi)) % 1.0, R)
        sign, offset, R = best
        # spread in degrees (circular std)
        spread = math.degrees(math.sqrt(-2 * math.log(max(R, 1e-9))))
        calib[cam.id] = dict(sign=sign, offset=round(offset, 4), concentration=round(R, 3),
                             spread_deg=round(spread, 1), n=nights)
        log.info("%s: sign=%+d offset=%.3f spread=%.0f deg (n=%d)", cam.id, sign, offset, spread, nights)
    CALIB_FILE.write_text(json.dumps(calib, indent=1) + "\n")
    return calib


def preview(cam_id: str, n: int = 12, out: Path | None = None):
    cams = {c.id: c for c in load_cameras()}
    cam = cams[cam_id]
    rows = db.conn().execute(
        "SELECT f.path, n.azimuth, f.local_date FROM frames f JOIN nights n USING (cam_id, local_date) "
        "WHERE f.cam_id=? AND f.offset_min BETWEEN -5 AND 15 ORDER BY random() LIMIT ?", (cam_id, n)).fetchall()
    tiles = []
    for r in rows:
        c = sky_crop(Image.open(r["path"]).convert("RGB"), cam, r["azimuth"])
        c.thumbnail((480, 240))
        tiles.append(c)
    if not tiles:
        return None
    W = 480 * 3
    H = 240 * math.ceil(len(tiles) / 3)
    sheet = Image.new("RGB", (W, H))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 3) * 480, (i // 3) * 240))
    out = out or DATA_DIR / f"preview_{cam_id}.jpg"
    sheet.save(out, quality=80)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["calibrate", "score", "preview"])
    ap.add_argument("cam", nargs="?")
    ap.add_argument("--rescore", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if a.cmd == "calibrate":
        calibrate()
    elif a.cmd == "score":
        score_all(a.workers, a.rescore)
    else:
        print(preview(a.cam))


if __name__ == "__main__":
    main()
