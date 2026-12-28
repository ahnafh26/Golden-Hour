import { lazy, Suspense, useEffect, useState } from "react";
import CometDial from "../bits/CometDial";
import Counter from "../bits/Counter";
import DepthCarousel from "../bits/DepthCarousel";
import RubberSegment from "../bits/RubberSegment";
import CloudSlice from "../CloudSlice";
import Satellite from "../Satellite";
import Glass from "../Glass";
import { Dialog, SpotRow, useNear } from "../ui";
import { analogFor, bearing, cap, confidence, dayName, dirOf, dirWord, headline, hm, isPrecise, km, longDate, profileAt, satelliteNote, sunTimes, verdict, whenText } from "../lib/forecast";

const PinMap = lazy(() => import("../PinMap"));
const LookMap = lazy(() => import("../LookMap"));
const phase = (t) => (t < -25 ? "Golden hour" : t < -3 ? "Best light begins" : t <= 3 ? "Sunset" : t <= 25 ? "Afterglow" : "Dusk");

export default function Forecast({ ctx, analogs, place, night, nights, idx, pickNight, f, t, setT, spots, pick, go, movePin, reduced, wide }) {
  const [pin, setPin] = useState(false);
  const sun = sunTimes(place.lat, place.lon, night.date);
  // the sun sinks to the horizon when a place opens
  useEffect(() => { if (reduced) { setT(0); return; } setT(-50); const id = setTimeout(() => setT(0), 450); return () => clearTimeout(id); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const days = <RubberSegment aria-label="Forecast evening" value={night.date} onChange={(d) => pickNight(nights.findIndex((n) => n.date === d))} items={nights.map((n) => ({ value: n.date, label: dayName(n.date) }))}
    size="lg" radius={22} trackColor="rgb(0 0 0 / .38)" thumbColor="#f3e3cb" activeTextColor="#1a130b" textColor="#fff" />;
  if (!f) return (
    <section className="fc-hero none">{days}<h2 className="verdict">No forecast here</h2><p className="lead">This spot is outside the forecast area, or its view toward the sunset runs off the edge of the weather data. Try a point further south or east.</p></section>
  );
  const pct = Math.round(f.p * 100), typ = Math.round(ctx.data.typical * 100), dir = dirOf(sun.az), at = new Date(+sun.set + t * 6e4), note = satelliteNote(f);
  const near = spots.map((s) => ({ ...s, d: km(place.lat, place.lon, s.lat, s.lon) })).filter((s) => s.d > 1 && s.d <= 100).sort((a, b) => b.p - a.p);
  return (
    <>
      <section className="fc-hero">
        <div className="fc-copy">
          {days}
          <div className="big" role="img" aria-label={`${pct} percent chance`}><Counter value={pct} suffix="%" fontSize="var(--big)" fontWeight={300} intro={!reduced} /></div>
          <h2 className="verdict">{verdict(f.p)}</h2>
          <p className="lead">chance of a sunset worth photographing</p>
          <p className="why">A typical evening is {typ}%. {headline(f)}</p>
          {note && <p className="sat-note"><b>Updated from satellite about an hour before sunset.</b> {note}</p>}
        </div>
        <div className="dial" role="group" aria-label="Preview the light">
          <p>Drag to move the sun</p>
          <CometDial min={-60} max={40} step={1} value={t} onChange={setT} unit=" minutes from sunset" label="Time around sunset" accent="#ffe0b0" ink="#fff" size={wide ? 300 : 216} thickness={4} sweep={290} />
          <div className="dial-read" aria-hidden="true"><b>{hm(at)}</b><span>{phase(t)}</span></div>
        </div>
        <div className="facts">
          <Glass radius={26}>
            <dl>
              <div><dt>Best light</dt><dd>{hm(new Date(+sun.set - 12e5)).replace(/\u00a0[AP]M$/, "")}–{hm(new Date(+sun.set + 15e5))}</dd></div>
              <div><dt>Sunset</dt><dd>{hm(sun.set)}</dd></div>
              <div><dt>Look</dt><dd><svg className="needle" viewBox="0 0 24 24" width="18" height="18" style={{ transform: `rotate(${sun.az}deg)` }} aria-hidden="true"><path d="m12 2 6 19-6-4-6 4z" fill="currentColor" /></svg>{dir} <small>{Math.round(sun.az)}°</small></dd></div>
            </dl>
          </Glass>
          <p className="fine">These odds cover the sky for about {f.cell.km} km around you and assume a clear view {dirWord(dir)}. The sky behind is an illustration. <button type="button" className="text-btn" onClick={() => setPin(true)}>Refine pin</button></p>
        </div>
      </section>

      <CloudSlice prof={profileAt(ctx, night, place.lat, place.lon)} loading={ctx.rays === undefined} dir={dir} q={f.p} reduced={reduced} />
      <div className="block two">
        <Look place={place} night={night} sun={sun} dir={dir} refine={() => setPin(true)} />
        <div>
          <Settled n={night} f={f} idx={idx} pct={pct} typ={typ} />
          <h2 className="gap">Close by</h2>
          {near.length ? <div className="rows">{near.slice(0, 3).map((s) => <SpotRow key={s.name} name={s.name} p={s.p} sub={`${Math.round(s.d)} km ${bearing(place.lat, place.lon, s.lat, s.lon)}`} onClick={() => pick({ name: s.name, sub: "Sunset spot", kind: "spot", lat: s.lat, lon: s.lon })} />)}</div>
            : <p className="note">No listed sunset spots within 100 km.</p>}
          {near[0] && <p className="note">{near[0].p - f.p >= 0.08 ? `${near[0].name} looks meaningfully better than here (+${Math.round((near[0].p - f.p) * 100)} points).` : "No listed spot is clearly better than here. Differences under about 8 points are within the forecast's noise."} Distances are straight-line.</p>}
          <button type="button" className="btn" onClick={() => go("spots")}>Open the map</button>
        </div>
      </div>
      <Satellite reduced={reduced} />
      <Past analogs={analogs} f={f} wide={wide} />
      <details className="block source"><summary>Forecast data and coverage</summary>
        <p>Updated {whenText(ctx.data)}. Weather: {ctx.data.source || "NOAA GFS"}, run {ctx.data.gfs_run}. {f.fine ? "Effective resolution about 5 km: cloud within about 150 km comes from NOAA HRRR (3 km grid), farther toward the sunset from GFS (25 km)." : `Effective resolution about ${f.cell.km} km.`} Sunset time and direction are exact for the spot. The cloud forecast covers the weather cell around it and is not street-level.
          {f.water >= 0 && ` View toward the sunset: ${f.water}% open water in the first 50 km (open-water views tend to see more colour).`} Trees, buildings and hills between you and the sunset aren't modelled.</p>
      </details>
      {pin && <Dialog title="Refine your viewing spot" onClose={() => setPin(false)}><Suspense fallback={<p className="note">Loading the map…</p>}><PinMap place={place} onMove={movePin} /></Suspense>
        <p className="note">Drag the pin or click the map. Sunset time and direction follow it exactly. The cloud forecast stays at its 5 to 25 km weather cell.</p></Dialog>}
    </>
  );
}

function Settled({ n, f, idx, pct, typ }) {
  const c = confidence(n, f, idx), x = (v) => `${Math.min(100, (v / 75) * 100)}%`;
  return (
    <section>
      <h2>{cap(c.lvl)} confidence</h2><p className="body">{c.short}</p>
      <div className="range" role="img" aria-label={`Nearby areas range from ${c.lo} to ${c.hi} percent. Here ${pct} percent. Typical ${typ} percent.`}>
        <i className="span" style={{ left: x(c.lo), width: `calc(${x(c.hi)} - ${x(c.lo)})` }} /><i className="typ" style={{ left: x(typ) }}><small>typical {typ}%</small></i><i className="me" style={{ left: x(pct) }} />
      </div>
      <p className="note">{cap(c.why)}. A rule of thumb about how settled the forecast is, separate from the chance itself.</p>
    </section>
  );
}

// where the sun goes down from here, and how far that moves over the year
function Look({ place, night, sun, dir, refine }) {
  const [ref, near] = useNear(), y = night.date.slice(0, 4), az = Math.round(sun.az), off = 270 - az;
  const summer = sunTimes(place.lat, place.lon, `${y}-06-21`).az, winter = sunTimes(place.lat, place.lon, `${y}-12-21`).az;
  return (
    <section ref={ref} className="look">
      <div className="head"><h2>Where to look</h2><p className="body">Face <b>{dirWord(dir)}, {az}°</b>. {Math.abs(off) < 2 ? "That's almost exactly due west." : `That's ${Math.abs(off)}° ${off > 0 ? "left" : "right"} of due west.`}</p></div>
      {near ? <Suspense fallback={<div className="look-map" />}><LookMap key={`${place.lat},${place.lon}`} place={place} az={sun.az} summer={summer} winter={winter} /></Suspense> : <div className="look-map" />}
      <p className="note">North is up. The thin arc is how far the sunset travels in a year here, from {Math.round(winter)}° in December to {Math.round(summer)}° in June.</p>
      <button type="button" className="btn" onClick={refine}>Move to my exact spot</button>
    </section>
  );
}

function Past({ analogs, f, wide }) {
  const [at, setAt] = useState(0), [ref, near] = useNear();
  const g = analogs ? analogFor(analogs, f) : null;
  useEffect(() => setAt(0), [g]);
  if (analogs === null) return null;
  const ph = g?.photos[Math.min(at, g.photos.length - 1)];
  return (
    <section className="block past" ref={ref}>
      <div className="head"><h2>Evenings that had weather like this</h2>{g && <p className="body">Great Lakes webcams saw <b>{g.n.toLocaleString()}</b> of them. <b>{Math.round(g.good_rate * 100)}%</b> were rated good.</p>}</div>
      <div className="deck">{near && g && <DepthCarousel key={g.photos[0].src} items={g.photos.map((p) => ({ image: p.src, alt: `${p.place}, ${p.date}, ${p.good ? "rated good" : "not rated good"}` }))} cardWidth={wide ? 520 : 270} cardHeight={wide ? 340 : 200} radius={24} spread={wide ? 130 : 56} depth={190} tilt={16} visibleCards={4} blur={3} onChange={setAt} />}</div>
      {ph && <p className="cap" aria-live="polite"><b>{ph.good ? "Rated good" : "Not good"}</b> {ph.place.replace(/ - .*/, "")}, {ph.date}</p>}
      <p className="note">Other places with similar weather, not your view. The photos are the closest matches plus the closest one rated good, so good ones are over-represented. The percentage is the fair number.</p>
    </section>
  );
}
