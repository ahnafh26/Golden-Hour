import { useEffect, useMemo, useRef, useState } from "react";
import RubberSegment from "../bits/RubberSegment";
import { SpotRow } from "../ui";
import { chanceAt } from "../lib/grid";
import { dress, maplibregl, showChance, STYLE, townOdds } from "../lib/map";
import { chanceCss, LEGEND, TOP } from "../lib/scale";
import { bearing, dayName, destination, hm, km, sunTimes, verdict } from "../lib/forecast";

const SEG = { trackColor: "rgb(255 255 255 / .09)", thumbColor: "#f3e3cb", activeTextColor: "#1a130b", textColor: "#fff" };
export default function Spots({ place, night, nights, idx, pickNight, spots, pick, wide, reduced }) {
  const el = useRef(null), tip = useRef(null), panel = useRef(null), towns = useRef(null), nightRef = useRef(night), map = useRef(null), marks = useRef([]), [ready, setReady] = useState(false), [made, setMade] = useState(false), [bad, setBad] = useState(false);
  const [R, setR] = useState(place ? "250" : "all"), [sel, setSel] = useState(null);
  const list = useMemo(() => spots.map((s) => ({ ...s, d: place ? km(place.lat, place.lon, s.lat, s.lon) : 0 })).filter((s) => !place || R === "all" || s.d <= +R).sort((a, b) => b.p - a.p), [spots, place, R]);
  const picked = sel && spots.find((s) => s.name === sel);

  nightRef.current = night;
  useEffect(() => {
    let m;
    try { m = new maplibregl.Map({ container: el.current, style: STYLE, ...(place ? { center: [place.lon, place.lat], zoom: 6.8 } : { bounds: [[-83.4, 41.8], [-75.2, 46.9]] }), fitBoundsOptions: { padding: wide ? { left: 580, right: 60, top: 90, bottom: 70 } : { left: 16, right: 16, top: 70, bottom: 70 } }, maxPitch: 60, maxZoom: 17, attributionControl: { compact: true } }); }
    catch { setBad(true); return; }
    map.current = m; setMade(true); // pins go on straight away; colours wait for the style
    if (place && wide) m.setPadding({ left: 420 });
    m.once("style.load", () => { dress(m); towns.current = townOdds(m, () => nightRef.current, place?.name); setReady(true); });
    m.setMissingStyleImageResolver((id) => { if (!m.hasImage(id)) m.addImage(id, { width: 1, height: 1, data: new Uint8Array(4) }); });
    m.once("idle", () => el.current?.querySelector(".maplibregl-ctrl-attrib")?.classList.remove("maplibregl-compact-show"));
    m.on("click", (e) => { if (e.originalEvent.target === m.getCanvas()) setSel(null); });
    if (wide) m.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "bottom-right");
    const read = (e) => { // the chance under the pointer
      const v = e.originalEvent.target === m.getCanvas() ? chanceAt(nightRef.current, e.lngLat.lat, e.lngLat.lng) : null, t = tip.current;
      if (!t) return;
      t.toggleAttribute("data-on", v != null);
      if (v != null) { t.textContent = `${Math.round(v)}%`; t.style.setProperty("--c", chanceCss(v / 100)); t.style.transform = `translate(${e.point.x}px, ${e.point.y}px)`; }
    };
    const hide = () => tip.current?.removeAttribute("data-on");
    m.on("mousemove", read); m.on("click", read); m.on("mouseout", hide); m.on("movestart", hide);
    return () => { m.remove(); map.current = null; };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { // forecast colours over the whole province
    const m = map.current; if (!ready || !m) return;
    showChance(m, night); towns.current?.();
  }, [ready, night]);
  useEffect(() => { // your place, and a beam toward the sunset
    const m = map.current; if (!ready || !m || !place) return;
    const az = sunTimes(place.lat, place.lon, night.date).az, [la, lo] = destination(place.lat, place.lon, az, 180);
    const data = { type: "Feature", geometry: { type: "LineString", coordinates: [[place.lon, place.lat], [lo, la]] } };
    if (m.getSource("beam")) m.getSource("beam").setData(data);
    else { m.addSource("beam", { type: "geojson", data, lineMetrics: true }); m.addLayer({ id: "beam", type: "line", source: "beam", layout: { "line-cap": "round" }, paint: { "line-width": 5, "line-gradient": ["interpolate", ["linear"], ["line-progress"], 0, "#fff", 1, "rgba(255,170,90,0)"] } }); }
    const n = document.createElement("div"); n.className = "you"; n.textContent = place.name; const mk = new maplibregl.Marker({ element: n, anchor: "top", offset: [0, -7] }).setLngLat([place.lon, place.lat]).addTo(m);
    return () => mk.remove();
  }, [ready, place, night]);
  useEffect(() => { // glowing pins; when they crowd together only the best keeps its label
    const m = map.current; if (!made || !m) return;
    marks.current = list.map((s) => {
      const b = document.createElement("button"); b.type = "button"; b.className = "glow-pin"; b.style.setProperty("--c", chanceCss(s.p));
      b.setAttribute("aria-label", `${s.name}, ${Math.round(s.p * 100)} percent`); b.innerHTML = `<i></i><span><u></u>${Math.round(s.p * 100)}%</span>`;
      b.onclick = (e) => { e.stopPropagation(); setSel(s.name); };
      return { s, b, mk: new maplibregl.Marker({ element: b }).setLngLat([s.lon, s.lat]).addTo(m) };
    });
    const tidy = () => { const kept = []; for (const { s, b } of marks.current) { const p = m.project([s.lon, s.lat]), hit = kept.some((q) => Math.abs(q.x - p.x) < 52 && Math.abs(q.y - p.y) < 38); b.toggleAttribute("data-mini", hit); b.style.zIndex = hit ? 0 : 1; if (!hit) kept.push(p); } };
    tidy(); m.on("move", tidy);
    return () => { m.off("move", tidy); marks.current.forEach(({ mk }) => mk.remove()); };
  }, [made, list]);
  useEffect(() => {
    marks.current.forEach(({ s, b }) => b.toggleAttribute("data-on", s.name === sel));
    if (picked && map.current) map.current.flyTo({ center: [picked.lon, picked.lat], zoom: Math.max(8, map.current.getZoom()), pitch: 40, duration: reduced ? 0 : 1600, padding: wide ? { left: 420 } : { bottom: 60 } });
    if (picked && !wide) panel.current?.scrollIntoView({ block: "start", behavior: reduced ? "auto" : "smooth" }); // bring the details above the nav, map still in view
  }, [sel, made]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="spots">
      <div className="map-wrap"><div ref={el} className="map" /><div ref={tip} className="tip" aria-hidden="true" /></div>
      {bad && <p className="map-bad">The map couldn't load. The list still works.</p>}
      <aside ref={panel} className="panel" aria-label="Sunset spots">
        <h1>{place ? `Near ${place.name}` : "Sunset spots"}</h1>
        <div className="seg-row">
          <RubberSegment {...SEG} radius={22} size="lg" aria-label="Forecast evening" value={night.date} onChange={(d) => pickNight(nights.findIndex((n) => n.date === d))} items={nights.map((n) => ({ value: n.date, label: dayName(n.date) }))} />
          {place && <RubberSegment {...SEG} radius={22} size="lg" aria-label="Distance" value={R} onChange={setR} items={[{ value: "50", label: "50 km" }, { value: "100", label: "100" }, { value: "250", label: "250" }, { value: "all", label: "All" }]} />}
        </div>
        {picked ? (
          <div className="picked">
            <button type="button" className="text-btn" onClick={() => setSel(null)}>All spots</button>
            <h2>{picked.name}</h2><p className="pick-p" style={{ "--c": chanceCss(picked.p) }}>{Math.round(picked.p * 100)}%</p>
            <p className="body">{verdict(picked.p)}. Sunset {hm(sunTimes(picked.lat, picked.lon, night.date).set)}{place ? `, ${Math.round(km(place.lat, place.lon, picked.lat, picked.lon))} km ${bearing(place.lat, place.lon, picked.lat, picked.lon)} of ${place.name}` : ""}.</p>
            <div className="btns"><button type="button" className="btn solid" onClick={() => pick({ name: picked.name, sub: "Sunset spot", kind: "spot", lat: picked.lat, lon: picked.lon })}>See forecast</button>
              <a className="btn" href={`https://www.openstreetmap.org/?mlat=${picked.lat}&mlon=${picked.lon}#map=13/${picked.lat}/${picked.lon}`} target="_blank" rel="noopener">Open in maps</a></div>
          </div>
        ) : list.length ? <div className="rows">{list.map((s) => <SpotRow key={s.name} name={s.name} p={s.p} sub={place ? s.d < 1 ? "Right here" : `${Math.round(s.d)} km ${bearing(place.lat, place.lon, s.lat, s.lon)}` : `Sunset ${hm(sunTimes(s.lat, s.lon, night.date).set)}`} onClick={() => setSel(s.name)} />)}</div>
          : <p className="note">No listed sunset spots within {R} km. Try a wider distance.</p>}
        <p className="fine">Listed viewpoints with an open view west. {place ? "Distances are straight-line. " : ""}Differences under about 8 points are noise. Map colour shows the chance before any satellite update. Tap or hover anywhere to read it.</p>
      </aside>
      <div className="legend"><b>Chance of a good sunset</b><i style={{ background: LEGEND }} /><p>{[0, 25, 50, 70].map((v) => <span key={v} style={{ left: `${(v / TOP) * 100}%` }}>{v}%</span>)}</p></div>
    </div>
  );
}
