import { useEffect, useRef, useState } from "react";
import { blockAt } from "./lib/forecast";
import { mix, palette, vividness } from "./lib/palette";
import { does, EXAMPLES, pathVerdict } from "./lib/path";
import { Icon } from "./ui";

// A side view of the real forecast: cloud at three heights, from you out to 700 km toward the sun.
const LAYERS = [["H", "High cloud", "catches colour"], ["M", "Mid cloud", "can glow"], ["L", "Low cloud", "blocks light"]];
const hash = (x, y) => { const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return n - Math.floor(n); };
const noise = (x, y) => { const i = Math.floor(x), j = Math.floor(y); let f = x - i, g = y - j; f = f * f * (3 - 2 * f); g = g * g * (3 - 2 * g); return (hash(i, j) * (1 - f) + hash(i + 1, j) * f) * (1 - g) + (hash(i, j + 1) * (1 - f) + hash(i + 1, j + 1) * f) * g; };
const fbm = (x, y) => { let s = 0, a = 0.5; for (let i = 0; i < 5; i++) { s += a * noise(x, y); x = x * 2.03 + 17; y = y * 2.03 + 9; a *= 0.5; } return s / 0.97; };
const step = (a, b, v) => { v = Math.min(1, Math.max(0, (v - a) / (b - a))); return v * v * (3 - 2 * v); };

function geometry(w, wide) {
  const h = wide ? 340 : 270, x0 = wide ? 150 : 116, x1 = w - (wide ? 58 : 34), ground = h - 36, top = 14, band = (ground - top) / 3;
  return { w, h, x0, x1, ground, top, band, mid: { H: top + band * 0.5, M: top + band * 1.5, L: top + band * 2.42 } };
}
// draws the scene twice in one pass: clouds still grey, and clouds lit wherever the light gets to
function paint(greyCanvas, litCanvas, G, prof, block, p) {
  const k = 0.6, W = Math.round(G.w * k), H = Math.round(G.ground * k), ims = [greyCanvas, litCanvas].map((c) => { c.width = W; c.height = H; return c.getContext("2d").createImageData(W, H); }), P = palette(4, vividness(p));
  const D = prof.dist, max = D.at(-1), xs = D.map((d) => G.x0 + (G.x1 - G.x0) * Math.sqrt(d / max)), stop = block === null ? -1 : Math.sqrt(block / max);
  const cover = (a, x) => { let i = 0; while (i < xs.length - 2 && x > xs[i + 1]) i++; return (a[i] + (a[i + 1] - a[i]) * step(xs[i], xs[i + 1], x)) / 100; };
  const night = [0.035, 0.045, 0.075], skyTop = mix(night, P.top, 0.55), skyLow = mix(night, P.mid, 0.5), warm = mix(P.horizon, [1, 0.82, 0.58], 0.35), grey = [0.5, 0.53, 0.6], dark = [0.2, 0.22, 0.28];
  for (let c = 0; c < W; c++) {
    const x = c / k, u = (x - G.x0) / (G.x1 - G.x0), cv = { H: cover(prof.H, x), M: cover(prof.M, x), L: cover(prof.L, x) };
    const reach = stop < 0 ? 1 : step(stop - 0.05, stop + 0.06, u); // has the sunlight got this far?
    for (let r = 0; r < H; r++) {
      const y = r / k, dy = (G.ground - y) / G.ground, sd = Math.hypot(x - G.x1, (y - G.ground) * 1.15) / G.w;
      let col = mix(skyLow, skyTop, step(0, 0.9, dy));
      col = mix(col, P.low, Math.exp(-dy * 5.5) * 0.55 * step(-0.1, 1, u)); col = mix(col, P.horizon, Math.exp(-sd * 7) * 0.85);
      let off = col;
      for (const l of ["H", "M", "L"]) {
        const v = cv[l]; if (v < 0.04) continue;
        const half = G.band * (l === "H" ? 0.3 : 0.36) * (0.45 + 0.55 * v), q = (y - G.mid[l] + (fbm(x * 0.012 + G.mid[l], 3) - 0.5) * G.band * (l === "H" ? 0.3 : 0.42)) / half; if (Math.abs(q) > 1.7) continue;
        // high cloud is streaky ice; lower cloud is lumpy with a flat base
        const n = l === "H" ? fbm(x * 0.011 + y * 0.018, y * 0.085) : fbm(x * (l === "M" ? 0.021 : 0.026) + (l === "M" ? 40 : 90), y * 0.05 + 7);
        const shape = 1 - step(0.35, l === "H" ? 1.5 : q > 0 ? 1.05 : 1.55, Math.abs(q)), a = step(0.6 - v * 0.52, 0.98 - v * 0.42, n * 0.62 + shape * 0.5) * shape * (0.35 + 0.6 * v) * step(0.04, 0.3, v);
        if (a <= 0.004) continue;
        const under = step(-0.7, 1, q + (n - 0.5) * 1.6), body = mix(grey, dark, under * 0.75), lit = reach * (0.3 + 0.7 * under) * (0.5 + 0.5 * u) * (l === "L" ? 0.75 : 1);
        off = mix(off, body, a); col = mix(col, mix(body, warm, Math.min(0.92, lit * (0.35 + 0.65 * vividness(Math.max(p, 0.3))))), a);
      }
      const o = (r * W + c) * 4, shade = 0.62 * (1 - step(G.x0 * 0.62, G.x0 * 1.02, x)); // keeps the labels readable
      [off, col].forEach((px, n) => { px = mix(px, night, shade); const d = ims[n].data; d[o] = px[0] * 255; d[o + 1] = px[1] * 255; d[o + 2] = px[2] * 255; d[o + 3] = 255; });
    }
  }
  [greyCanvas, litCanvas].forEach((c, n) => c.getContext("2d").putImageData(ims[n], 0, 0));
}

const RUN = 3400, part = (t, a, b) => step(a, b, t); // the whole show in milliseconds, and one stretch of it
export default function CloudSlice({ prof: mine, loading, dir, q: chance, reduced }) {
  const box = useRef(null), grey = useRef(null), lit = useRef(null), [w, setW] = useState(0), [at, setAt] = useState(0), [open, setOpen] = useState(false), [ex, setEx] = useState(null);
  const [t, setT] = useState(reduced ? 1 : 0), [run, setRun] = useState(0), [seen, setSeen] = useState(false);
  const show = ex ? EXAMPLES[ex] : null, prof = show ? show.prof : mine, p = show ? show.p : chance, key = prof && JSON.stringify(prof), block = prof ? blockAt(prof) : null;
  useEffect(() => {
    if (!box.current) return;
    const ro = new ResizeObserver(([e]) => setW(Math.round(e.contentRect.width))); ro.observe(box.current);
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setSeen(true); io.disconnect(); } }, { threshold: 0.55 }); io.observe(box.current);
    return () => { ro.disconnect(); io.disconnect(); };
  }, [!mine]); // eslint-disable-line react-hooks/exhaustive-deps
  const G = geometry(w || 360, w >= 700);
  useEffect(() => { if (w && prof) paint(grey.current, lit.current, G, prof, block, p); }, [w, key, p]); // eslint-disable-line react-hooks/exhaustive-deps
  // plays once when it scrolls into view, and again on request or when the evening changes
  useEffect(() => {
    if (reduced) { setT(1); return; }
    if (!seen || !prof) return;
    let raf, start; setT(0);
    const tick = (now) => { start ??= now; const v = Math.min(1, (now - start) / RUN); setT(v); if (v < 1) raf = requestAnimationFrame(tick); };
    raf = requestAnimationFrame(tick); return () => cancelAnimationFrame(raf);
  }, [seen, key, run, reduced]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!mine) return <section className="block"><h2>The path of the light</h2><p className="body">{loading ? "Loading the cloud profile…" : "Cloud detail is unavailable for this forecast."}</p></section>;

  const D = prof.dist, max = D.at(-1), X = (d) => G.x0 + (G.x1 - G.x0) * Math.sqrt(d / max);
  const i = Math.min(at, D.length - 1), d = D[i], cx = X(d), wide = w >= 700, own = pathVerdict(mine, dir), say = show || own, other = own.kind === "clear" ? "blocked" : "clear";
  const rise = (x, end) => G.ground - 4 - (G.ground - 4 - end) * ((G.x1 - x) / (G.x1 - G.x0)) ** 1.7; // light comes in low and climbs to the cloud over you
  const line = (a, b, end) => Array.from({ length: 41 }, (_, j) => { const x = a + ((b - a) * j) / 40; return `${j ? "L" : "M"}${x.toFixed(1)} ${rise(x, end).toFixed(1)}`; }).join("");
  const ends = [G.mid.H + G.band * 0.2, G.mid.M + G.band * 0.2], stop = block === null ? G.x0 : X(block);
  // timeline: the sun drops, the light travels, then either you light up or the bank of cloud stops it
  const drop = part(t, 0, 0.32), head = G.x1 - (G.x1 - G.x0) * part(t, 0.24, 0.86), front = Math.max(stop, head), hit = block !== null && head <= stop ? part(t, 0.86 - 0.62 * ((stop - G.x0) / (G.x1 - G.x0)), 1) : 0, end = part(t, 0.84, 1);
  const edge = t >= 1 ? -G.w : head - 70, mask = `linear-gradient(90deg, transparent ${edge.toFixed(0)}px, #000 ${(edge + 90).toFixed(0)}px)`;
  const seek = (e) => { const b = box.current.getBoundingClientRect(), x = e.clientX - b.left; setAt(D.reduce((m, v, j) => (Math.abs(X(v) - x) < Math.abs(X(D[m]) - x) ? j : m), 0)); };
  const keys = (e) => { const n = { ArrowRight: i + 1, ArrowUp: i + 1, ArrowLeft: i - 1, ArrowDown: i - 1, Home: 0, End: D.length - 1 }[e.key]; if (n === undefined) return; e.preventDefault(); setAt(Math.min(D.length - 1, Math.max(0, n))); };
  const where = d === 0 ? "Sky above you" : `Sky ${d} km from you, toward the sunset`;
  const slide = open ? { role: "slider", tabIndex: 0, "aria-label": "Distance toward the sunset", "aria-valuemin": 0, "aria-valuemax": max, "aria-valuenow": d, "aria-valuetext": `${where}: high cloud ${prof.H[i]}%, mid ${prof.M[i]}%, low ${prof.L[i]}%`, onKeyDown: keys,
    onPointerDown: (e) => { e.currentTarget.setPointerCapture(e.pointerId); seek(e); }, onPointerMove: (e) => { if (e.pointerType === "mouse" || e.buttons) seek(e); } } : { role: "img", "aria-label": `Side view of the sky from you toward the sunset. ${say.title}. ${say.line}` };
  const chip = wide ? 172 : 160, chipX = Math.min(Math.max(stop, G.x0 + chip / 2 - 10), G.w - chip / 2 - 8);
  return (
    <section className="block slice">
      <div className="head"><h2>The path of the light</h2></div>
      <div className="wx">
        <div className="wx-say" aria-live="polite">
          {show && <span className="badge">Example, not your forecast</span>}
          <p className="wx-title" data-kind={show ? ex : own.kind}>{say.title}</p>
          <p className="body">{say.line}{!show && <> Your {Math.round(chance * 100)}% already counts this.</>}</p>
        </div>
        <div className="wx-plot" ref={box} data-open={open || undefined} style={{ height: G.h }} {...slide}>
          <canvas ref={grey} style={{ height: G.ground }} />
          <canvas ref={lit} className="lit" style={{ height: G.ground, maskImage: mask, WebkitMaskImage: mask }} />
          <svg width={G.w} height={G.h} aria-hidden="true">
            <defs><radialGradient id="wx-sun"><stop stopColor="#fff0d2" /><stop offset=".35" stopColor="#ffc573" stopOpacity=".7" /><stop offset="1" stopColor="#ff9142" stopOpacity="0" /></radialGradient>
              <radialGradient id="wx-you"><stop stopColor="#ffd394" stopOpacity=".7" /><stop offset="1" stopColor="#ffb867" stopOpacity="0" /></radialGradient>
              <clipPath id="wx-sky"><rect width={G.w} height={G.ground} /></clipPath></defs>
            {[1, 2].map((n) => <path key={n} d={`M0 ${G.top + G.band * n} H${G.w}`} stroke="#fff" strokeOpacity=".1" />)}
            {LAYERS.map(([k, name, job]) => <g key={k}><text x="14" y={G.mid[k] - 1} className="name">{name}</text><text x="14" y={G.mid[k] + 15}>{job}</text></g>)}
            {head < G.x1 && ends.map((e) => <g key={e} fill="none" strokeLinecap="round">
              {block !== null && <path d={line(stop, G.x0, e)} stroke="#fff" strokeOpacity={0.34 * end} strokeWidth="1.5" strokeDasharray="1 6" />}
              <path d={line(G.x1, front, e)} stroke="#ffcf86" strokeOpacity=".28" strokeWidth="9" /><path d={line(G.x1, front, e)} stroke="#ffe3ae" strokeWidth="2.2" />
              {t < 1 && !hit && <circle cx={front} cy={rise(front, e)} r="4.5" fill="#fff6e2" />}</g>)}
            <g clipPath="url(#wx-sky)"><g transform={`translate(0 ${(-G.band * 1.25 * (1 - drop)).toFixed(1)})`}><circle cx={G.x1} cy={G.ground} r="46" fill="url(#wx-sun)" /><circle cx={G.x1} cy={G.ground} r="13" fill="#fff0d2" /></g></g>
            {hit > 0 && <g opacity={hit}><path d={`M${stop} ${G.top + G.band * 2 + 13} V${G.ground}`} stroke="#ffb27a" strokeWidth="2" />
              <g transform={`translate(${chipX} ${G.top + G.band * 2 - 4}) scale(${(0.8 + 0.2 * hit).toFixed(3)})`}><rect x={-chip / 2} y="-15" width={chip} height="30" rx="15" fill="#14100d" stroke="#ffb27a" strokeOpacity=".7" /><text textAnchor="middle" y="5" className="hot">Low cloud in the way</text></g></g>}
            {block === null && <circle cx={G.x0} cy={G.ground - 14} r="34" fill="url(#wx-you)" opacity={end} clipPath="url(#wx-sky)" />}
            {/* you */}
            <g transform={`translate(${G.x0} ${G.ground})`} fill="#fff"><circle cy="-25" r="4.6" /><path d="M-5.5-16.5a3 3 0 0 1 3-3h5a3 3 0 0 1 3 3v6.6a1.6 1.6 0 0 1-2.6 1.2V0H.7v-7H-.7v7H-2.9v-8.7a1.6 1.6 0 0 1-2.6-1.2z" /></g>
            {open && <><path d={`M${cx} ${G.top} V${G.ground}`} stroke="#fff" strokeOpacity=".75" /><circle cx={cx} cy={G.ground} r="6" fill="#fff" stroke="#000" strokeWidth="2" /></>}
            <text x={G.x0} y={G.ground + 24} textAnchor="middle" className="name">You</text>
            {open ? (wide ? [25, 50, 100, 200, 300, 400, 500, max] : [50, 200, 400, max]).map((v) => <text key={v} x={v === max ? G.w - 12 : X(v)} y={G.ground + 24} textAnchor={v === max ? "end" : "middle"}>{v === max ? `${v} km` : v}</text>)
              : <text x={G.w - 14} y={G.ground + 24} textAnchor="end" className="name">Sunset</text>}
          </svg>
        </div>
        {open && <div className="wx-read">
          <p>{where}</p>
          <dl>{LAYERS.map(([k, name]) => <div key={k}><dt>{name}</dt><dd>{prof[k][i]}%<small>{does[k](prof[k][i])}</small></dd></div>)}</dl>
          <p className="note">You stay put. Slide across the picture to check the sky further away. High cloud is above 6 km, mid is 2 to 6 km, low is under 2 km. Distance is stretched near you.</p>
        </div>}
        <div className="wx-btns">
          {!reduced && <button type="button" className="btn" onClick={() => setRun((n) => n + 1)} disabled={t < 1}><Icon name="play" size={18} />{t < 1 ? "Playing" : "Play again"}</button>}
          <button type="button" className="btn" onClick={() => { setEx(ex ? null : other); setAt(0); }}>{ex ? "Back to your evening" : `See a ${other} evening`}</button>
          <button type="button" className="btn" aria-expanded={open} onClick={() => { setOpen(!open); setAt(0); }}>{open ? "Hide details" : "Details"}</button>
        </div>
      </div>
      <p className="note">{show ? "Made-up clouds, to show the difference." : "Cloud cover comes from the weather model for around sunset. The cloud shapes are drawn. Buildings aren't part of this picture."}</p>
    </section>
  );
}
