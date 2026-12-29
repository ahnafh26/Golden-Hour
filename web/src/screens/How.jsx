import { motion } from "motion/react";
import { REPO } from "../Footer";

const A = ({ href, children }) => <a href={href} target="_blank" rel="noopener">{children}</a>;
export default function How({ data }) {
  const typ = Math.round(data.typical * 100);
  const steps = [
    ["It studied a lot of sunsets", "I gave it more than 11,000 sunsets from public webcams, plus the weather forecast for each one. I graded 165 of them myself, then tuned an AI to grade the rest the same way. That's how it learned which weather turns into colour."],
    ["It follows the light", "Sunset light comes in from hundreds of kilometres away. One bank of low cloud out there can shut the whole thing down, even when it's clear above you. So it checks 700 km of sky, from you toward the sun."],
    ["It reads the clouds in layers", "High clouds catch the colour. Low clouds block it. Weather models show where both will be.", <><A href="https://www.ncei.noaa.gov/products/weather-climate-models/global-forecast">NOAA GFS</A> <A href="https://rapidrefresh.noaa.gov/hrrr/">NOAA HRRR</A> <A href="https://eccc-msc.github.io/open-data/en/licence/">ECCC HRDPS</A> <span>Run {data.gfs_run}</span></>],
    ["It counts smoke and water too", "A little wildfire smoke can make the reds deeper. Too much washes them out. Open water toward the sunset usually means more colour."],
    ["It takes one last look from space", "About an hour before sunset, a satellite shows where the clouds really are. The forecast runs again with that. When I tested it on past evenings, it got better at picking the good ones."],
    ["You get one number", `A typical evening is about ${typ}%. So if you see 50%, that's a much better night than usual.`],
    ["It tells you when it's not sure", "Maybe the sunset is days away. Maybe nearby areas disagree, or Canada's weather model sees different clouds. Either way, it says so."],
  ];
  const where = [
    ["Exact for your address", "The sunset time and which way to face."],
    ["Shared with your area", "The odds. Each forecast covers about 5 km around you, or about 25 km further north and on later evenings. You and the next street over get the same number."],
    ["Up to your view", "The odds assume nothing is in the way. If houses or trees block the low sky, try a park, a beach or a high window that faces the sunset."],
  ];
  const privacy = [
    ["Your location", "Your GPS spot is used in your browser to read the forecast. I never get it. The maps do load the area around it, so the map services can tell roughly where you're looking."],
    ["Your searches", "What you type goes to Esri and Open-Meteo to find the place. Photon (OpenStreetMap) is the backup. Address search is powered by Esri."],
    ["What gets saved", "Your recent towns, and only in your own browser. You can clear them any time. There are no accounts."],
    ["Visit counts", "Vercel counts visits for me, with things like country, device and which site sent you here. It doesn't use cookies, and the place you looked up is removed first."],
  ];
  return (
    <div className="page how">
      <h1>I taught a computer to see great sunsets coming.</h1>
      <p className="lead">It learned from thousands of real sunsets. Now it checks the sky for the same signs, so you know if it's worth going before you leave the house.</p>
      <p className="by"><span>Built by <A href="https://ahnafhanif.ca/">Ahnaf Hanif</A></span><A href={REPO}>See the code on GitHub</A></p>
      <div className="facts3"><p><b>11,000+</b><span>sunsets it learned from</span></p><p><b>700 km</b><span>of sky checked toward the sun</span></p><p><b>1 hour</b><span>before sunset, one last look</span></p></div>
      <ol>{steps.map(([h, b, src]) => (
        <motion.li key={h} initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: "-60px" }} transition={{ type: "spring", stiffness: 160, damping: 24 }}>
          <h2>{h}</h2><div><p className="body">{b}</p>{src && <p className="src">{src}</p>}</div>
        </motion.li>))}</ol>
      <section className="where-odds">
        <h2>Are these the odds outside my front door?</h2>
        <p className="body">For the sky above it, yes. How much of it you see depends on what's around you.</p>
        <dl>{where.map(([a, b]) => <div key={a}><dt>{a}</dt><dd className="body">{b}</dd></div>)}</dl>
      </section>
      <section className="where-odds" id="privacy" tabIndex={-1}>
        <h2>What happens to your location?</h2>
        <dl>{privacy.map(([a, b]) => <div key={a}><dt>{a}</dt><dd className="body">{b}</dd></div>)}</dl>
      </section>
    </div>
  );
}
