import { Component, lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion, MotionConfig } from "motion/react";
import Sky from "./Sky";
import Footer, { REPO } from "./Footer";
import Glass from "./Glass";
import { Dialog, Icon, useMedia } from "./ui";
import Search from "./Search";
import Home from "./screens/Home";
import Forecast from "./screens/Forecast";
import Accuracy from "./screens/Accuracy";
import How from "./screens/How";
import { ageHours, dayName, hashOf, isPrecise, longDate, lookup, parseHash, shortDate, spotsFor, upcoming, whenText } from "./lib/forecast";

const Spots = lazy(() => import("./screens/Spots"));
const TABS = [["top", "Forecast", "sun"], ["spots", "Spots", "pin"], ["accuracy", "Accuracy", "chart"], ["how", "How", "info"]];
const get = (url) => fetch(url, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
const readScreen = () => { const s = new URLSearchParams(location.search).get("screen"); return s === "spotsCard" ? "spots" : TABS.some(([k]) => k === s) ? s : "top"; };

const RKEY = "gh.recent";
const readRecent = () => { try { return JSON.parse(localStorage.getItem(RKEY) || "[]").filter((p) => p && isFinite(p.lat) && isFinite(p.lon) && p.name); } catch { return []; } };
function addRecent(p) {
  if (p.kind === "gps" || p.temporary) return; // don't keep a gps fix or a looked-up address around, even locally
  const k = (x) => `${x.name}|${(+x.lat).toFixed(2)}|${(+x.lon).toFixed(2)}`;
  const list = [{ name: p.name, sub: p.sub || "", kind: p.kind || "town", lat: p.lat, lon: p.lon }, ...readRecent().filter((x) => k(x) !== k(p))].slice(0, 4);
  try { localStorage.setItem(RKEY, JSON.stringify(list)); } catch { /* storage blocked */ }
}

// one broken screen shouldn't blank the whole app
class Guard extends Component {
  state = { bad: false };
  static getDerivedStateFromError() { return { bad: true }; }
  render() { return this.state.bad ? <div className="center"><p role="alert">Something went wrong on this screen.</p><button className="btn" onClick={() => location.reload()}>Reload</button></div> : this.props.children; }
}

export default function App() {
  const reduced = useMedia("(prefers-reduced-motion: reduce)"), wide = useMedia("(min-width: 900px)");
  const [data, setData] = useState(null), [now, setNow] = useState(null), [rays, setRays] = useState(undefined), [analogs, setAnalogs] = useState(undefined);
  const [failed, setFailed] = useState(false);
  const [place, setPlace] = useState(null), [idx, setIdx] = useState(0), [screen, setScreen] = useState(readScreen);
  const [t, setT] = useState(0), [searching, setSearching] = useState(false), [err, setErr] = useState(""), [toast, setToast] = useState("");
  const [recent, setRecent] = useState(readRecent);
  const main = useRef(null);

  const nights = useMemo(() => (data ? upcoming(data) : []), [data]);
  const ctx = useMemo(() => ({ data, now, rays }), [data, now, rays]);
  const night = nights[idx] || nights[0];
  const f = place && night ? lookup(ctx, night, place.lat, place.lon) : null;
  const spots = useMemo(() => (night ? spotsFor(ctx, night) : []), [ctx, night]);
  const best = useMemo(() => [...spots].sort((a, b) => b.p - a.p), [spots]);

  const say = useCallback((m) => setToast(m), []);
  useEffect(() => { if (!toast) return; const id = setTimeout(() => setToast(""), 3400); return () => clearTimeout(id); }, [toast]);

  // open the place in the address bar (or home), used on load and on back/forward
  const fromUrl = useCallback((list, c) => {
    const p = parseHash(location.hash);
    setScreen(readScreen());
    if (!p || !lookup(c, list[0], p.lat, p.lon)) { setPlace(null); setIdx(0); if (p) setErr("That spot is outside the forecast area (Ontario, out to Thunder Bay)."); return; }
    const i = p.date ? list.findIndex((n) => n.date === p.date) : 0;
    if (i < 0) say("That evening has passed. Showing the newest forecast.");
    setPlace({ ...p, ...(history.state?.p || {}) }); setIdx(Math.max(0, i));
  }, [say]);
  useEffect(() => {
    (async () => {
      const [d, n] = await Promise.all([get("data.json"), get("nowcast.json")]);
      if (!d) { setFailed(true); return; }
      const list = upcoming(d); setNow(n); setData(d);
      if (list.length) fromUrl(list, { data: d, now: n });
      const [r, a] = await Promise.all([get(`rays.json?v=${encodeURIComponent(d.version || "")}`), get("analogs.json")]);
      setRays(r); setAnalogs(a);
    })();
  }, [fromUrl]);
  useEffect(() => { const pop = () => nights.length && fromUrl(nights, ctx); addEventListener("popstate", pop); return () => removeEventListener("popstate", pop); }, [nights, ctx, fromUrl]);
  // coming back to an open tab in the evening: pick up the satellite update without a reload
  useEffect(() => {
    let checked = Date.now();
    const f = async () => { if (document.hidden || Date.now() - checked < 3e5) return; checked = Date.now(); const v = await get("nowcast.json"); if (v) setNow((o) => (o && o.issued === v.issued ? o : v)); };
    document.addEventListener("visibilitychange", f); return () => document.removeEventListener("visibilitychange", f);
  }, []);
  useEffect(() => { document.title = place ? `${place.name} · Golden Hour` : "Golden Hour"; }, [place]);

  const url = (scr, p) => `${location.pathname}${scr === "top" ? "" : `?screen=${scr}`}${p ? hashOf(p) : ""}`;
  const go = (scr) => {
    if (scr === screen) { scrollTo({ top: 0, behavior: reduced ? "auto" : "smooth" }); return; }
    history.pushState({ p: place }, "", url(scr, place)); setScreen(scr); scrollTo(0, 0);
    requestAnimationFrame(() => main.current?.focus({ preventScroll: true }));
  };
  const pick = (p) => {
    if (!lookup(ctx, nights[0], p.lat, p.lon)) { setErr("That spot is outside the forecast area (Ontario, out to Thunder Bay)."); return; }
    const next = { ...p, date: night.date }; setErr(""); setSearching(false); setPlace(next); setScreen("top"); addRecent(next); setRecent(readRecent());
    history.pushState({ p: next }, "", url("top", next)); scrollTo(0, 0);
  };
  const home = () => { if (place || screen !== "top") history.pushState({}, "", location.pathname); setPlace(null); setScreen("top"); setIdx(0); scrollTo(0, 0); };
  const pickNight = (i) => { setIdx(i); if (place) { const p = { ...place, date: nights[i].date }; setPlace(p); history.replaceState({ p }, "", url(screen, p)); } };
  const movePin = (lat, lon) => { const p = { ...place, lat, lon, kind: "pin" }; if (!lookup(ctx, night, lat, lon)) { say("That point is outside the forecast area."); return; } setPlace(p); history.replaceState({ p }, "", url(screen, p)); };
  const share = async () => {
    // a shared link never carries someone's exact position: it points at the middle of the forecast area instead
    const precise = isPrecise(place), p = precise && f ? { name: "Shared area", lat: f.cell.lat, lon: f.cell.lon, date: night.date } : { ...place, date: night.date };
    const link = location.origin + location.pathname + hashOf(p);
    const when = dayName(night.date) === "Tonight" ? "tonight" : longDate(night.date);
    if (navigator.share && matchMedia("(pointer: coarse)").matches) {
      try { await navigator.share({ title: "Golden Hour", text: f ? `${precise ? "" : place.name + ": "}${Math.round(f.p * 100)}% chance of a good sunset, ${when}` : "Sunset forecast", url: link }); } catch { /* cancelled */ }
      return;
    }
    try { await navigator.clipboard.writeText(link); say(precise ? "Link copied. It shows the forecast area, not your exact spot." : "Forecast link copied"); }
    catch { say("Couldn't copy the link. Copy it from the address bar."); }
  };
  const report = () => {
    if (!f) return `${REPO}/issues/new?labels=sunset-report&title=sunset%20report`;
    const body = `date: ${night.date}\nweather point: ${f.cell.lat.toFixed(2)}, ${f.cell.lon.toFixed(2)} (~${f.cell.km} km grid point, not an exact location)\nforecast: ${Math.round(f.p * 100)}% (version ${data.version || "?"})\n\nwhat did you see? (delete the rest)\n- great / good / okay / dull / couldn't see (cloud, blocked view)\n\nphoto link (optional):`;
    return `${REPO}/issues/new?labels=sunset-report&title=${encodeURIComponent(`sunset report ${night.date}`)}&body=${encodeURIComponent(body)}`;
  };

  const sky = f || (best[0] && lookup(ctx, night, best[0].lat, best[0].lon));
  const skyP = f ? f.p : best[0]?.p ?? 0.4;
  const tall = screen === "top";
  const old = data && ageHours(data) > 30;
  const body = failed ? <div className="center"><p role="alert">Couldn't load the forecast. Check your connection.</p><button className="btn" onClick={() => location.reload()}>Try again</button></div>
    : !data ? <div className="center"><p role="status">Loading the forecast…</p></div>
    : !night ? <div className="center"><p role="alert">The forecast is out of date (last updated {whenText(data)}). It will return after the next successful update.</p></div>
    : screen === "spots" ? <Suspense fallback={<div className="center"><p role="status">Loading the map…</p></div>}><Spots {...{ place, night, nights, idx, pickNight, spots, pick, wide, reduced }} /></Suspense>
    : screen === "accuracy" ? <Accuracy reduced={reduced} />
    : screen === "how" ? <How data={data} />
    : place ? <Forecast key={`${place.name}|${place.lat.toFixed(2)}`} {...{ ctx, analogs, place, night, nights, idx, pickNight, f, t, setT, spots, pick, go, movePin, reduced, wide }} />
    : <Home {...{ night, best, pick, recent, ctx, err, go }} onClear={() => { try { localStorage.removeItem(RKEY); } catch { /* storage blocked */ } setRecent([]); }} />;

  const toPrivacy = () => {
    if (screen !== "how") go("how");
    let tries = 0; // the page fades in first, so wait for the section to exist
    const find = () => { const el = document.getElementById("privacy"); if (el) { el.scrollIntoView({ behavior: "instant", block: "start" }); el.focus({ preventScroll: true }); } else if (tries++ < 60) requestAnimationFrame(find); };
    setTimeout(find, screen === "how" ? 0 : 200);
  };
  const nav = (
    <nav className="nav" aria-label="Sections">
      <Glass radius={32} width={wide ? 84 : "100%"} height={wide ? 324 : 68} dark={wide ? 0.3 : 0.6}>
        <div className="nav-in">
          {TABS.map(([k, label, icon]) => (
            <a key={k} href={url(k, place)} aria-current={screen === k ? "page" : undefined} onClick={(e) => { if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return; e.preventDefault(); if (nights.length) go(k); }}>
              {screen === k && <motion.i layoutId="nav-on" transition={{ type: "spring", stiffness: 420, damping: 34 }} />}
              <Icon name={icon} size={24} /><span>{label}</span>
            </a>))}
        </div>
      </Glass>
    </nav>
  );
  return (
    <MotionConfig reducedMotion="user">
      <div className="app" data-screen={screen} data-place={place ? "" : undefined}>
        {screen !== "spots" && (
          <div className="scene" data-tall={tall || undefined}>
            <Sky t={place && tall ? t : tall ? -7 : 14} p={skyP} high={sky ? sky.hm / 100 : 0.5} low={sky && place ? Math.max(sky.ls, sky.lo) / 100 : 0} sunX={wide && place ? 0.771 : wide ? 0.7 : 0.5} reduced={reduced} shore={tall && !place} />
          </div>)}
        <header className="top">
          <div className="where">
            {place && screen === "top" ? <><h1>{place.name}</h1><p>{wide ? longDate(night.date) : `${dayName(night.date)}, ${shortDate(night.date)}`}</p></> : <button type="button" className="brand" onClick={home}><img src="/icon.svg" alt="" width="30" height="30" />Golden Hour</button>}
          </div>
          <div className="acts">
            {place && screen === "top" && <button type="button" className="icon-btn" onClick={home} aria-label="Golden Hour home" title="Home"><Icon name="home" /></button>}
            {place && f && <button type="button" className="icon-btn" onClick={share} aria-label="Share this forecast" title="Share"><Icon name="share" /></button>}
            {place && <a className="icon-btn" href={report()} target="_blank" rel="noopener" aria-label="Report what you saw" title="Report what you saw. Opens a public GitHub issue with the weather cell, not your exact spot."><Icon name="camera" /></a>}
            {(place || screen !== "top") && night && <button type="button" className="icon-btn" onClick={() => setSearching(true)} aria-label="Search another place" title="Search"><Icon name="search" /></button>}
          </div>
        </header>
        {old && night && <p className="banner" role="status">This forecast is {Math.round(ageHours(data))} hours old (last updated {whenText(data)}). Newer updates failed, so treat it with care.</p>}
        <AnimatePresence mode="wait" initial={false}>
          <motion.main key={`${screen}${place && screen === "top" ? place.name : ""}`} ref={main} tabIndex={-1} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, transition: { duration: 0.12 } }} transition={{ type: "spring", stiffness: 320, damping: 34 }}>
            <Guard>{body}</Guard>
          </motion.main>
        </AnimatePresence>
        {night && screen !== "spots" && <Footer onPrivacy={toPrivacy} privacyUrl={url("how", place)} />}
        {nav}
        {searching && <Dialog title="Search" onClose={() => { setSearching(false); setErr(""); }}><Search night={nights[0]} onPick={pick} autoFocus error={err} /></Dialog>}
        <div className="toast" role="status" data-on={toast ? "" : undefined}>{toast}</div>
      </div>
    </MotionConfig>
  );
}
