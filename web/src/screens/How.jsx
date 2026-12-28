import { motion } from "motion/react";

const A = ({ href, children }) => <a href={href} target="_blank" rel="noopener">{children}</a>;
export default function How({ data }) {
  const typ = Math.round(data.typical * 100);
  const steps = [
    ["It studied real sunsets", "More than 11,000 evenings from public webcams, each matched with the weather forecast for that day. AI graded the skies, and its grades were checked against ones done by hand. From that, the model learned which weather turns into colour."],
    ["It follows the light", "Sunset light skims in from hundreds of kilometres away, and one bank of low cloud out there can switch the whole show off. So every forecast traces the exact line from you to the setting sun and checks the sky along 700 km of it."],
    ["It reads the clouds in layers", "High cloud is the canvas that catches the colour. Low cloud is the curtain that blocks it. NOAA's weather models show where each will be, down to a 3 km grid for the nearest 150 km or so.", <><A href="https://www.ncei.noaa.gov/products/weather-climate-models/global-forecast">NOAA GFS</A> <A href="https://rapidrefresh.noaa.gov/hrrr/">NOAA HRRR</A> <A href="https://eccc-msc.github.io/open-data/licence/readme_en/">ECCC HRDPS</A> <span>Run {data.gfs_run}</span></>],
    ["It knows about smoke and water", "A little wildfire smoke can deepen the reds, and a lot of it washes them out. Open water toward the sunset tends to mean more colour. Both go into the forecast."],
    ["It takes a last look from space", "About an hour before your sunset, a NOAA satellite shows where the clouds really are. The forecast is run again with what it sees, and that made it measurably better at picking out the good evenings."],
    ["You get one honest number", <>A typical evening is about {typ}%. At 50%, your odds are double a normal night. And the number holds up: on past evenings when it said about 52%, the sky delivered 52% of the time.</>],
    ["It tells you how sure it is", "When nearby areas disagree, the sunset is days away, or Canada's own weather model sees different clouds, confidence drops and the app says so."],
  ];
  const where = [
    ["Exact to your address", "The sunset time and the direction to face."],
    ["Shared with your neighbourhood", "The chance itself. It covers about 5 km around you where the detailed forecast reaches, and about 25 km further north or on later evenings. Your house and the next street over get the same odds."],
    ["Yours to check", "The odds assume a clear view toward the sunset. If houses or trees block the low sky, you can still catch colour overhead, and a park, a beach or a high window facing the sunset gets you the full thing."],
  ];
  return (
    <div className="page how">
      <h1>I taught a computer to see great sunsets coming.</h1>
      <p className="lead">Golden Hour learned from thousands of real evenings, then checks tomorrow's sky for the same signs before you ever leave the house.</p>
      <div className="facts3"><p><b>11,000+</b><span>evenings it learned from</span></p><p><b>700 km</b><span>of sky checked toward the sun</span></p><p><b>1 hour</b><span>before sunset, a last look from space</span></p></div>
      <ol>{steps.map(([h, b, src]) => (
        <motion.li key={h} initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: "-60px" }} transition={{ type: "spring", stiffness: 160, damping: 24 }}>
          <h2>{h}</h2><div><p className="body">{b}</p>{src && <p className="src">{src}</p>}</div>
        </motion.li>))}</ol>
      <section className="where-odds">
        <h2>Are these the odds outside my front door?</h2>
        <p className="body">Yes for the sky above it. How much of it you'll see depends on what's around you.</p>
        <dl>{where.map(([a, b]) => <div key={a}><dt>{a}</dt><dd className="body">{b}</dd></div>)}</dl>
      </section>
    </div>
  );
}
