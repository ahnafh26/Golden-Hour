import { useEffect, useRef, useState } from "react";
import Glass from "./Glass";
import { Icon } from "./ui";
import { inGrid } from "./lib/forecast";
import { findPlaces, resolvePlace, split } from "./lib/places";

const EMPTY = { q: "", items: [], msg: "", busy: false };
const same = (a, b) => a && b && a.name === b.name && a.sub === b.sub;

const Name = ({ name, q }) => { const [a, b, c] = split(name, q); return <span className="nm">{a}{b && <b>{b}</b>}{c}</span>; };

// real things to try, shown one at a time in the empty box
const HINTS = ["Town or address", "Try Tobermory", "Try Scarborough Bluffs", "Try 100 Queen St W", "Try Killarney", "Try Thunder Bay"];
function useHint(on) {
  const [i, setI] = useState(0);
  useEffect(() => { if (!on || matchMedia("(prefers-reduced-motion: reduce)").matches) return; const t = setInterval(() => { if (!document.hidden) setI((x) => (x + 1) % HINTS.length); }, 3200); return () => clearInterval(t); }, [on]);
  return HINTS[i];
}

export default function Search({ night, onPick, autoFocus, error, hints }) {
  const [q, setQ] = useState(""), [res, setRes] = useState(EMPTY), [chosen, setChosen] = useState(null), [err, setErr] = useState(""), [locating, setLocating] = useState(false), [finding, setFinding] = useState(false);
  const input = useRef(null), lookup = useRef(null);
  useEffect(() => { if (autoFocus) input.current?.focus({ preventScroll: true }); }, [autoFocus]);
  useEffect(() => {
    const v = q.trim(); setChosen(null); setErr(""); if (v.length < 2) { setRes(EMPTY); return; }
    const c = new AbortController();
    // keep the last list on screen until there is something newer, so it doesn't blink on every letter
    const timer = setTimeout(() => findPlaces(v, night, c.signal, (r) => setRes((old) => (r.busy && !r.items.length ? { ...old, busy: true } : r))), 200);
    return () => { clearTimeout(timer); c.abort(); };
  }, [q, night]);
  useEffect(() => () => { lookup.current?.abort(); setFinding(false); }, [q]);
  const choose = async (it) => {
    lookup.current?.abort(); const c = (lookup.current = new AbortController());
    setErr(""); setFinding(!!it.magicKey);
    try {
      const p = await resolvePlace(it, c.signal); if (c.signal.aborted) return;
      if (inGrid(night.grid, p.lat, p.lon)) onPick(p); else setErr("That place is outside the forecast area.");
    } catch { if (!c.signal.aborted) setErr("Couldn't look up that address. Try again, or type your town."); }
    if (!c.signal.aborted) setFinding(false);
  };
  const hint = useHint(!!hints && !q);
  const { items, msg, busy } = res, open = items.length > 0 || !!msg || busy, fresh = res.q === q.trim();
  // your highlighted row stays yours when more results arrive
  const kept = items.findIndex((x) => same(x, chosen)), on = kept >= 0 ? kept : items.findIndex((x) => !x.off);
  const key = (e) => {
    if (e.key === "Escape" && open) { e.preventDefault(); e.stopPropagation(); setRes(EMPTY); return; }
    if (!items.length) return;
    const move = (d) => { e.preventDefault(); let i = on; for (let k = 0; k < items.length; k++) { i = (i + d + items.length) % items.length; if (!items[i].off) break; } setChosen(items[i]); };
    if (e.key === "ArrowDown") move(1); else if (e.key === "ArrowUp") move(-1);
    else if (e.key === "Enter" && fresh && items[on] && !items[on].off) { e.preventDefault(); choose(items[on]); }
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
          <span className="ask">{!q && <i key={hint} aria-hidden="true">{hint}</i>}
          <input ref={input} value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={key} autoComplete="off" spellCheck={false}
            aria-label="Search a place in Ontario" role="combobox" aria-autocomplete="list" aria-expanded={open} aria-controls="matches" aria-activedescendant={on >= 0 && open ? `opt-${on}` : undefined} /></span>
          <button type="button" className="icon-btn gold" onClick={locate} aria-label="Use my location" title="Use my location" data-busy={locating || undefined}><Icon name="locate" /></button>
        </div>
      </Glass>
      <ul className="matches" id="matches" role="listbox" aria-label="Matching places" hidden={!open}>
        {items.map((it, i) => (
          <li key={i} id={`opt-${i}`} role="option" aria-selected={i === on} aria-disabled={!!it.off} onPointerDown={(e) => e.preventDefault()} onClick={() => !it.off && choose(it)}>
            <Icon name={it.kind === "spot" ? "sun" : "pin"} size={20} />
            <span><Name name={it.name} q={res.q} /><small>{it.off ? "Outside forecast area" : it.sub}</small></span>
          </li>))}
        {(msg || (busy && !items.length)) && <li className="note-row" role="option" aria-disabled="true" aria-selected="false"><span>{msg || "Searching…"}</span></li>}
        {items.some((x) => x.magicKey) && <li className="credit" role="presentation">Powered by Esri</li>}
      </ul>
      <p className="err" role="status">{err || error || (locating ? "Finding your location…" : finding ? "Finding that address…" : "")}</p>
    </div>
  );
}
