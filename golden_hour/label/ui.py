"""Local hand-labelling page.

    python -m golden_hour.label.ui            # then open http://localhost:8765

Shows one camera-evening at a time (frames around sunset) with the Gate / Scene /
Scales form. Labels are saved as 'human:<name>'. Nights are served in the same
stratified order the Claude labeller uses, so both label sets overlap and can be
compared.
"""
from __future__ import annotations

import argparse
import json
import random
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .. import db
from ..cameras import load_cameras
from . import schema
from .claude import select_nights
from .frames_for_night import jpeg_bytes, night_frames, view_image

CAMS = {c.id: c for c in load_cameras()}
LABELER = "human:me"


def _opts(name, values, multi=False):
    t = "checkbox" if multi else "radio"
    return "".join(f'<label><input type="{t}" name="{name}" value="{v}"> {v}</label> ' for v in values)


PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Golden Hour labeller</title>
<style>body{font-family:system-ui;margin:16px;background:#111;color:#eee}img{max-width:100%;display:block;margin:4px 0}
fieldset{border:1px solid #444;margin:8px 0}label{margin-right:10px;white-space:nowrap}button{font-size:18px;padding:6px 18px}
.frames{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:8px}small{color:#aaa}</style></head><body>
<h2 id="title">loading...</h2><div class="frames" id="frames"></div>
<form id="f"><fieldset><legend>Gate</legend>
<label><input type="radio" name="usable" value="true" checked> usable</label>
<label><input type="radio" name="usable" value="false"> unusable</label> reason: @@reasons@@</fieldset>
<fieldset><legend>Scene</legend>cover: @@cover@@<br>forms: @@forms@@<br>horizon gap: @@gap@@<br>
lighting: @@light@@<br>palette: @@palette@@<br>hue: @@hue@@</fieldset>
<fieldset><legend>Scales</legend>@@scales@@ grade (0-10): <input name="grade" type="number" min="0" max="10" value="0">
best frame: <input name="best_frame" type="number" min="0" max="5" value="0"></fieldset>
<button type="submit">Save &amp; next</button> <button type="button" onclick="load()">Skip</button> <small id="count"></small></form>
<script>
let cur=null;
async function load(){const r=await fetch('/next');cur=await r.json();
 if(!cur.cam_id){document.getElementById('title').textContent='Nothing left to label';return}
 document.getElementById('title').textContent=cur.name+' - '+cur.local_date;
 document.getElementById('count').textContent=cur.done+' labelled so far';
 document.getElementById('frames').innerHTML=cur.frames.map((f,i)=>`<div><small>frame ${i}: ${f.offset} min</small><img src="/img?cam=${cur.cam_id}&date=${cur.local_date}&i=${i}"></div>`).join('');
 document.getElementById('f').reset();}
document.getElementById('f').onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target);const o={};
 for(const [k,v] of fd.entries()){if(k==='cloud_forms'){(o[k]=o[k]||[]).push(v)}else o[k]=v}
 o.usable=o.usable==='true';for(const k of ['extent','intensity','clarity','grade','best_frame'])o[k]=parseInt(o[k]||0);
 o.cloud_forms=o.cloud_forms||['none'];o.rationale='';
 await fetch('/label',{method:'POST',body:JSON.stringify({cam_id:cur.cam_id,local_date:cur.local_date,label:o})});load();};
load();</script></body></html>"""
_FILL = dict(
    reasons=_opts("unusable_reason", schema.UNUSABLE_REASONS), cover=_opts("cloud_cover", schema.CLOUD_COVER),
    forms=_opts("cloud_forms", schema.CLOUD_FORMS, True), gap=_opts("horizon_gap", schema.HORIZON_GAP),
    light=_opts("lighting", schema.LIGHTING), palette=_opts("palette", schema.PALETTE),
    hue=_opts("dominant_hue", schema.DOMINANT_HUE),
    scales="".join(f'{s} (0-4): <input name="{s}" type="number" min="0" max="4" value="0"> ' for s in schema.SCALES))
for _k, _v in _FILL.items():
    PAGE = PAGE.replace(f"@@{_k}@@", _v)


class Handler(BaseHTTPRequestHandler):
    def _send(self, body: bytes, ctype: str, code: int = 200):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/":
            return self._send(PAGE.encode(), "text/html; charset=utf-8")
        if u.path == "/next":
            done = db.conn().execute("SELECT count(*) FROM labels WHERE labeler=?", (LABELER,)).fetchone()[0]
            nights = select_nights(60, LABELER, seed=done)  # one stratified round across cameras/colour bins
            if nights:
                nights = [random.choice(nights)]
            if not nights:
                return self._send(b"{}", "application/json")
            cam_id, d = nights[0]
            frames = night_frames(cam_id, d)
            out = dict(cam_id=cam_id, local_date=d, name=CAMS[cam_id].name, done=done,
                       frames=[{"offset": round(f["offset_min"])} for f in frames])
            return self._send(json.dumps(out).encode(), "application/json")
        if u.path == "/img":
            frames = night_frames(q["cam"], q["date"])
            f = frames[int(q["i"])]
            az = db.conn().execute("SELECT azimuth FROM nights WHERE cam_id=? AND local_date=?",
                                   (q["cam"], q["date"])).fetchone()["azimuth"]
            return self._send(jpeg_bytes(view_image(CAMS[q["cam"]], f["path"], az)), "image/jpeg")
        self._send(b"not found", "text/plain", 404)

    def do_POST(self):
        if self.path != "/label":
            return self._send(b"not found", "text/plain", 404)
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        lab = schema.clamp_label(body["label"])
        db.conn().execute(
            "INSERT OR REPLACE INTO labels (cam_id, local_date, labeler, usable, score, json) VALUES (?,?,?,?,?,?)",
            (body["cam_id"], body["local_date"], LABELER, int(lab["usable"]), lab["grade"] / 10, json.dumps(lab)))
        db.conn().commit()
        self._send(b"{}", "application/json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    print(f"Labeller at http://localhost:{a.port}")
    ThreadingHTTPServer(("127.0.0.1", a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
