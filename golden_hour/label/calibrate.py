"""Calibration sheet: sunsets for a human to rate, so the AI labeller can be tuned and graded against real taste.

Each evening is shown as the same strip of frames the AI labeller gets (around -10/0/+10/+20 min from
sunset), so person and model judge exactly the same thing. The set is built to be varied:

- spread over every camera, all seasons, and the whole automatic colour range (grey -> vivid)
- only evenings with enough usable frames, at least one close to sunset
- a few evenings the camera can't judge (dark / fogged), so "can't tell" is learned too
- some evenings shown twice, far apart, to measure how consistent the rater is with themselves
- the unique evenings are split into a practice set (tune the rubric) and an exam set (grade it once)

    python -m golden_hour.label.calibrate --n 150        # writes + opens <data>/calibration/sheet150.html
"""
from __future__ import annotations

import argparse
import base64
import json
import random
import webbrowser
from datetime import date
from html import escape

from .. import db
from ..cameras import load_cameras
from ..config import DATA_DIR
from .frames_for_night import jpeg_bytes, night_frames, view_image

OUT = DATA_DIR / "calibration"
TIERS = [  # (key, label, what it means) - kept to three on purpose: the model only learns good vs not
    ("bad", "1 bad", "grey or dull, wouldn't look twice"),
    ("okay", "2 okay", "some colour, nice but nothing special"),
    ("good", "3 good", "I'd stop and take a photo"),
    ("cant", "0 can't tell", "the camera doesn't show the sunset sky (dark, fogged, wrong way)"),
]
THUMB = 440


def _season(d: str) -> int:
    return (date.fromisoformat(d).month % 12) // 3   # 0 winter, 1 spring, 2 summer, 3 autumn


def _frames_ok(cam_id: str, d: str) -> list[dict] | None:
    """The labeller's frames for this evening, if they make a fair picture of the sunset."""
    fr = night_frames(cam_id, d)
    if len(fr) < 3 or min(abs(f["offset_min"]) for f in fr) > 12:
        return None
    return fr


def _already_rated() -> set[tuple[str, str]]:
    seen = set()
    for p in OUT.glob("ratings*.json"):
        try:
            seen |= {(r["cam_id"], r["local_date"]) for r in json.loads(p.read_text())}
        except (ValueError, KeyError):
            pass
    return seen


def pick(n_unique: int, n_cant: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    skip = _already_rated()
    rows = db.conn().execute(
        "SELECT l.cam_id, l.local_date, l.score, l.usable, n.azimuth FROM labels l "
        "LEFT JOIN nights n ON n.cam_id=l.cam_id AND n.local_date=l.local_date "
        "WHERE l.labeler='auto:color-v1'").fetchall()
    rows = [dict(r) for r in rows if (r["cam_id"], r["local_date"]) not in skip]

    # judgeable evenings: equal share per colour bin, round-robin over cameras, rotating seasons per camera
    good = [r for r in rows if r["usable"] == 1 and r["score"] is not None]
    bins: dict = {}
    for r in good:
        bins.setdefault(min(4, int(r["score"] * 5)), {}).setdefault(r["cam_id"], []).append(r)
    out, per_bin = [], -(-(n_unique - n_cant) // 5)
    for b in sorted(bins):
        by_cam = bins[b]
        for lst in by_cam.values():
            rng.shuffle(lst)
        used_season: dict = {}
        taken = 0
        cams = sorted(by_cam)
        rng.shuffle(cams)
        while taken < per_bin and any(by_cam[c] for c in cams):
            for c in cams:
                if taken >= per_bin or not by_cam[c]:
                    continue
                seen = used_season.setdefault(c, [])
                # prefer a season this camera hasn't shown yet in this bin
                cand = sorted(by_cam[c][:40], key=lambda r: seen.count(_season(r["local_date"])))
                for r in cand:
                    by_cam[c].remove(r)
                    fr = _frames_ok(c, r["local_date"])
                    if fr:
                        out.append({**r, "frames": fr, "bin": b})
                        seen.append(_season(r["local_date"]))
                        taken += 1
                        break
    # a handful the camera can't judge
    bad = [r for r in rows if r["usable"] == 0]
    rng.shuffle(bad)
    k = 0
    for r in bad:
        if k >= n_cant:
            break
        fr = night_frames(r["cam_id"], r["local_date"], usable_only=False)
        if len(fr) >= 3:
            out.append({**r, "frames": fr, "bin": -1})
            k += 1
    rng.shuffle(out)
    return out[:n_unique]


def _thumb(cam, path: str, az) -> str:
    img = view_image(cam, path, az)
    img.thumbnail((THUMB, THUMB))
    return base64.b64encode(jpeg_bytes(img, 72)).decode()


def pick_second_rater(n: int, seed: int) -> list[dict]:
    """Evenings the first rater already rated, spread over cameras and seasons, for a second person."""
    rows = db.conn().execute("SELECT h.cam_id, h.local_date, h.json, n.azimuth FROM labels h LEFT JOIN nights n "
                             "ON n.cam_id=h.cam_id AND n.local_date=h.local_date WHERE h.labeler='human:sheet'").fetchall()
    rng = random.Random(seed)
    pool = [dict(r) for r in rows]
    rng.shuffle(pool)
    pool.sort(key=lambda r: (_season(r["local_date"]), r["cam_id"]))
    out, seen = [], set()
    for r in pool * 2:   # round robin over (season, camera) so the subset is varied
        key = (_season(r["local_date"]), r["cam_id"])
        if len(out) >= n or (r["cam_id"], r["local_date"]) in {(o["cam_id"], o["local_date"]) for o in out}:
            continue
        if key in seen and len(seen) < len({(_season(x["local_date"]), x["cam_id"]) for x in pool}):
            continue
        seen.add(key)
        fr = night_frames(r["cam_id"], r["local_date"], usable_only=False)
        if len(fr) >= 2:
            out.append({**r, "frames": fr, "score": None, "usable": 1, "bin": 0})
    rng.shuffle(out)
    return out[:n]


def build(n: int, repeats: int, n_cant: int, practice: int, seed: int, second_rater: bool = False):
    cams = {c.id: c for c in load_cameras()}
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed + 1)
    nights = [x for x in (pick_second_rater(n, seed) if second_rater else pick(n - repeats, n_cant, seed)) if x["cam_id"] in cams]
    if second_rater:
        repeats = 0
    keys = list(range(len(nights)))
    rng.shuffle(keys)
    split = {k: ("practice" if j < practice else "exam") for j, k in enumerate(keys)}

    # order: the unique evenings, then slot each repeat in at least 40 positions after its first showing
    order = list(range(len(nights)))
    for src in rng.sample(range(min(len(nights), len(nights) - 40)), min(repeats, max(0, len(nights) - 40))):
        pos = rng.randint(src + 40, len(order))
        order.insert(pos, -1 - src)   # negative = repeat of nights[src]

    cards, meta, thumbs = [], [], {}
    for i, o in enumerate(order, 1):
        src = o if o >= 0 else -1 - o
        night = nights[src]
        cam = cams[night["cam_id"]]
        if src not in thumbs:
            thumbs[src] = [(f["offset_min"], _thumb(cam, f["path"], night["azimuth"])) for f in night["frames"]]
        meta.append(dict(i=i, cam_id=night["cam_id"], local_date=night["local_date"],
                         frames=[f["path"] for f in night["frames"]], auto_score=night["score"],
                         auto_usable=night["usable"], split=split[src], repeat=o < 0))
        strip = "".join(f'<figure><img src="data:image/jpeg;base64,{b}" alt=""><figcaption>{off:+.0f} min</figcaption></figure>'
                        for off, b in thumbs[src])
        btns = "".join(f'<button data-t="{k}" title="{escape(d)}">{escape(lab)}</button>' for k, lab, d in TIERS)
        cards.append(f'<div class="card" data-i="{i}"><div class="head"><span class="n">{i}</span></div>'
                     f'<div class="strip">{strip}</div><div class="row"><div class="tiers">{btns}</div>'
                     f'<input placeholder="note (optional)" class="note"></div></div>')
    stem = "sheet_rater2" if second_rater else "sheet150"
    (OUT / f"{stem}_meta.json").write_text(json.dumps(meta, indent=1))
    legend = "".join(f"<li><b>{escape(lab)}</b> &mdash; {escape(d)}</li>" for _, lab, d in TIERS)
    html = PAGE.replace("{{LEGEND}}", legend).replace("{{CARDS}}", "".join(cards)).replace(
        "{{META}}", json.dumps(meta)).replace("{{N}}", str(len(meta)))
    if second_rater:
        html = html.replace('KEY="gh-ratings-150-v1"', 'KEY="gh-ratings-rater2-v1"').replace('a.download="ratings150.json"', 'a.download="rater2.json"')
    path = OUT / f"{stem}.html"
    path.write_text(html, encoding="utf-8")
    return path, meta


PAGE = """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>rate these sunsets</title>
<style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#0c0b0f;color:#ebe6df;font:15px/1.5 system-ui,sans-serif}
header{position:sticky;top:0;z-index:5;background:rgba(12,11,15,.94);backdrop-filter:blur(10px);border-bottom:1px solid #222;padding:12px 20px;
display:flex;flex-wrap:wrap;gap:10px 24px;align-items:center;justify-content:space-between}
h1{font-size:17px;margin:0;font-weight:600}h1 span{font-weight:400;color:#77716a;font-size:13px}
header ul{margin:2px 0 0;padding:0;list-style:none;display:flex;flex-wrap:wrap;gap:2px 16px;color:#9a948c;font-size:13px}
header b{color:#ebe6df}.done{font-variant-numeric:tabular-nums;color:#ffb35c}
.tip{max-width:1180px;margin:14px auto 0;padding:0 20px;color:#8a847c;font-size:13.5px}
.list{max-width:1180px;margin:0 auto;padding:14px 20px 80px;display:grid;gap:16px}
.card{background:#141218;border:1px solid #222;border-radius:12px;padding:10px 12px 12px;scroll-margin:120px}
.card.rated{border-color:#5a4024}.card.cur{outline:2px solid #ffb35c}
.head{display:flex;justify-content:space-between;margin-bottom:8px}.n{font-weight:600;color:#bdb6ad}
.strip{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}
figure{margin:0;position:relative}figure img{display:block;width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:6px;background:#000;cursor:zoom-in}
figcaption{position:absolute;left:6px;bottom:6px;background:rgba(0,0,0,.65);border-radius:5px;padding:0 6px;font-size:12px}
.row{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;margin-top:10px}
.tiers{display:flex;gap:6px;flex:1 1 420px}
.tiers button{flex:1;border:1px solid #2c2930;background:#1b1920;color:#bdb6ad;border-radius:8px;padding:8px;cursor:pointer;font-size:13px}
.tiers button:hover{border-color:#555}.tiers button.on{background:#ffb35c;color:#1a1209;border-color:#ffb35c;font-weight:600}
.note{flex:1 1 220px;background:#0f0e12;border:1px solid #26232b;border-radius:8px;color:#ebe6df;padding:8px 10px;font:inherit;font-size:13px}
.save{background:#ffb35c;color:#1a1209;border:0;border-radius:8px;padding:9px 16px;font-weight:600;cursor:pointer}
#zoom{position:fixed;inset:0;background:rgba(0,0,0,.92);display:none;align-items:center;justify-content:center;z-index:10;cursor:zoom-out}
#zoom img{max-width:94vw;max-height:94vh}
@media (max-width:700px){.strip{grid-template-columns:repeat(2,1fr)}}
</style>
<header><div><h1>rate these sunsets <span>keys: 1 bad &middot; 2 okay &middot; 3 good &middot; 0 can't tell &middot; arrows to move</span></h1><ul>{{LEGEND}}</ul></div>
<div><span class=done id=done>0 / {{N}} rated</span> &nbsp; <button class=save id=save>download ratings</button></div></header>
<p class=tip>Each row is one evening: four frames from ~10 min before to ~20 min after sunset. Rate the evening by its best moment.
Go with your gut. Some evenings show up twice on purpose.</p>
<div class=list>{{CARDS}}</div><div id=zoom><img alt=""></div>
<script>
const META={{META}};const KEY="gh-ratings-150-v1";
let R={};try{R=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){}
const persist=()=>{try{localStorage.setItem(KEY,JSON.stringify(R))}catch(e){}
document.getElementById("done").textContent=Object.values(R).filter(r=>r.tier).length+" / {{N}} rated"};
const cards=[...document.querySelectorAll(".card")];let cur=0;
const focus=(k,scroll=true)=>{cur=Math.max(0,Math.min(cards.length-1,k));cards.forEach((c,j)=>c.classList.toggle("cur",j===cur));
if(scroll)cards[cur].scrollIntoView({behavior:"smooth",block:"center"})};
cards.forEach((c,j)=>{const i=c.dataset.i;const r=R[i]||{};
c.querySelectorAll(".tiers button").forEach(b=>{if(b.dataset.t===r.tier)b.classList.add("on");
b.onclick=e=>{e.stopPropagation();c.querySelectorAll(".tiers button").forEach(x=>x.classList.remove("on"));b.classList.add("on");
R[i]={...(R[i]||{}),tier:b.dataset.t};c.classList.add("rated");persist()}});
if(r.tier)c.classList.add("rated");const n=c.querySelector(".note");n.value=r.note||"";
n.oninput=()=>{R[i]={...(R[i]||{}),note:n.value};persist()};
c.querySelectorAll("img").forEach(im=>im.onclick=e=>{e.stopPropagation();const z=document.getElementById("zoom");z.querySelector("img").src=im.src;z.style.display="flex"});
c.addEventListener("click",()=>focus(j,false))});
document.getElementById("zoom").onclick=e=>e.currentTarget.style.display="none";
const MAP={"1":"bad","2":"okay","3":"good","0":"cant"};
addEventListener("keydown",e=>{if(e.target.tagName==="INPUT")return;const t=MAP[e.key];
if(t){cards[cur].querySelector(`[data-t="${t}"]`).click();focus(cur+1)}
else if(e.key==="ArrowRight"||e.key==="ArrowDown"){e.preventDefault();focus(cur+1)}
else if(e.key==="ArrowLeft"||e.key==="ArrowUp"){e.preventDefault();focus(cur-1)}
else if(e.key==="Escape")document.getElementById("zoom").style.display="none"});
const first=cards.findIndex(c=>!(R[c.dataset.i]||{}).tier);setTimeout(()=>focus(first<0?0:first),300);
document.getElementById("save").onclick=()=>{const out=META.map(m=>({...m,...(R[m.i]||{})}));
const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([JSON.stringify(out,null,1)],{type:"application/json"}));
a.download="ratings150.json";document.body.appendChild(a);a.click();a.remove()};persist();
</script></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=150, help="cards in total, repeats included")
    ap.add_argument("--repeats", type=int, default=15)
    ap.add_argument("--cant", type=int, default=6, help="evenings the camera can't judge")
    ap.add_argument("--practice", type=int, default=50, help="unique evenings used to tune the rubric")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--second-rater", action="store_true", help="50 already-rated evenings for a second person (rater2.json)")
    a = ap.parse_args()
    path, meta = build(50 if a.second_rater else a.n, a.repeats, a.cant, a.practice, a.seed, a.second_rater)
    print(path, f"{path.stat().st_size / 1e6:.1f} MB, {len(meta)} cards")
    if not a.no_open:
        webbrowser.open(path.as_uri())


if __name__ == "__main__":
    main()
