import { useCallback, useEffect, useRef, useState } from "react";
import { Icon, useNear } from "./ui";

const FEED = "https://cdn.star.nesdis.noaa.gov/GOES19/ABI/SECTOR/cgl/GEOCOLOR/";
const stampFmt = new Intl.DateTimeFormat("en-CA", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZone: "America/Toronto", timeZoneName: "short" });
const stamp = (f) => { const [, y, d, h, m] = f.match(/^(\d{4})(\d{3})(\d{2})(\d{2})_/); return stampFmt.format(new Date(Date.UTC(+y, 0, +d, +h, +m))); };
const load = (f) => { const im = new Image(); im.src = FEED + f; return im.decode(); };

export default function Satellite() {
  const [ref, near] = useNear("200px"), [frames, setFrames] = useState([]), [i, setI] = useState(-1), [playing, setPlaying] = useState(false), [msg, setMsg] = useState("Loading satellite observations…");
  const token = useRef(0);
  const show = useCallback(async (list, k) => {
    const my = ++token.current;
    try { await load(list[k]); if (my === token.current) { setI(k); setMsg(""); } return my === token.current; }
    catch { if (my === token.current) { setPlaying(false); setMsg("This satellite frame couldn't load."); } return false; }
  }, []);
  const start = useCallback(async () => {
    setMsg("Loading satellite observations…");
    try {
      const r = await fetch(FEED, { cache: "no-cache" }); if (!r.ok) throw new Error(r.status);
      const all = [...new Set((await r.text()).match(/\d{11}_GOES19-ABI-cgl-GEOCOLOR-1200x1200\.jpg/g) || [])].sort().slice(-13).filter((_, k, a) => (a.length - 1 - k) % 2 === 0);
      if (!all.length) throw new Error("no frames");
      setFrames(all); await show(all, all.length - 1);
    } catch { setMsg("Satellite imagery couldn't load."); }
  }, [show]);
  useEffect(() => { if (near) start(); return () => { token.current++; }; }, [near, start]);
  useEffect(() => {
    if (!playing || i < 0) return;
    const id = setTimeout(() => show(frames, (i + 1) % frames.length), i === frames.length - 1 ? 1300 : 620);
    return () => clearTimeout(id);
  }, [playing, i, frames, show]);
  return (
    <section className="block sat" ref={ref}>
      <div className="head"><h2>From space, right now</h2><p className="body">Real cloud over the Great Lakes, seen by NOAA's GOES-19 satellite.</p></div>
      <figure>
        {i >= 0 ? <img src={FEED + frames[i]} alt={`Satellite view of the Great Lakes, ${stamp(frames[i])}`} width="1200" height="1200" /> : <div className="blank" />}
        <figcaption>
          <button type="button" className="icon-btn" disabled={frames.length < 2} onClick={() => setPlaying((v) => !v)} aria-label={playing ? "Pause" : "Play"}><Icon name={playing ? "pause" : "play"} /></button>
          <input type="range" min="0" max={Math.max(1, frames.length - 1)} value={Math.max(0, i)} disabled={frames.length < 2} aria-label="Satellite observation time" aria-valuetext={i >= 0 ? stamp(frames[i]) : undefined} onChange={(e) => { setPlaying(false); show(frames, +e.target.value); }} />
          <span role={playing ? undefined : "status"}>{msg || stamp(frames[i])}{!frames.length && /couldn't/.test(msg) && <button type="button" className="text-btn" onClick={start}> Try again</button>}</span>
        </figcaption>
      </figure>
      <p className="note"><a href="https://www.star.nesdis.noaa.gov/GOES/sector_band.php?band=GEOCOLOR&sat=G19&sector=cgl" target="_blank" rel="noopener">GeoColor imagery from CIRA / NOAA</a></p>
    </section>
  );
}
