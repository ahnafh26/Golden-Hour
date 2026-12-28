// Forecast maths, ported unchanged from docs/index.html (test/parity.test.js compares the two).
export const TZ = "America/Toronto";
export const cap = (s) => (s ? s[0].toUpperCase() + s.slice(1) : s);

function solar(y, m, d, h) {
  const n = Math.round((Date.UTC(y, m - 1, d) - Date.UTC(y, 0, 0)) / 864e5), g = ((2 * Math.PI) / 365) * (n - 1 + (h - 12) / 24);
  return {
    eqt: 229.18 * (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g) - 0.014615 * Math.cos(2 * g) - 0.040849 * Math.sin(2 * g)),
    dec: 0.006918 - 0.399912 * Math.cos(g) + 0.070257 * Math.sin(g) - 0.006758 * Math.cos(2 * g) + 0.000907 * Math.sin(2 * g) - 0.002697 * Math.cos(3 * g) + 0.00148 * Math.sin(3 * g),
  };
}
export function sunTimes(lat, lon, iso) {
  const [y, m, d] = iso.split("-").map(Number), o = {}, la = (lat * Math.PI) / 180;
  for (const [k, h, s] of [["rise", 12, -1], ["set", 23, 1]]) {
    const { eqt, dec } = solar(y, m, d, h);
    const ha = (Math.acos(Math.max(-1, Math.min(1, Math.cos((90.833 * Math.PI) / 180) / (Math.cos(la) * Math.cos(dec)) - Math.tan(la) * Math.tan(dec)))) * 180) / Math.PI;
    o[k] = new Date(Date.UTC(y, m - 1, d) + (720 - 4 * lon - eqt + s * 4 * ha) * 6e4);
    if (k === "set") o.az = 360 - (Math.acos(Math.max(-1, Math.min(1, Math.sin(dec) / Math.cos(la)))) * 180) / Math.PI;
  }
  return o;
}

const fT = new Intl.DateTimeFormat("en-US", { timeZone: TZ, hour: "numeric", minute: "2-digit" });
export const hm = (d) => fT.format(d).replace(/\s/, "\u00a0");
export const today = () => new Intl.DateTimeFormat("en-CA", { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
const plus = (iso, k) => { const [y, m, d] = iso.split("-").map(Number); return new Date(Date.UTC(y, m - 1, d + k)).toISOString().slice(0, 10); };
const day = (opts) => { const f = new Intl.DateTimeFormat("en-US", { timeZone: "UTC", ...opts }); return (iso) => f.format(new Date(iso + "T12:00Z")); };
const weekday = day({ weekday: "long" });
export const shortDate = day({ month: "short", day: "numeric" });
export const longDate = day({ weekday: "long", month: "long", day: "numeric" });
export const dayName = (iso) => (iso === today() ? "Tonight" : iso === plus(today(), 1) ? "Tomorrow" : weekday(iso));

export const inGrid = (g, la, lo) => la >= g.lat0 && la <= g.lat0 + g.step * (g.nlat - 1) && lo >= g.lon0 && lo <= g.lon0 + g.step * (g.nlon - 1);

// the last-hour satellite update for a point, or null: only for its own evening, and only once it's been issued
function nowAt(now, n, kind, i, len) {
  const a = now && now.date === n.date && now[kind];
  return a && a.length === len && a[i] >= 0 ? a[i] / 100 : null;
}
// The forecast for the weather cell a location falls in. No interpolation between cells: the weather data
// can't tell two streets apart, so the page shouldn't pretend to. p < 0 = not forecastable.
export function lookup(ctx, n, la, lo) {
  const { data, now } = ctx, g = n.grid;
  if (!g || !inGrid(g, la, lo)) return null;
  const ni = Math.round((la - g.lat0) / g.step), nj = Math.round((lo - g.lon0) / g.step), i = ni * g.nlon + nj;
  if (g.p[i] < 0) return null;
  const ca = g.ca_q ? g.ca_q[i] : -1, fg = n.fine;
  if (fg && inGrid(fg, la, lo)) {
    const fr = Math.round((la - fg.lat0) / fg.step), fc = Math.round((lo - fg.lon0) / fg.step), fi = fr * fg.nlon + fc;
    if (fg.p[fi] >= 0) {
      const u = nowAt(now, n, "fine", fi, fg.p.length), p0 = fg.p[fi] / 100;
      return { p: u ?? p0, p0, now: u !== null, ca, hm: fg.high_mid[fi], ls: fg.low_sun[fi], lo: fg.low_over[fi], sm: fg.smoke[fi], ni, nj,
        water: fg.water[fi], fine: true, cell: { lat: fg.lat0 + fr * fg.step, lon: fg.lon0 + fc * fg.step, km: 5 } };
    }
  }
  const u = nowAt(now, n, "grid", i, g.p.length), p0 = g.p[i] / 100;
  return { p: u ?? p0, p0, now: u !== null, ca, hm: g.high_mid[i], ls: g.low_sun[i], lo: g.low_over[i], sm: g.smoke[i], ni, nj,
    water: g.water ? g.water[i] : -1, cell: { lat: g.lat0 + ni * g.step, lon: g.lon0 + nj * g.step, km: data.resolution_km || 25 } };
}
export const spotsFor = ({ now }, n) =>
  n.spots.map((s) => { const v = now && now.date === n.date && now.spots ? now.spots[s.name] : undefined; return v === undefined ? s : { ...s, p: v }; });

export const km = (a, b, c, d) => { const r = Math.PI / 180, x = Math.sin(((c - a) * r) / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin(((d - b) * r) / 2) ** 2; return 12742 * Math.asin(Math.sqrt(x)); };

// How the chance compares with a typical evening (~25%). The words describe the comparison, not a promise.
export const verdict = (p) => (p >= 0.4 ? "Well above average" : p >= 0.3 ? "Above average" : p >= 0.2 ? "About average" : p >= 0.12 ? "Below average" : "Unlikely");

function reasons(f) {
  return [
    ["High/mid cloud", f.hm >= 35 && f.hm <= 85 ? "good" : f.hm < 15 ? "bad" : "ok",
      f.hm >= 35 && f.hm <= 85 ? "plenty of high/mid cloud to catch the colour" : f.hm > 85 ? "a thick deck up high. it can glow, or just stay grey" : f.hm >= 15 ? "a little high cloud. some colour, not a full sky" : "hardly any cloud up high to light up"],
    ["Clear toward sun", f.ls < 25 ? "good" : f.ls < 60 ? "ok" : "bad",
      f.ls < 25 ? "the horizon toward the sun looks clear" : f.ls < 60 ? "some low cloud may block part of the light" : "low cloud toward the sunset will likely block the light"],
    ["Low overhead", f.lo < 30 ? "good" : f.lo < 70 ? "ok" : "bad",
      f.lo < 30 ? "no low overcast overhead" : f.lo < 70 ? "patchy low cloud overhead" : "low overcast overhead tends to keep it grey"],
    ["Smoke", f.sm === 3 ? "bad" : f.sm === 2 ? "ok" : "good",
      ["no wildfire smoke toward the sun", "light smoke can deepen the reds", "medium smoke can mute the colours", "heavy smoke usually washes it out"][f.sm] || "no smoke analysis today"],
  ];
}
export function headline(f) {
  const R = reasons(f), pos = R.filter((r) => r[1] === "good" && r[0] !== "Smoke" && r[0] !== "Low overhead").map((r) => r[2]), neg = R.filter((r) => r[1] === "bad").map((r) => r[2]);
  const why = [pos.slice(0, 2).join(" and "), neg.slice(0, 2).join(" and ")].filter(Boolean).join(", but ");
  // the reasons come from the weather models, so say so once the satellite has moved the number
  return !why ? "" : f.now && Math.abs(Math.round(f.p * 100) - Math.round(f.p0 * 100)) >= 3 ? `Before the update: ${why}.` : `${cap(why)}.`;
}
export function satelliteNote(f) {
  if (!f.now) return null;
  const was = Math.round(f.p0 * 100), k = Math.round(f.p * 100) - was;
  return Math.abs(k) < 3 ? `The clouds look much as forecast (was ${was}%).` : k > 0 ? `The clouds look better than forecast, so the chance went up from ${was}%.` : `The clouds look worse than forecast, so the chance came down from ${was}%.`;
}

// rule-of-thumb confidence: how settled the forecast is, kept separate from the probability itself
export function confidence(n, f, nightIdx) {
  const why = [], short = []; let score = 0;
  const lead = n.lead_hours ? (n.lead_hours[0] + n.lead_hours[1]) / 2 : 10 + 24 * nightIdx;
  if (lead > 40) score += 2; else if (lead > 22) score += 1;
  if (lead > 22) short.push(`Uses a weather run from ${Math.round(lead)} hours before sunset`);
  why.push(`${Math.round(lead)} h ahead`);
  const g = n.grid, ps = [];
  for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) {
    const i = f.ni + di, j = f.nj + dj;
    if (i >= 0 && j >= 0 && i < g.nlat && j < g.nlon && g.p[i * g.nlon + j] >= 0) ps.push(g.p[i * g.nlon + j]);
  }
  const lo = ps.length ? Math.min(...ps) : Math.round(f.p * 100), hi = ps.length ? Math.max(...ps) : lo;
  if (hi - lo >= 15) { score += 1; why.push(`neighbouring areas range ${lo}–${hi}%`); short.unshift(`Nearby forecasts range from ${lo}% to ${hi}%`); } else why.push("neighbouring areas agree");
  const sq = g.spread_q ? g.spread_q[f.ni * g.nlon + f.nj] : -1;
  if (sq === 3) { score += 1; why.push("cloud varies a lot across the sunset sky"); short.push("Cloud varies a lot across the sunset sky"); }
  else if (sq >= 0 && sq <= 1) why.push("cloud is similar across the sunset sky");
  // measured on 1,400+ evenings: same-day forecasts rank evenings clearly better when the two models agree
  if (f.ca === 2) { score += 1; why.push("Canada's HRDPS model disagrees with NOAA about the cloud"); short.unshift("Canadian and US models disagree about the cloud"); }
  else if (f.ca === 0) { why.push("Canada's HRDPS model agrees with NOAA about the cloud"); if (!short.length) short.push("Canadian and US models agree about the cloud"); }
  if (f.sm < 0) { score += 1; why.push("smoke data missing"); short.push("Smoke data is missing"); }
  return { lvl: score === 0 ? "higher" : score <= 1 ? "moderate" : "lower", why: why.join(" · "), short: `${short[0] || "Nearby forecasts agree"}.`, lo, hi };
}

const rayCache = new Map();
export function profileAt(ctx, n, la, lo) {
  const { rays, data } = ctx, r = rays && rays.version === data.version && rays.nights && rays.nights[n.date], g = n.grid;
  if (!r || !g) return null;
  const key = `${rays.version}|${n.date}`;
  if (!rayCache.has(key)) rayCache.set(key, Object.fromEntries(["L", "M", "H"].map((k) => [k, Uint8Array.from(atob(r[k]), (c) => c.charCodeAt(0))])));
  const ni = Math.round((la - g.lat0) / g.step), nj = Math.round((lo - g.lon0) / g.step), D = r.dist.length, o = (ni * g.nlon + nj) * D;
  const b = rayCache.get(key), cut = (a) => Array.from(a.subarray(o, o + D));
  return { dist: r.dist, L: cut(b.L), M: cut(b.M), H: cut(b.H) };
}
// the farthest point (from you) where low cloud is thick enough to stop the low sun's light
export function blockAt(prof) {
  let block = null;
  prof.dist.forEach((d, i) => { if (d >= 50 && prof.L[i] >= 60 && (block === null || d > block)) block = d; });
  return block;
}
const DIRWORD = { SW: "southwest", WSW: "west-southwest", W: "west", WNW: "west-northwest", NW: "northwest", NNW: "north-northwest", SSW: "south-southwest" };
export const dirWord = (dir) => DIRWORD[dir] || dir;
export function profileCaption(prof, dir) {
  const block = blockAt(prof), lit = block === null, near = (a) => (a[0] + a[1] + a[2] + a[3]) / 4;
  const upper = Math.max(near(prof.H), near(prof.M)), low = near(prof.L), toward = DIRWORD[dir] || dir;
  return low >= 70 ? "Low overcast above you will probably keep the sky grey."
    : !lit && upper >= 30 ? `There's high cloud to catch colour, but low cloud about ${block} km ${toward} could block the light.`
    : !lit ? `Low cloud about ${block} km ${toward} could block the light.`
    : upper >= 30 ? `The path ${toward} looks clear, so light can reach the high cloud above you.`
    : `The path ${toward} looks clear, but there's little cloud above you to light up.`;
}

export function analogFor(analogs, f) {
  const w = analogs.smoke_weight, v = [f.hm, f.ls, f.lo, Math.max(0, f.sm)];
  let best = null, bd = Infinity;
  for (const gr of analogs.groups) {
    const c = gr.center, d = (c[0] - v[0]) ** 2 + (c[1] - v[1]) ** 2 + (c[2] - v[2]) ** 2 + ((c[3] - v[3]) * w) ** 2;
    if (d < bd) { bd = d; best = gr; }
  }
  return best;
}

const COMPASS = ["north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest"];
export function bearing(a, b, c, d) {
  const r = Math.PI / 180, y = Math.sin((d - b) * r) * Math.cos(c * r), x = Math.cos(a * r) * Math.sin(c * r) - Math.sin(a * r) * Math.cos(c * r) * Math.cos((d - b) * r);
  return COMPASS[Math.round((((Math.atan2(y, x) / r + 360) % 360) / 45)) % 8];
}
const DIRS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"];
export const dirOf = (az) => DIRS[Math.round(az / 22.5) % 16];
export function destination(lat, lon, az, dist) {
  const r = Math.PI / 180, a = dist / 6371, la = lat * r, z = az * r;
  const la2 = Math.asin(Math.sin(la) * Math.cos(a) + Math.cos(la) * Math.sin(a) * Math.cos(z));
  return [la2 / r, lon + Math.atan2(Math.sin(z) * Math.sin(a) * Math.cos(la), Math.cos(a) - Math.sin(la) * Math.sin(la2)) / r];
}

export const hashOf = (p) => `#${p.lat.toFixed(3)},${p.lon.toFixed(3)},${encodeURIComponent(p.name)}${p.date ? "~" + p.date : ""}`;
export function parseHash(hash) {
  let h; try { h = decodeURIComponent(hash.replace(/^#/, "")); } catch { return null; }
  const m = h.match(/^(-?[\d.]+),(-?[\d.]+),(.+?)(?:~(\d{4}-\d\d-\d\d))?$/);
  return m && isFinite(+m[1]) && isFinite(+m[2]) ? { name: m[3], sub: "", kind: "town", lat: +m[1], lon: +m[2], ...(m[4] ? { date: m[4] } : {}) } : null;
}
// GPS, dropped pins and street addresses are never put in shared links, cards or reports as-is
export const isPrecise = (p) => p.kind === "gps" || p.kind === "pin" || p.kind === "address";

export const issuedAt = (data) => Date.parse(data.issued || data.generated);
export const ageHours = (data) => (Date.now() - issuedAt(data)) / 36e5;
export const whenText = (data) => new Date(issuedAt(data)).toLocaleString("en-US", { timeZone: TZ, month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
export function upcoming(data) {
  const t = today();
  return data.nights.filter((n) => n.grid && (n.date > t || (n.date === t && Date.now() < +sunTimes(43.7, -79.4, n.date).set + 30 * 6e4)));
}
