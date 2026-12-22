"use strict";

const TZ = "America/Toronto";
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

let DATA = null;
let place = null;   // {name, sub, lat, lon}
let nightIdx = 0;
let nights = [];    // nights still ahead of us

/* ---------------- sun maths (same approximations as golden_hour/sun.py) ---------------- */
function solarTerms(y, m, d, hourUtc) {
  const n = Math.round((Date.UTC(y, m - 1, d) - Date.UTC(y, 0, 0)) / 864e5);
  const g = (2 * Math.PI / 365) * (n - 1 + (hourUtc - 12) / 24);
  const eqt = 229.18 * (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g) - 0.014615 * Math.cos(2 * g) - 0.040849 * Math.sin(2 * g));
  const dec = 0.006918 - 0.399912 * Math.cos(g) + 0.070257 * Math.sin(g) - 0.006758 * Math.cos(2 * g) + 0.000907 * Math.sin(2 * g) - 0.002697 * Math.cos(3 * g) + 0.00148 * Math.sin(3 * g);
  return { eqt, dec };
}
function sunTimes(lat, lon, iso) {
  const [y, m, d] = iso.split("-").map(Number);
  const out = {};
  for (const [key, h, sign] of [["rise", 12, -1], ["set", 23, 1]]) {
    const { eqt, dec } = solarTerms(y, m, d, h);
    const la = lat * Math.PI / 180;
    const cosHa = Math.cos(90.833 * Math.PI / 180) / (Math.cos(la) * Math.cos(dec)) - Math.tan(la) * Math.tan(dec);
    const ha = Math.acos(Math.max(-1, Math.min(1, cosHa))) * 180 / Math.PI;
    let min = 720 - 4 * lon - eqt + sign * 4 * ha;
    out[key] = new Date(Date.UTC(y, m - 1, d) + min * 6e4);
    if (key === "set") {
      const cosAz = Math.sin(dec) / Math.cos(la);
      out.az = 360 - Math.acos(Math.max(-1, Math.min(1, cosAz))) * 180 / Math.PI;
    }
  }
  return out;
}

/* ---------------- time helpers ---------------- */
const fmtTime = new Intl.DateTimeFormat("en-US", { timeZone: TZ, hour: "numeric", minute: "2-digit" });
const fmtDay = new Intl.DateTimeFormat("en-CA", { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit" });
const fmtWeekday = new Intl.DateTimeFormat("en-US", { timeZone: "UTC", weekday: "short" });
const fmtLong = new Intl.DateTimeFormat("en-US", { timeZone: "UTC", weekday: "long", month: "short", day: "numeric" });
const todayIso = () => fmtDay.format(new Date());
const hm = (dt) => fmtTime.format(dt).replace(" AM", " am").replace(" PM", " pm");
function localHours(dt) {
  const p = new Intl.DateTimeFormat("en-GB", { timeZone: TZ, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(dt);
  const get = (t) => Number(p.find((x) => x.type === t).value);
  return get("hour") + get("minute") / 60;
}
function addDays(iso, k) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d + k)).toISOString().slice(0, 10);
}
function dayLabel(iso) {
  const t = todayIso();
  if (iso === t) return "Tonight";
  if (iso === addDays(t, 1)) return "Tomorrow";
  return fmtWeekday.format(new Date(iso + "T12:00:00Z"));
}

/* ---------------- forecast lookup ---------------- */
function inGrid(g, lat, lon) {
  return lat >= g.lat0 && lat <= g.lat0 + g.step * (g.nlat - 1) && lon >= g.lon0 && lon <= g.lon0 + g.step * (g.nlon - 1);
}
function lookup(night, lat, lon) {
  const g = night.grid;
  if (!g || !inGrid(g, lat, lon)) return null;
  const fi = (lat - g.lat0) / g.step, fj = (lon - g.lon0) / g.step;
  const i0 = Math.min(Math.floor(fi), g.nlat - 2), j0 = Math.min(Math.floor(fj), g.nlon - 2);
  const di = fi - i0, dj = fj - j0;
  const at = (arr, i, j) => arr[i * g.nlon + j];
  const p = (1 - di) * (1 - dj) * at(g.p, i0, j0) + (1 - di) * dj * at(g.p, i0, j0 + 1) + di * (1 - dj) * at(g.p, i0 + 1, j0) + di * dj * at(g.p, i0 + 1, j0 + 1);
  const ni = Math.round(fi), nj = Math.round(fj);
  return { p: p / 100, highMid: at(g.high_mid, ni, nj), lowSun: at(g.low_sun, ni, nj), lowOver: at(g.low_over, ni, nj), smoke: at(g.smoke, ni, nj) };
}
function km(a, b, c, d) {
  const r = Math.PI / 180, x = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(x));
}

/* ---------------- reading the numbers ---------------- */
function tierOf(p) {
  if (p >= 0.45) return ["great", "Great"];
  if (p >= 0.35) return ["good", "Good"];
  if (p >= 0.24) return ["average", "Average"];
  return ["poor", "Poor"];
}
function factors(f) {
  const hmv = f.highMid, ls = f.lowSun, lo = f.lowOver, sm = f.smoke;
  const canvas = hmv >= 35 && hmv <= 85 ? ["good", "Plenty of high and mid cloud to catch the colour.", "plenty of high cloud to light up"]
    : hmv > 85 ? ["ok", "A thick deck up high. It can glow, or just stay grey.", null]
    : hmv >= 15 ? ["ok", "A little high cloud. Some colour, not a full sky.", null]
    : ["bad", "Hardly any cloud up high, so there's little to light up.", "not much cloud up high to light up"];
  const path = ls < 25 ? ["good", "The horizon toward the sun looks clear, so light can get through.", "a clear horizon toward the sun"]
    : ls < 60 ? ["ok", "Some low cloud toward the sun may block part of the light.", null]
    : ["bad", "Low cloud toward the sunset will likely block the light.", "low cloud blocking the sun"];
  const over = lo < 30 ? ["good", "No low overcast overhead.", null]
    : lo < 70 ? ["ok", "Patchy low cloud overhead.", null]
    : ["bad", "Low overcast overhead tends to keep it grey.", "low overcast overhead"];
  const smoke = sm < 0 ? ["na", "No smoke analysis for this day.", null, "n/a"]
    : sm === 0 ? ["good", "No wildfire smoke toward the sun.", null, "None"]
    : sm === 1 ? ["good", "Light smoke can deepen the reds.", "a little smoke to deepen the reds", "Light"]
    : sm === 2 ? ["ok", "Medium smoke can mute the colours.", null, "Medium"]
    : ["bad", "Heavy smoke usually washes sunsets out.", "heavy smoke washing it out", "Heavy"];
  return { canvas, path, over, smoke };
}
function verdict(p, fx) {
  const lead = { great: "Strong odds", good: "Better than usual", average: "About a normal evening", poor: "Probably a dull one" }[tierOf(p)[0]];
  const pos = [], neg = [];
  for (const k of ["canvas", "path", "smoke", "over"]) {
    const [st, , phrase] = fx[k];
    if (!phrase) continue;
    (st === "good" ? pos : neg).push(phrase);
  }
  if (!pos.length && !neg.length) return lead + ".";
  const parts = [pos.slice(0, 2).join(" and "), neg.slice(0, 2).join(" and ")].filter(Boolean);
  return `${lead}: ${parts.join(", but ")}.`;
}
const COMPASS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"];
const COMPASS_WORD = { W: "west", WSW: "west-southwest", SW: "southwest", WNW: "west-northwest", NW: "northwest", SSW: "south-southwest" };

/* ---------------- rendering ---------------- */
/* a real damped spring (same model as SwiftUI): retargetable, carries velocity across interruptions */
function spring({ from = 0, to = 1, velocity = 0, stiffness = 157.9, damping = 25.13, mass = 1, onUpdate, onComplete }) {
  let x = from, v = velocity, last = performance.now(), raf, stopped = false;
  const range = Math.abs(to - from) || 1;
  const step = (now) => {
    if (stopped) return;
    let dt = Math.min((now - last) / 1000, 0.064);
    last = now;
    while (dt > 0) { const h = Math.min(1 / 240, dt); const a = (-stiffness * (x - to) - damping * v) / mass; v += a * h; x += v * h; dt -= h; }
    if (Math.abs(v) / range < 0.06 && Math.abs(to - x) / range < 0.001) { onUpdate(to); if (onComplete) onComplete(); return; }
    onUpdate(x);
    raf = requestAnimationFrame(step);
  };
  raf = requestAnimationFrame(step);
  return { stop() { stopped = true; cancelAnimationFrame(raf); return { value: x, velocity: v }; } };
}
// SwiftUI-style (duration, bounce) -> physics
const swiftui = (duration = 0.5, bounce = 0) => {
  const z = bounce >= 0 ? 1 - bounce : 1 / (1 + bounce);
  return { stiffness: (2 * Math.PI / duration) ** 2, damping: (4 * Math.PI * z) / duration };
};

function countUp(el, to) {
  const prev = el._spring ? el._spring.stop() : { value: Number(el.dataset.v || 0), velocity: 0 };
  el.dataset.v = to;
  const paint = (v) => { el.innerHTML = `${Math.round(v)}<small>%</small>`; };
  if (reduced) { paint(to); return; }
  el._spring = spring({ from: prev.value, to, velocity: prev.velocity, ...swiftui(0.7, 0), onUpdate: paint });
}

function tintSky(p) {
  // the backdrop sunset goes grey and flat for a dull evening, and fiery for a promising one
  const r = document.documentElement.style;
  if (p == null) { for (const k of Object.keys(SKY)) r.removeProperty(k); return; }
  const w = Math.max(0, Math.min(1, (p - 0.12) / 0.38));
  const css = (a, b) => `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * w)).join(",")})`;
  for (const [k, [dull, vivid]] of Object.entries(SKY)) r.setProperty(k, css(dull, vivid));
}
const SKY = { // [dull evening, great evening]
  "--s1": [[14, 16, 26], [20, 13, 46]],
  "--s2": [[34, 38, 54], [70, 30, 105]],
  "--s3": [[70, 74, 92], [200, 64, 112]],
  "--s4": [[128, 118, 120], [255, 150, 70]],
  "--lit": [[110, 110, 124], [255, 128, 96]],
  "--glow": [[200, 190, 180], [255, 170, 80]],
};

let arcAnim = null, sunT = null;
function drawArc(st, iso, animate = true, fresh = false) {
  const plot = $("plot"), svg = $("arcSvg"), sun = $("sun");
  const W = plot.clientWidth, H = plot.clientHeight;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const rise = localHours(st.rise), set = localHours(st.set);
  const noon = (rise + set) / 2, h0 = Math.cos(Math.PI * (set - rise) / 24);
  const A = 46, mid = 82;
  const X = (t) => (t / 24) * W, Y = (t) => mid - A * Math.cos((2 * Math.PI * (t - noon)) / 24);
  const hy = mid - A * h0;
  let d = "";
  for (let k = 0; k <= 120; k++) { const t = (k / 120) * 24; d += `${k ? "L" : "M"}${X(t).toFixed(1)},${Y(t).toFixed(1)}`; }
  $("curve").setAttribute("d", d);
  $("dayfill").setAttribute("d", `M0,0H${W}V${hy}H0Z`);
  const hz = $("horizon");
  hz.setAttribute("x1", 0); hz.setAttribute("x2", W); hz.setAttribute("y1", hy); hz.setAttribute("y2", hy);

  const isToday = iso === todayIso();
  const target = isToday ? localHours(new Date()) : set;
  const place = (t) => {
    sunT = t;
    sun.style.left = X(t) + "px"; sun.style.top = Y(t) + "px";
    sun.classList.toggle("night", Y(t) > hy + 1);
  };
  if (arcAnim) { const s0 = arcAnim.stop(); arcAnim = null; if (animate) return void (arcAnim = spring({ from: s0.value, to: target, velocity: s0.velocity, ...swiftui(0.8, 0.12), onUpdate: place })); }
  if (reduced || !animate) return place(target);
  const start = sunT != null && !fresh ? sunT : (isToday ? Math.max(0, target - 3) : rise);
  arcAnim = spring({ from: start, to: target, ...swiftui(0.9, 0.1), onUpdate: place });
}

const ICONS = {
  canvas: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.5 19H8a5 5 0 1 1 .9-9.9A6 6 0 0 1 20 11.5a3.8 3.8 0 0 1-2.5 7.5Z"/></svg>',
  path: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M3 18h18M7 18a5 5 0 0 1 10 0M12 4v3M4.9 9.9l2 2M19.1 9.9l-2 2"/></svg>',
  over: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 9h16M2 13h20M5 17h14"/></svg>',
  smoke: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c1 3 4 4.5 4 8.5a4 4 0 0 1-8 0c0-2 1-3 1.5-4 .5 1.5 1.5 2 2.5 2 0-2-1-4 0-6.5Z"/><path d="M8 21h8"/></svg>',
};

function renderTiles(f, fx, first) {
  const tiles = [
    ["canvas", "High cloud", `${f.highMid}%`, f.highMid],
    ["path", "Clear toward sun", `${100 - f.lowSun}%`, 100 - f.lowSun],
    ["over", "Low cloud overhead", `${f.lowOver}%`, f.lowOver],
    ["smoke", "Wildfire smoke", fx.smoke[3], f.smoke < 0 ? 0 : (f.smoke / 3) * 100],
  ];
  const box = $("tiles");
  if (first || !box.children.length) {
    box.innerHTML = tiles.map(([k, lab]) => `<div class="tile glass" data-k="${k}"><div class="top"><div class="ico">${ICONS[k]}</div><span class="dot"></span></div>
      <div class="lab">${lab}</div><div class="big"></div><div class="meter"><i></i></div><p></p></div>`).join("");
  }
  for (const [k, , val, pct] of tiles) {
    const el = box.querySelector(`[data-k="${k}"]`);
    el.querySelector(".big").textContent = val;
    el.querySelector(".dot").className = "dot " + fx[k][0];
    el.classList.remove("good", "ok", "bad", "na");
    el.classList.add(fx[k][0]);
    el.querySelector("p").textContent = fx[k][1];
    requestAnimationFrame(() => { el.querySelector(".meter i").style.width = Math.max(2, pct) + "%"; });
  }
}

function renderSpots(night) {
  const list = night.spots.map((s) => ({ ...s, dist: km(place.lat, place.lon, s.lat, s.lon) }));
  let near = list.filter((s) => s.dist <= 250);
  $("spotsTitle").textContent = near.length >= 3 ? "Best spots nearby" : "Best spots in Ontario";
  if (near.length < 3) near = list;
  near.sort((a, b) => b.p - a.p);
  $("spots").innerHTML = near.slice(0, 5).map((s) => `<li data-lat="${s.lat}" data-lon="${s.lon}" data-name="${esc(s.name)}">
    <div class="nm">${esc(s.name)}<small>${Math.round(s.dist)} km away · sunset ${esc(s.sunset)}</small></div>
    <div><div class="pc">${Math.round(s.p * 100)}%</div><div class="bar2"><i style="width:${Math.min(100, s.p * 180)}%"></i></div></div></li>`).join("");
}

function renderDays() {
  const seg = $("days");
  seg.querySelectorAll("button").forEach((b) => b.remove());
  nights.forEach((n, i) => {
    const b = document.createElement("button");
    b.textContent = dayLabel(n.date);
    b.onclick = () => { nightIdx = i; render(false); };
    seg.appendChild(b);
  });
}
function movePill() {
  const seg = $("days"), btns = seg.querySelectorAll("button"), pill = seg.querySelector(".pill");
  btns.forEach((b, i) => b.classList.toggle("on", i === nightIdx));
  const b = btns[nightIdx];
  if (!b) return;
  pill.style.width = b.offsetWidth + "px";
  pill.style.transform = `translateX(${b.offsetLeft - 4}px)`;
}

function render(first) {
  const night = nights[nightIdx];
  const f = lookup(night, place.lat, place.lon);
  if (!f) { showError("That spot is outside the forecast area (Ontario, out to Thunder Bay)."); return; }
  showError("");
  $("placeName").textContent = place.name;
  $("placeSub").textContent = place.sub || "";

  const st = sunTimes(place.lat, place.lon, night.date);
  const fx = factors(f);
  const pct = Math.round(f.p * 100);
  const [cls, word] = tierOf(f.p);
  const typical = DATA.typical;

  countUp($("pct"), pct);
  const C = 2 * Math.PI * 52;
  const ring = $("ringVal");
  ring.style.strokeDasharray = C;
  ring.style.strokeDashoffset = C * (1 - Math.min(1, f.p));
  $("ringTick").setAttribute("transform", `rotate(${typical * 360} 60 60)`);
  $("tier").className = "tier " + cls;
  $("tier").textContent = word;
  $("verdict").textContent = verdict(f.p, fx);
  const ratio = f.p / typical;
  $("vs").textContent = ratio >= 1.1 ? `${ratio.toFixed(1)}× the odds of a typical evening (${Math.round(typical * 100)}%).`
    : ratio <= 0.9 ? `Below a typical evening's ${Math.round(typical * 100)}%.` : `Right around a typical evening (${Math.round(typical * 100)}%).`;

  $("rise").textContent = hm(st.rise);
  $("set").textContent = hm(st.set);
  renderTiles(f, fx, first);

  const from = new Date(st.set - 20 * 6e4), to = new Date(+st.set + 25 * 6e4);
  $("window").innerHTML = `Best light <b>${esc(hm(from))} – ${esc(hm(to))}</b>`;
  const dir = COMPASS[Math.round(st.az / 22.5) % 16];
  $("facing").textContent = `Face ${COMPASS_WORD[dir] || dir} (${Math.round(st.az)}°). The colour often peaks 10–20 min after sunset, so don't leave early.`;
  $("needle").style.transform = `rotate(${st.az + 180}deg)`;

  renderSpots(night);
  const gen = new Date(DATA.generated);
  $("updated").textContent = `${fmtLong.format(new Date(night.date + "T12:00:00Z"))} · forecast from the ${DATA.gfs_run} GFS run, updated ${hm(gen)}`;
  tintSky(f.p);

  if (first) renderDays();
  requestAnimationFrame(() => { movePill(); drawArc(st, night.date, true, first); });
}

/* ---------------- navigation: every place is a history entry, so back (button, browser, swipe) works ---------------- */
// home <-> place is a UINavigationController push/pop: the place slides in from the right, home slides
// 30% left and fades. place -> place (tapping a nearby spot) pushes the same way.
let idx = 0; // position of the current entry in our own history stack
const hashFor = (p) => `#${p.lat.toFixed(3)},${p.lon.toFixed(3)},${encodeURIComponent(p.name)}`;
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

function select(p, push = true) {
  try {
    if (push) { idx++; history.pushState({ p, i: idx }, "", hashFor(p)); }
    else history.replaceState({ p, i: idx }, "", hashFor(p));
  } catch (e) { /* file:// */ }
  show(p, push ? "push" : "none");
}

function fromHash() {
  const m = decodeURIComponent(location.hash.slice(1)).match(/^(-?[\d.]+),(-?[\d.]+),(.+)$/);
  return m ? { name: m[3], sub: "", lat: Number(m[1]), lon: Number(m[2]) } : null;
}

function setScreen(detail) {
  $("home").classList.toggle("on", !detail); $("home").classList.toggle("off", detail);
  $("result").classList.toggle("on", detail); $("result").classList.toggle("off", !detail);
  document.body.classList.toggle("has-result", detail);
}

function show(p, dir) {
  closeSuggest();
  if (!lookup(nights[0], p.lat, p.lon)) { showError("That spot is outside the forecast area (Ontario, out to Thunder Bay)."); return; }
  const wasDetail = !!place;
  place = p;
  nightIdx = 0;
  $("q").value = "";
  $("q").blur();
  window.scrollTo(0, 0);
  render(true);
  if (!wasDetail) { setScreen(true); return; }
  if (reduced || dir === "none") return;
  // already on a place: slide the new one over the old, iOS style
  const frames = dir === "push" ? [{ transform: "translateX(100%)" }, { transform: "none" }]
    : [{ transform: "translateX(-30%)", opacity: 0 }, { transform: "none", opacity: 1 }];
  $("result").animate(frames, { duration: 620, easing: css("--ease-smooth") || "ease-out" });
}

function showError(msg) { $("err").textContent = msg; }

/* ---------------- search ---------------- */
let items = [], active = -1, timer = null, seq = 0;
const sug = $("suggest");
function closeSuggest() { sug.classList.remove("open"); active = -1; }
function paint() {
  sug.innerHTML = items.map((it, i) => `<li role="option" class="${it.off ? "off" : ""}${i === active ? " active" : ""}" data-i="${i}">
    <span>${esc(it.name)}</span><small>${esc(it.off ? "outside forecast area" : it.sub)}</small></li>`).join("");
  sug.classList.toggle("open", items.length > 0);
}
async function search(q) {
  const my = ++seq;
  const g = nights[0] && nights[0].grid;
  const local = (nights[0] ? nights[0].spots : []).filter((s) => s.name.toLowerCase().includes(q.toLowerCase()))
    .slice(0, 3).map((s) => ({ name: s.name, sub: "sunset spot", lat: s.lat, lon: s.lon }));
  let remote = [];
  try {
    const r = await fetch(`https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(q)}&count=10&language=en&format=json`);
    const j = await r.json();
    remote = (j.results || []).map((x) => ({
      name: x.name, sub: [x.admin1, x.country_code === "CA" ? "" : x.country].filter(Boolean).join(", "),
      lat: x.latitude, lon: x.longitude, off: g ? !inGrid(g, x.latitude, x.longitude) : false,
    }));
    remote.sort((a, b) => a.off - b.off);
  } catch (e) { /* offline: local matches only */ }
  if (my !== seq) return;
  items = [...local, ...remote].slice(0, 8);
  active = items.findIndex((x) => !x.off);
  paint();
}
$("q").addEventListener("input", (e) => {
  const q = e.target.value.trim();
  clearTimeout(timer);
  if (q.length < 2) { items = []; paint(); return; }
  timer = setTimeout(() => search(q), 220);
});
$("q").addEventListener("keydown", (e) => {
  if (!items.length) return;
  const move = (d) => { let i = active; do { i = (i + d + items.length) % items.length; } while (items[i].off && i !== active); active = i; paint(); };
  if (e.key === "ArrowDown") { e.preventDefault(); move(1); }
  else if (e.key === "ArrowUp") { e.preventDefault(); move(-1); }
  else if (e.key === "Enter" && active >= 0 && !items[active].off) { e.preventDefault(); select(items[active]); }
  else if (e.key === "Escape") closeSuggest();
});
sug.addEventListener("mousedown", (e) => {
  const li = e.target.closest("li");
  if (!li) return;
  e.preventDefault();
  const it = items[Number(li.dataset.i)];
  if (!it.off) select(it);
});
$("q").addEventListener("blur", () => setTimeout(closeSuggest, 120));
$("q").addEventListener("focus", () => { if (items.length) paint(); });

$("spots").addEventListener("click", (e) => {
  const li = e.target.closest("li");
  if (li) select({ name: li.dataset.name, sub: "sunset spot", lat: Number(li.dataset.lat), lon: Number(li.dataset.lon) });
});

$("locate").addEventListener("click", () => {
  if (!navigator.geolocation) return showError("Your browser can't share location. Try searching instead.");
  const btn = $("locate");
  btn.classList.add("busy");
  navigator.geolocation.getCurrentPosition((pos) => {
    btn.classList.remove("busy");
    const { latitude: lat, longitude: lon } = pos.coords;
    const spot = nights[0] && nights[0].spots.map((s) => ({ s, d: km(lat, lon, s.lat, s.lon) })).sort((a, b) => a.d - b.d)[0];
    select({ name: "Your location", sub: spot && spot.d < 40 ? `near ${spot.s.name}` : "", lat, lon });
  }, () => { btn.classList.remove("busy"); showError("Couldn't get your location. Try searching instead."); }, { timeout: 10000, maximumAge: 6e5 });
});

function goHome() {
  if (!place) return;
  place = null;
  tintSky(null);
  showError("");
  window.scrollTo(0, 0);
  setScreen(false);
}
$("back").addEventListener("click", () => {
  if (idx > 0) { history.back(); return; }
  try { history.replaceState({ i: 0 }, "", location.pathname + location.search); } catch (e) { /* file:// */ }
  goHome();
});
addEventListener("popstate", (e) => {
  const st = e.state || {};
  const i = st.i || 0, dir = i < idx ? "pop" : "push";
  idx = i;
  const p = st.p || fromHash(); // a hand-edited / pasted link has no state
  if (p) show(p, st.p ? dir : "none"); else goHome();
});

addEventListener("resize", () => { if (place) { movePill(); drawArc(sunTimes(place.lat, place.lon, nights[nightIdx].date), nights[nightIdx].date, false); } });

/* ---------------- backdrop: stars + a conifer shoreline, drawn once per size ---------------- */
function rng(seed) { return () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function buildScene() {
  const W = Math.max(320, innerWidth), H = 60, r = rng(7);
  // treeline hugging both edges of the frame, open water in the middle where the sun sets
  let d = `M0,${H}`;
  const side = (x0, x1, rising) => {
    for (let x = x0; x < x1;) {
      const k = (x - x0) / (x1 - x0), edge = rising ? 1 - k : k;      // taller toward the frame edge
      const h = (10 + 38 * edge) * (0.55 + 0.45 * r()), w = 5 + 7 * r();
      d += `L${x.toFixed(1)},${(H - h * 0.35).toFixed(1)}L${(x + w / 2).toFixed(1)},${(H - h).toFixed(1)}L${(x + w).toFixed(1)},${(H - h * 0.35).toFixed(1)}`;
      x += w * (0.55 + 0.4 * r());
    }
  };
  side(0, W * 0.3, true);
  d += `L${(W * 0.3).toFixed(1)},${H - 2}L${(W * 0.72).toFixed(1)},${H - 2}`;
  side(W * 0.72, W, false);
  d += `L${W},${H}Z`;
  const shore = $("shore");
  shore.setAttribute("viewBox", `0 0 ${W} ${H}`);
  shore.innerHTML = `<path d="${d}"/>`;
  const s = [];
  for (let i = 0; i < 90; i++) {
    const y = Math.pow(r(), 1.8) * innerHeight * 0.45;
    s.push(`${(r() * W).toFixed(0)}px ${y.toFixed(0)}px 0 ${r() < 0.15 ? 1 : 0}px rgba(255,255,255,${(0.25 + 0.6 * r() * (1 - y / (innerHeight * 0.45))).toFixed(2)})`);
  }
  $("stars").style.boxShadow = s.join(",");
}
buildScene();
let sceneTimer;
addEventListener("resize", () => { clearTimeout(sceneTimer); sceneTimer = setTimeout(buildScene, 150); });

/* ---------------- boot ---------------- */
(async function boot() {
  try {
    DATA = await (await fetch("data.json", { cache: "no-cache" })).json();
  } catch (e) {
    showError("Couldn't load the forecast. Try again in a minute.");
    return;
  }
  const t = todayIso(), now = Date.now();
  nights = DATA.nights.filter((n) => {
    if (n.date < t || !n.grid) return false;
    if (n.date > t) return true;
    // drop tonight once the afterglow is over (sunset + 30 min, Toronto as reference)
    return now < +sunTimes(43.7, -79.4, n.date).set + 30 * 6e4;
  });
  if (!nights.length) { showError("The forecast is out of date. It refreshes every morning."); return; }
  const p = fromHash();
  if (p) select(p, false);
})();

/* ---------------- sunlight cursor trail: warm sparks that drift and fade within ~half a second ---------------- */
(function trail() {
  const cv = $("trail"), ctx = cv.getContext("2d");
  if (reduced || !matchMedia("(pointer: fine)").matches) { cv.remove(); return; }
  let W = 0, H = 0, parts = [], mouse = null, glow = null, running = false;
  const size = () => {
    const dpr = Math.min(2, devicePixelRatio || 1);
    W = innerWidth; H = innerHeight;
    cv.width = W * dpr; cv.height = H * dpr; cv.style.width = W + "px"; cv.style.height = H + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  size(); addEventListener("resize", size);
  const GLYPHS = "·.:*+'";
  addEventListener("pointermove", (e) => {
    const p = { x: e.clientX, y: e.clientY };
    if (mouse) {
      const n = Math.min(14, Math.ceil(Math.hypot(p.x - mouse.x, p.y - mouse.y) / 7));
      for (let i = 0; i < n; i++) {
        const k = i / n;
        parts.push({ x: mouse.x + (p.x - mouse.x) * k, y: mouse.y + (p.y - mouse.y) * k,
          vx: (Math.random() - 0.5) * 0.35, vy: (Math.random() - 0.5) * 0.35 - 0.12, life: 1, decay: 0.018 + Math.random() * 0.014,
          size: 10 + Math.random() * 14, glyph: Math.random() < 0.2 ? GLYPHS[(Math.random() * GLYPHS.length) | 0] : null });
      }
      if (parts.length > 500) parts.splice(0, parts.length - 500);
    }
    mouse = p;
    if (!glow) glow = { ...p };
    if (!running) { running = true; requestAnimationFrame(frame); }
  });
  document.addEventListener("mouseleave", () => { mouse = null; });
  function frame() {
    ctx.clearRect(0, 0, W, H);
    ctx.globalCompositeOperation = "lighter";
    for (const q of parts) {
      q.x += q.vx; q.y += q.vy; q.life -= q.decay;
      if (q.life <= 0) continue;
      const a = q.life * q.life, rad = q.size * (0.35 + 0.65 * q.life);
      const g = ctx.createRadialGradient(q.x, q.y, 0, q.x, q.y, rad); // white-hot core -> gold -> rose ember
      g.addColorStop(0, `rgba(255,236,190,${0.55 * a})`);
      g.addColorStop(0.35, `rgba(255,170,80,${0.32 * a})`);
      g.addColorStop(1, "rgba(255,90,110,0)");
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(q.x, q.y, rad, 0, Math.PI * 2); ctx.fill();
      if (q.glyph) { ctx.fillStyle = `rgba(255,214,150,${0.9 * a})`; ctx.font = "11px ui-monospace, Menlo, Consolas, monospace"; ctx.fillText(q.glyph, q.x + 4, q.y - 4); }
    }
    parts = parts.filter((q) => q.life > 0);
    if (glow && mouse) { // a small sun that eases after the pointer
      glow.x += (mouse.x - glow.x) * 0.22; glow.y += (mouse.y - glow.y) * 0.22;
      const g = ctx.createRadialGradient(glow.x, glow.y, 0, glow.x, glow.y, 46);
      g.addColorStop(0, "rgba(255,226,160,.35)"); g.addColorStop(0.3, "rgba(255,170,80,.14)"); g.addColorStop(1, "rgba(255,120,90,0)");
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(glow.x, glow.y, 46, 0, Math.PI * 2); ctx.fill();
    }
    // stop the loop once everything has faded and the glow has caught up, so an idle page costs nothing
    const settled = !mouse || (Math.abs(mouse.x - glow.x) < 0.5 && Math.abs(mouse.y - glow.y) < 0.5);
    if (parts.length || !settled) requestAnimationFrame(frame); else running = false;
  }
})();
