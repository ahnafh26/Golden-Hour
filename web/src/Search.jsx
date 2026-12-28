import { useEffect, useRef, useState } from "react";
import Glass from "./Glass";
import { Icon } from "./ui";
import { inGrid } from "./lib/forecast";

async function find(v, night, signal) {
  const g = night.grid, json = (u) => fetch(u, { signal }).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
  const local = night.spots.filter((s) => s.name.toLowerCase().includes(v.toLowerCase())).slice(0, 3).map((s) => ({ name: s.name, sub: "Sunset spot", kind: "spot", lat: s.lat, lon: s.lon }));
  const towns = json(`https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(v)}&count=10&language=en&format=json`)
    .then((j) => (j.results || []).map((x) => ({ name: x.name, sub: [x.admin1, x.country_code === "CA" ? "" : x.country].filter(Boolean).join(", "), kind: "town", lat: x.latitude, lon: x.longitude, off: !inGrid(g, x.latitude, x.longitude) })));
  const addresses = json(`https://photon.komoot.io/api/?q=${encodeURIComponent(v)}&limit=6&lang=en&bbox=-95.2,41.6,-74.3,52.0`)
    .then((j) => (j.features || []).map((f) => {
      const pr = f.properties || {}, [lon, lat] = f.geometry.coordinates;
      return { name: [pr.housenumber, pr.street].filter(Boolean).join(" ") || pr.name || "", sub: [pr.housenumber || pr.street ? pr.city || pr.district : "", pr.state].filter(Boolean).join(", "),
        kind: pr.housenumber ? "address" : "town", lat, lon, off: !inGrid(g, lat, lon) };
    }).filter((x) => x.name));
  const [t, a] = await Promise.allSettled([towns, addresses]);
  const remote = t.value || [], addr = a.value || [], merged = /\d/.test(v) ? [...addr, ...remote] : [...remote, ...addr], seen = new Set();
  const uniq = merged.filter((x) => { const k = `${x.name.toLowerCase()}|${x.lat.toFixed(1)}|${x.lon.toFixed(1)}`; if (seen.has(k)) return false; seen.add(k); return true; });
  const rank = (x) => (x.off ? 2 : 0) + (/ontario|sunset spot/i.test(x.sub || "") ? 0 : 1);
  const items = [...local, ...uniq].sort((x, y) => rank(x) - rank(y)).slice(0, 7);
  return { items, msg: items.length ? "" : t.status === "rejected" && a.status === "rejected" ? "Search is offline. Try “Use my location”." : "No matches. Try a nearby town." };
}

export default function Search({ night, onPick, autoFocus, error }) {
  const [q, setQ] = useState(""), [res, setRes] = useState({ items: [], msg: "" }), [on, setOn] = useState(-1), [err, setErr] = useState(""), [locating, setLocating] = useState(false);
  const input = useRef(null);
  useEffect(() => { if (autoFocus) input.current?.focus({ preventScroll: true }); }, [autoFocus]);
  useEffect(() => {
    const v = q.trim(); if (v.length < 2) { setRes({ items: [], msg: "" }); return; }
    const c = new AbortController();
    const timer = setTimeout(() => find(v, night, c.signal).then((r) => { if (!c.signal.aborted) { setRes(r); setOn(r.items.findIndex((x) => !x.off)); } }), 200);
    return () => { clearTimeout(timer); c.abort(); };
  }, [q, night]);
  const { items, msg } = res, open = items.length > 0 || !!msg;
  const key = (e) => {
    if (e.key === "Escape" && open) { e.preventDefault(); e.stopPropagation(); setRes({ items: [], msg: "" }); return; }
    if (!items.length) return;
    const move = (d) => { e.preventDefault(); let i = on; for (let k = 0; k < items.length; k++) { i = (i + d + items.length) % items.length; if (!items[i].off) break; } setOn(i); };
    if (e.key === "ArrowDown") move(1); else if (e.key === "ArrowUp") move(-1);
    else if (e.key === "Enter" && items[on] && !items[on].off) { e.preventDefault(); onPick(items[on]); }
  };
  const locate = () => {
    if (!navigator.geolocation) { setErr("Your browser can't share location. Type a town instead."); return; }
    setLocating(true); setErr("");
    navigator.geolocation.getCurrentPosition(
      (p) => { setLocating(false); onPick({ name: "Your location", sub: "", kind: "gps", lat: p.coords.latitude, lon: p.coords.longitude }); },
      (e) => { setLocating(false); setErr(e.code === 1 ? "Location permission was denied. Type a town instead." : "Couldn't get your location. Type a town instead."); }, { timeout: 10000 });
  };
  return (
    <div className="search">
      <Glass radius={30} height={60}>
        <div className="search-bar">
          <Icon name="search" />
          <input ref={input} value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={key} placeholder="Town or address" autoComplete="off" spellCheck={false}
            aria-label="Search a place in Ontario" role="combobox" aria-autocomplete="list" aria-expanded={open} aria-controls="matches" aria-activedescendant={on >= 0 && open ? `opt-${on}` : undefined} />
          <button type="button" className="icon-btn gold" onClick={locate} aria-label="Use my location" title="Use my location" data-busy={locating || undefined}><Icon name="locate" /></button>
        </div>
      </Glass>
      <ul className="matches" id="matches" role="listbox" aria-label="Matching places" hidden={!open}>
        {items.map((it, i) => (
          <li key={i} id={`opt-${i}`} role="option" aria-selected={i === on} aria-disabled={!!it.off} onPointerDown={(e) => e.preventDefault()} onClick={() => !it.off && onPick(it)}>
            <span>{it.name}</span><small>{it.off ? "Outside forecast area" : it.sub}</small>
          </li>))}
        {msg && <li role="option" aria-disabled="true" aria-selected="false"><span>{msg}</span></li>}
      </ul>
      <p className="err" role="status">{err || error || (locating ? "Finding your location…" : "")}</p>
    </div>
  );
}
