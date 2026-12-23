"""Label sunsets with Claude (vision + structured outputs), via the Message Batches API (50% cost).

Needs Anthropic credentials (ANTHROPIC_API_KEY, or an `ant auth login` profile).

    python -m golden_hour.label.claude one blue_village 2025-12-26     # quick synchronous test
    python -m golden_hour.label.claude rated --split practice           # label the hand-rated evenings (tuning)
    python -m golden_hour.label.claude submit --n 300                   # queue a batch of nights
    python -m golden_hour.label.claude collect                          # ingest finished batches

Nights are sampled across cameras and across the automatic colour score, so the
labelled set includes enough good sunsets (they are the minority).
"""
from __future__ import annotations

import argparse
import base64
import json
import logging
import random

import anthropic

from .. import db
from ..cameras import load_cameras
from ..config import DATA_DIR
from .frames_for_night import jpeg_bytes, night_frames, view_image
from .human import LABELER as HUMAN
from .schema import JSON_SCHEMA, RUBRIC, RUBRIC_VERSION, clamp_label, label_score

log = logging.getLogger("claude_label")
MODEL = "claude-haiku-5-5"   # cheap enough to label every evening; graded against the hand ratings
BATCH_FILE = DATA_DIR / "claude_batches.json"
FILES_INDEX = DATA_DIR / "claude_example_files.json"   # example frame -> uploaded file_id
REQUESTS_PER_BATCH = 1000  # ~135 KB each with the examples uploaded once, well under the 256 MB limit
IMG_WIDTH = 800            # colour judgement doesn't need more; keeps image tokens down
EFFORT = "medium"          # low under-called good evenings on the practice set
N_EXAMPLES = 2             # rated example evenings per tier shown before each evening


def _frames_content(cam, local_date: str, upload: bool = False) -> list | None:
    az_row = db.conn().execute("SELECT azimuth FROM nights WHERE cam_id=? AND local_date=?",
                               (cam.id, local_date)).fetchone()
    az = az_row["azimuth"] if az_row else None
    frames = night_frames(cam.id, local_date)
    if not frames:
        return None
    content = []
    for i, f in enumerate(frames):
        img = view_image(cam, f["path"], az)
        if img.width > IMG_WIDTH:
            img = img.resize((IMG_WIDTH, int(img.height * IMG_WIDTH / img.width)))
        content.append({"type": "text", "text": f"Frame {i}: {f['offset_min']:+.0f} min from sunset"})
        if upload:   # the worked examples repeat in every request: upload once, reference by id
            src = {"type": "file", "file_id": _uploaded(f["path"], jpeg_bytes(img))}
        else:
            src = {"type": "base64", "media_type": "image/jpeg", "data": base64.standard_b64encode(jpeg_bytes(img)).decode()}
        content.append({"type": "image", "source": src})
    return content


def _uploaded(path: str, data: bytes) -> str:
    idx = json.loads(FILES_INDEX.read_text()) if FILES_INDEX.exists() else {}
    key = f"{path}@{IMG_WIDTH}"
    if key not in idx:
        f = anthropic.Anthropic().files.upload(file=(path.replace("\\", "/").rsplit("/", 2)[-2] + ".jpg", data, "image/jpeg"))
        idx[key] = f.id
        FILES_INDEX.write_text(json.dumps(idx, indent=1))
    return idx[key]


def example_nights() -> list[tuple[str, str, str]]:
    """A few hand-rated practice evenings per tier (the same verdict every time they were rated), from
    different cameras - shown to the model as worked examples of this person's taste."""
    rows = db.conn().execute("SELECT cam_id, local_date, json FROM labels WHERE labeler=? AND usable=1 "
                             "ORDER BY cam_id, local_date", (HUMAN,)).fetchall()
    picked: dict = {"good": [], "okay": [], "bad": []}
    for r in rows:
        e = json.loads(r["json"])
        tiers = set(e["tiers"])
        if e["split"] != "practice" or len(tiers) != 1:
            continue
        t = tiers.pop()
        if t in picked and len(picked[t]) < N_EXAMPLES and r["cam_id"] not in {c for c, _ in picked[t]}:
            picked[t].append((r["cam_id"], r["local_date"]))
    return [(c, d, t) for t, lst in picked.items() for c, d in lst]


_examples_cache: list | None = None


def _examples_content(cams: dict) -> list:
    global _examples_cache
    if _examples_cache is None:
        content = [{"type": "text", "text": "Worked examples - evenings this person already rated:"}]
        for c, d, t in example_nights():
            fc = _frames_content(cams[c], d, upload=True)
            if fc:
                content.append({"type": "text", "text": f"Example evening ({cams[c].name}):"})
                content += fc
                content.append({"type": "text", "text": f"Their verdict: {t}"})
        content[-1]["cache_control"] = {"type": "ephemeral"}   # same prefix on every request
        _examples_cache = content
    return _examples_cache


def _params(cam, local_date: str, model: str) -> dict | None:
    content = _frames_content(cam, local_date)
    if content is None:
        return None
    cams = {c.id: c for c in load_cameras()}
    content = _examples_content(cams) + [{"type": "text", "text": "Now the evening to rate:"}] + content
    content.append({"type": "text", "text": (
        f"Camera: {cam.name}. Evening of {local_date}. Rate this evening.")})
    return dict(
        model=model, max_tokens=8000, system=RUBRIC,
        messages=[{"role": "user", "content": content}],
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": JSON_SCHEMA}},
    )


def _store(cam_id: str, local_date: str, model: str, label: dict):
    label = clamp_label(label)
    label["rubric_version"] = RUBRIC_VERSION
    label["examples"] = [f"{c}/{d}" for c, d, _ in example_nights()]
    db.conn().execute(
        "INSERT OR REPLACE INTO labels (cam_id, local_date, labeler, usable, score, json) VALUES (?,?,?,?,?,?)",
        (cam_id, local_date, f"claude:{model}", int(label["usable"]), label_score(label), json.dumps(label)))
    db.conn().commit()


def _parse(message) -> dict | None:
    if message.stop_reason in ("refusal", "max_tokens"):
        return None
    text = next((b.text for b in message.content if b.type == "text"), None)
    return json.loads(text) if text else None


def label_one(cam_id: str, local_date: str, model: str = MODEL) -> dict | None:
    cam = {c.id: c for c in load_cameras()}[cam_id]
    p = _params(cam, local_date, model)
    if p is None:
        return None
    client = anthropic.Anthropic()
    msg = client.messages.create(**p)
    lab = _parse(msg)
    if lab:
        _store(cam_id, local_date, model, lab)
    return lab


def select_nights(n: int, labeler: str, seed: int = 0) -> list[tuple[str, str]]:
    """Stratified sample of unlabelled usable nights: spread over cameras and auto colour score."""
    rows = db.conn().execute(
        "SELECT a.cam_id, a.local_date, a.score FROM labels a "
        "LEFT JOIN labels c ON c.cam_id=a.cam_id AND c.local_date=a.local_date AND c.labeler=? "
        "WHERE a.labeler='auto:color-v1' AND a.usable=1 AND c.cam_id IS NULL", (labeler,)).fetchall()
    rng = random.Random(seed)
    buckets: dict = {}
    for r in rows:
        b = (r["cam_id"], min(4, int(r["score"] * 5)))   # 5 colour bins per camera
        buckets.setdefault(b, []).append((r["cam_id"], r["local_date"]))
    for v in buckets.values():
        rng.shuffle(v)
    out, keys = [], sorted(buckets)
    while len(out) < n and any(buckets[k] for k in keys):
        for k in keys:
            if buckets[k] and len(out) < n:
                out.append(buckets[k].pop())
    return out


def label_rated(split: str, model: str, workers: int = 4):
    """Label the hand-rated evenings of one split (not the worked examples) so grade.py can score the rubric."""
    from concurrent.futures import ThreadPoolExecutor
    examples = {(c, d) for c, d, _ in example_nights()}
    nights = [(r["cam_id"], r["local_date"]) for r in db.conn().execute(
        "SELECT cam_id, local_date, json FROM labels WHERE labeler=?", (HUMAN,)).fetchall()
        if json.loads(r["json"])["split"] == split and (r["cam_id"], r["local_date"]) not in examples]
    log.info("labelling %d %s evenings with %s", len(nights), split, model)
    with ThreadPoolExecutor(workers) as ex:
        done = sum(lab is not None for lab in ex.map(lambda n: label_one(*n, model=model), nights))
    log.info("labelled %d/%d", done, len(nights))


def rescore(model: str):
    """Recompute stored scores from the saved label json after the score formula changes (no API calls)."""
    con = db.conn()
    rows = con.execute("SELECT cam_id, local_date, json FROM labels WHERE labeler=?", (f"claude:{model}",)).fetchall()
    for r in rows:
        lab = clamp_label(json.loads(r["json"]))
        con.execute("UPDATE labels SET usable=?, score=? WHERE cam_id=? AND local_date=? AND labeler=?",
                    (int(lab["usable"]), label_score(lab), r["cam_id"], r["local_date"], f"claude:{model}"))
    con.commit()
    log.info("rescored %d labels", len(rows))


def _cid(cam_id: str, d: str) -> str:
    return f"{cam_id}__{d}"


def submit(n: int, model: str):
    cams = {c.id: c for c in load_cameras()}
    nights = select_nights(n, f"claude:{model}")
    client = anthropic.Anthropic()
    state = json.loads(BATCH_FILE.read_text()) if BATCH_FILE.exists() else []
    for i in range(0, len(nights), REQUESTS_PER_BATCH):
        reqs = []
        for cam_id, d in nights[i:i + REQUESTS_PER_BATCH]:
            p = _params(cams[cam_id], d, model)
            if p:
                reqs.append({"custom_id": _cid(cam_id, d), "params": p})
        if not reqs:
            continue
        batch = client.messages.batches.create(requests=reqs)
        state.append({"id": batch.id, "model": model, "n": len(reqs), "collected": False})
        BATCH_FILE.write_text(json.dumps(state, indent=1))
        log.info("submitted batch %s with %d nights", batch.id, len(reqs))


def collect():
    if not BATCH_FILE.exists():
        log.info("no batches submitted")
        return
    client = anthropic.Anthropic()
    state = json.loads(BATCH_FILE.read_text())
    for b in state:
        if b["collected"]:
            continue
        info = client.messages.batches.retrieve(b["id"])
        if info.processing_status != "ended":
            log.info("%s: %s (%s)", b["id"], info.processing_status, info.request_counts)
            continue
        ok = 0
        for res in client.messages.batches.results(b["id"]):
            if res.result.type != "succeeded":
                continue
            lab = _parse(res.result.message)
            if lab:
                cam_id, d = res.custom_id.split("__")
                _store(cam_id, d, b["model"], lab)
                ok += 1
        b["collected"] = True
        log.info("%s: stored %d labels", b["id"], ok)
    BATCH_FILE.write_text(json.dumps(state, indent=1))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("one"); o.add_argument("cam"); o.add_argument("date")
    s = sub.add_parser("submit"); s.add_argument("--n", type=int, default=300)
    sub.add_parser("collect")
    sub.add_parser("rescore", help="recompute scores from stored labels after the formula changes")
    rt = sub.add_parser("rated", help="label the hand-rated evenings, then run golden_hour.label.grade")
    rt.add_argument("--split", default="practice", choices=["practice", "exam"])
    ap.add_argument("--model", default=MODEL)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if a.cmd == "one":
        print(json.dumps(label_one(a.cam, a.date, a.model), indent=1))
    elif a.cmd == "rescore":
        rescore(a.model)
    elif a.cmd == "rated":
        label_rated(a.split, a.model)
    elif a.cmd == "submit":
        submit(a.n, a.model)
    else:
        collect()


if __name__ == "__main__":
    main()
