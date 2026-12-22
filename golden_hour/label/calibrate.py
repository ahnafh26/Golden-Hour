"""Calibration sheet: a few dozen sunsets for a human to rate, so the AI labeller's rubric matches real taste.

Picks evenings spread across cameras and across the automatic colour score (grey -> vivid), shows the
most colourful frame of each, and lets you rate it on a plain-language scale. Ratings download as
ratings.json, which the rubric and the labeller check are built from.

    python -m golden_hour.label.calibrate --n 30        # writes + opens <data>/calibration/sheet.html
"""
from __future__ import annotations

import argparse
import base64
import json
import random
import webbrowser
from html import escape

from .. import db
from ..cameras import load_cameras
from ..config import DATA_DIR
from .frames_for_night import jpeg_bytes, view_image

OUT = DATA_DIR / "calibration"
TIERS = [  # (key, label, what it means) - kept to three on purpose: the model only learns good vs not
    ("bad", "1 bad", "grey or dull, wouldn't look twice"),
    ("okay", "2 okay", "some colour, nice but nothing special"),
    ("good", "3 good", "I'd stop and take a photo"),
    ("cant", "0 can't tell", "the camera doesn't show the sunset sky (dark, fogged, wrong way)"),
]


def pick(n: int, seed: int) -> list[dict]:
    rows = db.conn().execute(
        "SELECT l.cam_id, l.local_date, l.score, n.azimuth FROM labels l "
        "LEFT JOIN nights n ON n.cam_id=l.cam_id AND n.local_date=l.local_date "
        "WHERE l.labeler='auto:color-v1' AND l.usable=1").fetchall()
    rng = random.Random(seed)
    bins: dict = {}
    for r in rows:
        bins.setdefault(min(4, int(r["score"] * 5)), []).append(dict(r))
    out = []
    per = -(-n // 5)
    for b in sorted(bins):
        pool = bins[b]
        rng.shuffle(pool)
        seen = set()
        for r in pool:  # one per camera first, so every bin shows several places
            if len([x for x in out if x["bin"] == b]) >= per:
                break
            if r["cam_id"] in seen:
                continue
            seen.add(r["cam_id"])
            out.append({**r, "bin": b})
    rng.shuffle(out)  # don't show them sorted, it biases the rating
    return out[:n]


def best_frame(cam_id: str, local_date: str) -> dict | None:
    return db.conn().execute(
        "SELECT f.path, f.offset_min FROM frames f JOIN frame_quality q USING (cam_id, utc) "
        "WHERE f.cam_id=? AND f.local_date=? AND q.usable=1 ORDER BY q.colorfulness DESC LIMIT 1",
        (cam_id, local_date)).fetchone()


def build(n: int, seed: int):
    cams = {c.id: c for c in load_cameras()}
    OUT.mkdir(parents=True, exist_ok=True)
    cards, meta = [], []
    for night in pick(n, seed):
        cam = cams.get(night["cam_id"])
        f = best_frame(night["cam_id"], night["local_date"])
        if cam is None or f is None:
            continue
        img = view_image(cam, f["path"], night["azimuth"])
        img.thumbnail((720, 720))
        b64 = base64.b64encode(jpeg_bytes(img, 82)).decode()
        i = len(meta) + 1
        meta.append(dict(i=i, cam_id=night["cam_id"], local_date=night["local_date"], path=f["path"],
                         offset_min=f["offset_min"], auto_score=round(night["score"], 3)))
        btns = "".join(f'<button data-t="{k}" title="{escape(d)}">{escape(lab)}</button>' for k, lab, d in TIERS)
        cards.append(f'<div class="card" data-i="{i}"><div class="n">{i}</div><img src="data:image/jpeg;base64,{b64}" '
                     f'loading="lazy" alt="sunset {i}"><div class="meta">{escape(cam.name)} &middot; {night["local_date"]} '
                     f'&middot; {f["offset_min"]:+.0f} min</div><div class="tiers">{btns}</div>'
                     f'<input placeholder="note (optional)" class="note"></div>')
    (OUT / "sheet_meta.json").write_text(json.dumps(meta, indent=1))
    legend = "".join(f"<li><b>{escape(lab)}</b> &mdash; {escape(d)}</li>" for _, lab, d in TIERS)
    html = PAGE.replace("{{LEGEND}}", legend).replace("{{CARDS}}", "".join(cards)).replace(
        "{{META}}", json.dumps(meta)).replace("{{N}}", str(len(meta)))
    path = OUT / "sheet.html"
    path.write_text(html, encoding="utf-8")
    return path


PAGE = """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>rate these sunsets</title>
<style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#0c0b0f;color:#ebe6df;font:15px/1.5 system-ui,sans-serif}
header{position:sticky;top:0;z-index:5;background:rgba(12,11,15,.92);backdrop-filter:blur(10px);border-bottom:1px solid #222;padding:14px 20px;
display:flex;flex-wrap:wrap;gap:12px 24px;align-items:center;justify-content:space-between}
h1{font-size:17px;margin:0;font-weight:600}header ul{margin:0;padding:0;list-style:none;display:flex;flex-wrap:wrap;gap:4px 16px;color:#9a948c;font-size:13px}
header b{color:#ebe6df}.done{font-variant-numeric:tabular-nums;color:#ffb35c}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:18px;padding:20px}
.card{background:#141218;border:1px solid #222;border-radius:12px;overflow:hidden;position:relative}
.card.rated{border-color:#5a4024}.card img{display:block;width:100%;aspect-ratio:4/3;object-fit:cover;cursor:zoom-in;background:#000}
.n{position:absolute;top:8px;left:8px;background:rgba(0,0,0,.65);border-radius:6px;padding:1px 8px;font-weight:600}
.meta{color:#77716a;font-size:12px;padding:8px 12px 0}.tiers{display:flex;flex-wrap:wrap;gap:6px;padding:10px 12px}
.tiers button{flex:1 1 auto;border:1px solid #2c2930;background:#1b1920;color:#bdb6ad;border-radius:8px;padding:7px 8px;cursor:pointer;font-size:13px}
.tiers button:hover{border-color:#555}.tiers button.on{background:#ffb35c;color:#1a1209;border-color:#ffb35c;font-weight:600}
.note{width:calc(100% - 24px);margin:0 12px 12px;background:#0f0e12;border:1px solid #26232b;border-radius:8px;color:#ebe6df;padding:7px 10px;font:inherit;font-size:13px}
.save{background:#ffb35c;color:#1a1209;border:0;border-radius:8px;padding:9px 16px;font-weight:600;cursor:pointer}
#zoom{position:fixed;inset:0;background:rgba(0,0,0,.92);display:none;align-items:center;justify-content:center;z-index:10;cursor:zoom-out}
#zoom img{max-width:94vw;max-height:94vh}
</style>
<header><div><h1>rate these sunsets <span style="font-weight:400;color:#77716a;font-size:13px">keys: 1 bad &middot; 2 okay &middot; 3 good &middot; 0 can't tell</span></h1><ul>{{LEGEND}}</ul></div>
<div><span class=done id=done>0 / {{N}} rated</span> &nbsp; <button class=save id=save>download ratings</button></div></header>
<div class=grid>{{CARDS}}</div><div id=zoom><img alt=""></div>
<script>
const META={{META}};const KEY="gh-ratings-v2";
let R={};try{R=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){}
const persist=()=>{try{localStorage.setItem(KEY,JSON.stringify(R))}catch(e){}
document.getElementById("done").textContent=Object.values(R).filter(r=>r.tier).length+" / {{N}} rated"};
document.querySelectorAll(".card").forEach(c=>{const i=c.dataset.i;const r=R[i]||{};
c.querySelectorAll(".tiers button").forEach(b=>{if(b.dataset.t===r.tier)b.classList.add("on");
b.onclick=()=>{c.querySelectorAll(".tiers button").forEach(x=>x.classList.remove("on"));b.classList.add("on");
R[i]={...(R[i]||{}),tier:b.dataset.t};c.classList.add("rated");persist()}});
if(r.tier)c.classList.add("rated");const n=c.querySelector(".note");n.value=r.note||"";
n.oninput=()=>{R[i]={...(R[i]||{}),note:n.value};persist()};
c.querySelector("img").onclick=e=>{const z=document.getElementById("zoom");z.querySelector("img").src=e.target.src;z.style.display="flex"}});
document.getElementById("zoom").onclick=e=>e.currentTarget.style.display="none";
const cards=[...document.querySelectorAll(".card")];let cur=0;
const focus=k=>{cur=Math.max(0,Math.min(cards.length-1,k));cards.forEach((c,j)=>c.style.outline=j===cur?"2px solid #ffb35c":"");
cards[cur].scrollIntoView({behavior:"smooth",block:"center"})};
const MAP={"1":"bad","2":"okay","3":"good","0":"cant"};
addEventListener("keydown",e=>{if(e.target.tagName==="INPUT")return;const t=MAP[e.key];
if(t){cards[cur].querySelector(`[data-t="${t}"]`).click();focus(cur+1)}
else if(e.key==="ArrowRight"||e.key==="ArrowDown"){e.preventDefault();focus(cur+1)}
else if(e.key==="ArrowLeft"||e.key==="ArrowUp"){e.preventDefault();focus(cur-1)}});
cards.forEach((c,j)=>c.addEventListener("click",()=>{cur=j;cards.forEach((x,k)=>x.style.outline=k===j?"2px solid #ffb35c":"")}));
setTimeout(()=>focus(0),300);
document.getElementById("save").onclick=()=>{const out=META.map(m=>({...m,...(R[m.i]||{})}));
const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([JSON.stringify(out,null,1)],{type:"application/json"}));
a.download="ratings.json";a.click()};persist();
</script></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    path = build(a.n, a.seed)
    print(path)
    if not a.no_open:
        webbrowser.open(path.as_uri())


if __name__ == "__main__":
    main()
