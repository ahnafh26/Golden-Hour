import MaskedHeading from "../bits/MaskedHeading";
import Search from "../Search";
import { SpotRow } from "../ui";
import { dayName, hm, lookup, sunTimes, verdict } from "../lib/forecast";

export default function Home({ night, best, pick, recent, onClear, ctx, err }) {
  const when = dayName(night.date), word = when === "Tonight" || when === "Tomorrow" ? when.toLowerCase() : `on ${when}`;
  const open = (s) => pick({ name: s.name, sub: s.sub || "Sunset spot", kind: s.kind || "spot", lat: s.lat, lon: s.lon });
  return (
    <div className="home">
      <section className="home-hero">
        <MaskedHeading tag="h1" className="home-title" text={`Will the sky light up ${word}?`} src="title.jpg" align="left" weight={650} tracking={-0.045} lineHeight={1} textScale={0.13}
          fillScale={1.35} brightness={1.12} saturation={1.1} reveal="rise" />
        <p className="lead">Type a place in Ontario. Get the odds, the time and the direction to look.</p>
        <Search night={night} onPick={pick} error={err} />
        <button type="button" className="best-now" onClick={() => open(best[0])}>
          <span><small>Best in Ontario {word}</small><b>{best[0].name}</b></span><strong>{Math.round(best[0].p * 100)}%</strong>
        </button>
      </section>
      <section className="block two">
        <div>
          <h2>Where to be {word}</h2>
          <div className="rows">{best.slice(0, 6).map((s) => <SpotRow key={s.name} name={s.name} p={s.p} sub={`${verdict(s.p)} · sunset ${hm(sunTimes(s.lat, s.lon, night.date).set)}`} onClick={() => open(s)} />)}</div>
        </div>
        <div>
          {recent.length > 0 && <>
            <h2>Recent <button type="button" className="text-btn" onClick={onClear}>Clear</button></h2>
            <div className="rows">{recent.map((r) => { const f = lookup(ctx, night, r.lat, r.lon); return <SpotRow key={r.name + r.lat} name={r.name} p={f?.p} sub={f ? verdict(f.p) : "Outside area"} onClick={() => open(r)} />; })}</div></>}
          <p className="fine">Your GPS location never leaves your browser. Typed searches are looked up by Esri and Open-Meteo, with Photon (OpenStreetMap) as backup. Golden Hour stores nothing. Address search powered by Esri.</p>
        </div>
      </section>
    </div>
  );
}
