import { useState } from "react";
import { motion } from "motion/react";

// reports/evaluation.md, same-day calibrated model on held-out later evenings (8,933 camera-evenings, ten equal groups)
const REL = [[0.0299, 0.0224], [0.0818, 0.0537], [0.1264, 0.0996], [0.1681, 0.14], [0.2078, 0.1702], [0.2507, 0.2486], [0.296, 0.3113], [0.3428, 0.3371], [0.4009, 0.402], [0.5177, 0.5218]];
const S = 440, PAD = 46, xy = (v) => PAD + (v / 0.6) * (S - PAD - 14);
export default function Accuracy() {
  const [on, setOn] = useState(9), [p, o] = REL[on], r = (v) => Math.round(v * 100);
  return (
    <div className="page">
      <h1>How the odds held up on past evenings.</h1>
      <p className="lead">Any app can show you a number. So I ran mine on 8,933 past evenings it had never seen, then compared what it said with how the sky turned out.</p>
      <div className="cal-head"><h2>When it gave a number, was it right?</h2><p className="body">Each dot is a group of evenings with similar odds. The closer a dot is to the dotted line, the better the odds were. Drag the slider to check each one.</p></div>
      <section className="cal">
        <svg viewBox={`0 0 ${S} ${S}`} role="img" aria-label="Forecast chance against how often the sunset was good. The points sit close to the ideal line.">
          {[0, 0.2, 0.4, 0.6].map((v) => <g key={v}><path d={`M${PAD} ${S - xy(v)} H${S - 14}`} className="grid" /><text x={PAD - 10} y={S - xy(v) + 5} textAnchor="end">{r(v)}%</text><text x={xy(v)} y={S - PAD + 26} textAnchor="middle">{v ? `${r(v)}%` : ""}</text></g>)}
          <path d={`M${xy(0)} ${S - xy(0)} L${xy(0.6)} ${S - xy(0.6)}`} className="ideal" />
          <motion.path d={"M" + REL.map(([a, b]) => `${xy(a)} ${S - xy(b)}`).join(" L")} className="line" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.3, ease: [0.2, 0.8, 0.2, 1] }} />
          {REL.map(([a, b], i) => <circle key={i} cx={xy(a)} cy={S - xy(b)} r={i === on ? 10 : 6} className={i === on ? "dot on" : "dot"} />)}
          {REL.map(([a, b], i) => <circle key={`h${i}`} cx={xy(a)} cy={S - xy(b)} r="20" fill="transparent" onPointerEnter={() => setOn(i)} onClick={() => setOn(i)} />)}
        </svg>
        <div className="cal-read">
          <p><small>It said about</small><b>{r(p)}%</b></p><p><small>It was good</small><b className="gold-t">{r(o)}%</b></p>
          <input type="range" min="0" max="9" value={on} onChange={(e) => setOn(+e.target.value)} aria-label="Forecast group" aria-valuetext={`It said ${r(p)} percent, it was good ${r(o)} percent of the time`} />
          <p className="note">Same-day forecasts, split into ten equal groups. One evening at one webcam counts as one.</p>
        </div>
      </section>
      <section className="scores">
        <h2>Can it tell a good night from a dull one?</h2>
        <p className="body">Take one good evening and one dull one at random. This is how often it gave the good one better odds. It's not the same as being right 75% of the time.</p>
        {[["Same day", 75, "74–76"], ["1 day ahead", 73, "71–74"], ["2 days ahead", 70, "68–71"], ["Simple cloud rule", 61, ""], ["Coin flip", 50, ""]].map(([k, v, ci], i) => (
          <div className="bar" key={k} data-base={i > 2 || undefined}><span>{k}</span><i><motion.u initial={{ scaleX: 0 }} whileInView={{ scaleX: 1 }} viewport={{ once: true }} transition={{ type: "spring", stiffness: 90, damping: 20, delay: i * 0.06 }} style={{ width: `${v}%` }} /></i><b>{v}%{ci && <small> {ci}</small>}</b></div>))}
        <p className="note">The small numbers show the range the real score is likely in.</p>
      </section>
      <section className="two">
        <div><h2>The last look from space helps</h2><p className="body">I tested it on later evenings at webcams it had never seen. Checking the satellite an hour before sunset took that score from 71% to 75%.</p></div>
        <div><h2>It works in a city too</h2><p className="body">One webcam watches the sunset behind downtown Montreal. I left Montreal out of training, then predicted 974 evenings there. It scored 76%. That's from a tower though, so your street may be different.</p></div>
        <div><h2>Who decided what's good?</h2><p className="body">I did, at first. I graded 165 evenings myself, then tuned an AI to grade the rest the same way. On 85 of mine that I'd held back, it agreed with me 87% of the time.</p></div>
        <div><h2>What to keep in mind</h2><p className="body">Against my own held-back grades, the forecast scored 81%, but that's only 83 evenings. "Good" is also my taste, so yours might differ. I'm still checking it against live sunsets.</p></div>
      </section>
      <a className="btn" href="https://github.com/ahnafh26/Golden-Hour/blob/main/reports/evaluation.md" target="_blank" rel="noopener">See all the test results</a>
    </div>
  );
}
