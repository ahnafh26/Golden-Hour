import { useEffect, useRef, useState } from "react";
import { dress, maplibregl, STYLE } from "./lib/map";

// A compass laid over the real map around the viewing spot. North is up, so map and compass agree.
const R = 160, C = 180;
const at = (deg, r) => { const a = ((deg - 90) * Math.PI) / 180; return [C + r * Math.cos(a), C + r * Math.sin(a)]; };
const arc = (a, b, r) => { const [x0, y0] = at(a, r), [x1, y1] = at(b, r); return `M${x0} ${y0} A${r} ${r} 0 ${b - a > 180 ? 1 : 0} 1 ${x1} ${y1}`; };
export default function LookMap({ place, az, summer, winter }) {
  const el = useRef(null), [bad, setBad] = useState(false);
  useEffect(() => {
    let m; try { m = new maplibregl.Map({ container: el.current, style: STYLE, center: [place.lon, place.lat], zoom: 12.4, interactive: false, attributionControl: false }); } catch { setBad(true); return; }
    m.getCanvas().tabIndex = -1; m.setMissingStyleImageResolver((id) => { if (!m.hasImage(id)) m.addImage(id, { width: 1, height: 1, data: new Uint8Array(4) }); });
    m.once("style.load", () => {
      dress(m);
      // the dot sits on this place, so its own label would be hidden underneath
      for (const l of m.getStyle().layers) if (/^place_/.test(l.id)) m.setPaintProperty(l.id, "text-opacity", ["case", ["in", ["coalesce", ["get", "name"], "~"], ["literal", place.name]], 0, 1]);
    });
    return () => m.remove();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const [sx, sy] = at(az, R), [ax, ay] = at(az - 9, R - 10), [bx, by] = at(az + 9, R - 10);
  return (
    <figure className="look-map">
      <div ref={el} className="look-tiles" aria-hidden="true" data-bad={bad || undefined} />
      <svg viewBox="0 0 360 360" role="img" aria-label={`Compass over a map of ${place.name}. The sun sets at ${Math.round(az)} degrees.`}>
        <defs>
          <radialGradient id="lk-ray" gradientUnits="userSpaceOnUse" cx={C} cy={C} r={R}><stop stopColor="#ffd68a" stopOpacity=".05" /><stop offset="1" stopColor="#ffb35c" stopOpacity=".75" /></radialGradient>
          <radialGradient id="lk-sun"><stop stopColor="#ffd68a" stopOpacity=".9" /><stop offset="1" stopColor="#ff9a4a" stopOpacity="0" /></radialGradient>
        </defs>
        <circle cx={C} cy={C} r={R} fill="none" stroke="#000" strokeOpacity=".72" strokeWidth="26" />
        {Array.from({ length: 72 }, (_, i) => i * 5).map((d) => { const [x0, y0] = at(d, R + 10), [x1, y1] = at(d, R + (d % 30 ? 6 : 1)); return d % 90 === 0 ? null : <path key={d} d={`M${x0} ${y0} L${x1} ${y1}`} stroke="#fff" strokeOpacity={d % 30 ? 0.3 : 0.65} />; })}
        {["N", "E", "S", "W"].map((n, i) => { const [x, y] = at(i * 90, R); return <text key={n} x={x} y={y} textAnchor="middle" dominantBaseline="central" className={n === "N" ? "n" : undefined}>{n}</text>; })}
        <path d={arc(winter, summer, R - 10)} fill="none" stroke="#dcb884" strokeWidth="2" strokeLinecap="round" opacity=".8" />
        <path d={`M${C} ${C} L${ax} ${ay} A${R - 10} ${R - 10} 0 0 1 ${bx} ${by} Z`} fill="url(#lk-ray)" />
        <path d={`M${C} ${C} L${sx} ${sy}`} stroke="#ffe0b0" strokeWidth="2" />
        <circle cx={sx} cy={sy} r="24" fill="url(#lk-sun)" /><circle cx={sx} cy={sy} r="9" fill="#fff0d2" />
        <circle cx={C} cy={C} r="7" fill="#fff" stroke="#000" strokeWidth="2.5" />
      </svg>
      <figcaption><a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a> <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap</a></figcaption>
    </figure>
  );
}
