// Draws the Ontario scene on the home page: node scripts/shore.mjs
// The bottom edge of each picture is the waterline. Same seed, same trees.
import { writeFileSync } from "node:fs";

let seed = 11;
const rnd = () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const R = (a, b) => a + (b - a) * rnd(), n = (v) => Math.round(v * 10) / 10;

// a flat pad of white pine needles, ragged on top and swept downwind
function pad(cx, cy, w, h, lean) {
  let d = "", k = Math.max(7, Math.round(w / 4.5));
  const top = [], bot = [];
  for (let i = 0; i <= k; i++) {
    const u = i / k, env = Math.pow(Math.sin(Math.PI * Math.min(1, u * 0.93 + 0.05)), 0.62), x = cx + (u - 0.42) * w, y = cy - (u - 0.4) * w * lean;
    top.push([x + R(-1, 1), y - env * h * R(0.62, 1.1)]); bot.push([x, y + env * h * R(0.1, 0.34)]);
  }
  d += `M${n(top[0][0])} ${n(top[0][1])}` + top.slice(1).map((p) => `L${n(p[0])} ${n(p[1])}`).join("") + bot.reverse().map((p) => `L${n(p[0])} ${n(p[1])}`).join("") + "Z";
  let needles = "";
  for (let i = 0; i < k * 2.3; i++) {
    const p = top[Math.floor(rnd() * top.length)], l = h * R(0.28, 0.72), a = R(-1.75, -0.42);
    needles += `M${n(p[0] + R(-3, 3))} ${n(p[1] + R(0, h * 0.5))}l${n(Math.cos(a) * l)} ${n(Math.sin(a) * l)}`;
  }
  return [d, needles];
}
function pine(x, base, H, { lean = 0.16, spread = 0.36, bare = 0.34, levels = 9 } = {}) {
  const at = (u) => [x + H * lean * Math.pow(u, 1.55) + Math.sin(u * 7 + x) * H * 0.006, base - H * u];
  let fill = "", needle = "", limb = "";
  const W = H * 0.021, l = [], r = [];
  for (let i = 0; i <= 14; i++) { const u = i / 14, [a, b] = at(u), w = W * (1 - u * 0.86) * (i === 0 ? 1.7 : 1); l.push(`${n(a - w)} ${n(b)}`); r.unshift(`${n(a + w)} ${n(b)}`); }
  fill += `M${l.join("L")}L${r.join("L")}Z`;
  const branch = (u, len, dir) => {
    const [a, b] = at(u), rise = len * (dir > 0 ? R(0.1, 0.24) : R(0.02, 0.14)), ex = a + dir * len, ey = b - rise;
    limb += `M${n(a)} ${n(b)}Q${n(a + dir * len * 0.45)} ${n(b + len * 0.05)} ${n(ex)} ${n(ey)}`;
    const pads = len > H * 0.12 ? 3 : 2;
    for (let j = 0; j < pads; j++) {
      const v = pads === 1 ? 1 : 0.42 + (0.56 * j) / (pads - 1), px = a + dir * len * v, py = b - rise * v * v + len * 0.03 * (1 - v);
      const [d, s] = pad(px, py - H * 0.004, len * R(0.5, 0.68), H * R(0.026, 0.04), dir > 0 ? R(0.05, 0.16) : R(-0.1, 0.02)); fill += d; needle += s;
    }
  };
  for (let i = 0; i < levels; i++) {
    const u = bare + ((0.965 - bare) * (i + R(-0.18, 0.18))) / (levels - 1), shape = Math.sin(Math.PI * Math.min(1, 0.26 + 0.72 * ((u - bare) / (1 - bare))));
    branch(Math.min(0.97, Math.max(bare, u)), H * spread * shape * R(0.78, 1.12) + H * 0.035, 1);        // downwind side, long
    if (i % 3 !== 1) branch(Math.min(0.96, u + 0.02), (H * spread * shape * R(0.3, 0.52) + H * 0.02), -1); // windward side, short
  }
  const [tx, ty] = at(1), [d, s] = pad(tx + H * 0.012, ty + H * 0.016, H * 0.1, H * 0.045, 0.2); fill += d; needle += s;
  for (let i = 0; i < 3; i++) { const u = R(0.14, bare - 0.03), [a, b] = at(u), k = R(0.02, 0.05) * H; limb += `M${n(a)} ${n(b)}l${n(rnd() < 0.5 ? -k : k)} ${n(-k * 0.3)}`; } // dead stubs
  return { fill, needle, limb, w: H * 0.0062 };
}
const draw = (t) => `<path d="${t.fill}"/><path d="${t.limb}" fill="none" stroke="#0d070b" stroke-width="${n(t.w)}" stroke-linecap="round"/><path d="${t.needle}" fill="none" stroke="#0d070b" stroke-width="1.15" stroke-linecap="round"/>`;

// low shrubs and young spruce where the rock meets the trees
function spruce(x, y, h) { let l = "", r = ""; const k = 9; for (let i = 0; i <= k; i++) { const u = i / k, w = h * 0.17 * u * R(0.8, 1.15); l += `L${n(x - w)} ${n(y - h * (1 - u))}L${n(x - w * 0.45)} ${n(y - h * (1 - u) - h * 0.012)}`; r = `L${n(x + w * 0.45)} ${n(y - h * (1 - u) - h * 0.012)}L${n(x + w)} ${n(y - h * (1 - u))}` + r; } return `M${x} ${n(y - h * 1.04)}${l}${r}Z`; }

const W = 900, B = 640;
// glacier-smoothed granite: long low backs with a steeper lee side
const hump = (x, c, w, h, s = 1) => { const u = (x - c) / w; return h * Math.exp(-Math.pow(Math.abs(u), 2.2) * (u < 0 ? 1 : s)); };
const rock = (x) => B - Math.max(0, hump(x, 250, 150, 27, 1.4) + hump(x, 520, 190, 62, 1.6) + hump(x, 830, 230, 106) + hump(x, 700, 60, 9) - 5 + Math.sin(x * 0.05) * 1.2);
let top = `M20 ${B}`, ridge = ""; for (let x = 20; x <= W; x += 6) { const y = n(rock(x)); top += `L${x} ${y}`; ridge += `${ridge ? "L" : "M"}${x} ${y}`; }
top += `L${W} ${B}Z`;
const boulders = [[96, 17, 7], [138, 25, 10], [36, 9, 3.5]].map(([x, w, h]) => `M${x - w} ${B}C${x - w} ${B - h * 1.3} ${x + w * 0.6} ${B - h * 1.5} ${x + w} ${B}Z`).join("");
const trees = [pine(556, rock(556) + 6, 405, { lean: 0.2, spread: 0.4, levels: 9 }), pine(735, rock(735) + 8, 500, { lean: 0.13, spread: 0.33, bare: 0.3, levels: 11 }), pine(842, rock(842) + 8, 380, { lean: 0.17, spread: 0.36, bare: 0.26, levels: 9 }), pine(372, rock(372) + 5, 172, { lean: 0.26, spread: 0.46, bare: 0.3, levels: 6 })];
const small = [[640, 92], [668, 128], [792, 150], [880, 120], [598, 54], [450, 40]].map(([x, h]) => spruce(x, rock(x) + 5, h)).join("");
let shrubs = ""; for (const [a, b, h] of [[425, 500, 9], [585, 720, 17], [745, 900, 21]]) { shrubs += `M${a} ${n(rock(a) + 6)}`; for (let x = a; x < b; x += R(3, 7)) shrubs += `L${n(x)} ${n(rock(x) - h * R(0.3, 1))}L${n(x + 2)} ${n(rock(x) - h * R(0, 0.4))}`; shrubs += `L${b} ${n(rock(b) + 6)}Z`; }
const lx = 262, ly = rock(262) + 5, LH = 168, ys = (u) => n(ly - LH * u);
const light = `<g fill="#0d070b"><path d="M${lx - 21} ${ys(0)}L${lx - 11.5} ${ys(0.72)}H${lx + 11.5}L${lx + 21} ${ys(0)}Z"/><path d="M${lx - 17} ${ys(0.72)}h34v-4.5h-34zM${lx - 16} ${ys(0.72)}v-13M${lx + 16} ${ys(0.72)}v-13"/><path d="M${lx - 17} ${n(ly - LH * 0.72 - 15)}h34v1.6h-34z"/><path d="M${lx - 13} ${ys(0.89)}h26L${lx + 4} ${ys(0.965)}h-8zM${lx - 1.2} ${ys(0.96)}h2.4V${ys(1.03)}h-2.4z"/><path d="M${lx + 14} ${ys(0)}v-26l17-13 17 13v26z"/></g>
<rect x="${lx - 8.5}" y="${ys(0.89)}" width="17" height="${n(LH * 0.14)}" fill="#ffe9b8"/><path d="M${lx - 8.5} ${ys(0.89)}v${n(LH * 0.14)}M${lx} ${ys(0.89)}v${n(LH * 0.14)}M${lx + 8.5} ${ys(0.89)}v${n(LH * 0.14)}" stroke="#0d070b" stroke-width="2"/><circle class="lamp" cx="${lx}" cy="${ys(0.82)}" r="46" fill="url(#lamp)"/>`;
writeFileSync(new URL("../public/shore.svg", import.meta.url), `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${B}" width="${W}" height="${B}"><style>.lamp{animation:l 5s ease-in-out infinite}@keyframes l{0%,100%{opacity:.45}50%{opacity:1}}@media(prefers-reduced-motion:reduce){.lamp{animation:none}}</style><defs><radialGradient id="lamp"><stop offset="0" stop-color="#ffedc4" stop-opacity=".95"/><stop offset=".3" stop-color="#ffd38a" stop-opacity=".4"/><stop offset="1" stop-color="#ffd38a" stop-opacity="0"/></radialGradient><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a161c"/><stop offset="1" stop-color="#0d070b"/></linearGradient><linearGradient id="r" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#ffb877" stop-opacity="1"/><stop offset=".55" stop-color="#ff9a5c" stop-opacity=".7"/><stop offset="1" stop-color="#ff9a5c" stop-opacity="0"/></linearGradient></defs><g fill="#0d070b">${trees.map(draw).join("")}<path d="${small}"/><path d="${shrubs}"/></g>${light}<path d="${top}${boulders}" fill="url(#g)"/><path d="${ridge}" fill="none" stroke="url(#r)" stroke-width="2.4"/></svg>\n`);

// a Great Lakes lighthouse for the tip of the rock (added to shore.svg below)
// far islands: thin, with a jagged treeline
let isles = "";
for (const [a, b, h] of [[0, 330, 15], [420, 560, 8], [600, 632, 4], [1150, 1290, 7], [1370, 1600, 16]]) {
  isles += `M${a} 40`; for (let x = a; x <= b; x += R(2, 5)) { const u = (x - a) / (b - a), e = Math.pow(Math.sin(Math.PI * Math.min(1, Math.max(0, a === 0 ? 0.5 + u / 2 : b === 1600 ? u / 2 : u))), 0.6); isles += `L${n(x)} ${n(40 - h * e * R(0.55, 1.15))}`; } isles += `L${b} 40Z`;
}
writeFileSync(new URL("../public/isles.svg", import.meta.url), `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 40" width="1600" height="40"><path d="${isles}" fill="#1c0f16"/></svg>\n`);

// Toronto from the lake. Heights are to scale with the CN Tower (553 m = 200 units).
const m = 200 / 553, G = 200, cx = 326;
const box = (x, w, h, cap = "") => `M${n(x)} ${G}V${n(G - h * m)}${cap}H${n(x + w)}V${G}Z`;
const at = (h) => n(G - h * m);
const tower = `M${cx - 7.6} ${G}C${cx - 4.2} ${at(110)} ${cx - 2.6} ${at(220)} ${cx - 2.3} ${at(330)}H${cx + 2.3}C${cx + 2.6} ${at(220)} ${cx + 4.2} ${at(110)} ${cx + 7.6} ${G}Z`
  + `M${cx - 3} ${at(328)}L${cx - 8.2} ${at(336)}Q${cx - 10.2} ${at(341)} ${cx - 8.4} ${at(346)}L${cx - 9.4} ${at(349)}V${at(355)}L${cx - 6.6} ${at(364)}H${cx - 3}V${at(370)}H${cx + 3}V${at(364)}H${cx + 6.6}L${cx + 9.4} ${at(355)}V${at(349)}L${cx + 8.4} ${at(346)}Q${cx + 10.2} ${at(341)} ${cx + 8.2} ${at(336)}L${cx + 3} ${at(328)}Z`
  + `M${cx - 1.9} ${at(366)}L${cx - 1.5} ${at(443)}H${cx + 1.5}L${cx + 1.9} ${at(366)}ZM${cx - 1.6} ${at(441)}L${cx - 3.3} ${at(446)}V${at(451)}L${cx - 1.6} ${at(457)}H${cx + 1.6}L${cx + 3.3} ${at(451)}V${at(446)}L${cx + 1.6} ${at(441)}Z`
  + `M${cx - 1} ${at(455)}V${at(500)}H${cx - 0.6}V${at(553)}H${cx + 0.6}V${at(500)}H${cx + 1}V${at(455)}Z`;
seed = 5;
let city = "", lights = "";
const put = (x, w, h, cap) => { city += box(x, w, h, cap); for (let i = 0; i < (w * h) / 420; i++) lights += `M${n(x + R(1.4, w - 2))} ${n(G - R(8, h * m - 5))}h.9`; };
for (let x = 4; x < 262; x += R(8, 15)) put(x, R(6.5, 11), R(34, 92) + 70 * Math.exp(-Math.pow((x - 205) / 60, 2)) * rnd()); // condos along the lake
for (let x = 336; x < 396; x += R(8, 12)) put(x, R(7, 10), R(60, 130));
put(341, 9, 174); put(352, 11.5, 223); put(365, 12.5, 298, `v-3h3v3`); put(379, 9, 239); put(389.5, 10.5, 275, `h3.4v-5h3.6v5`); put(401, 6, 168); put(408, 5, 96); put(414, 5, 52); // the financial district, east of the tower
city += `M270 ${G}V${at(34)}C272 ${at(92)} 312 ${at(92)} 315 ${at(34)}V${G}Z`; // the dome at Rogers Centre
city += `M0 ${G}V${at(16)}` + (() => { let d = ""; for (let x = 0; x <= 420; x += R(3, 6)) d += `L${n(x)} ${at(R(10, 24))}`; return d; })() + `V${G}Z`; // trees on the islands
writeFileSync(new URL("../public/toronto.svg", import.meta.url), `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 200" width="420" height="200"><g fill="#24131c"><path d="${city}"/><path d="${tower}"/></g><path d="${lights}" stroke="#ffd592" stroke-width="1" opacity=".75"/><circle cx="${cx}" cy="${at(500)}" r="1.1" fill="#ff8a6a"/></svg>\n`);

// Parliament Hill: Centre Block, the Peace Tower and the round library behind it
const roof = (x, w, h, r) => `M${x} 100V${100 - h}L${x + r * 0.45} ${100 - h - r}H${x + w - r * 0.45}L${x + w} ${100 - h}V100Z`;
const spire = (x, w, h, t) => `M${x - w / 2} 100V${100 - h}L${x} ${100 - h - t}L${x + w / 2} ${100 - h}V100Z`;
let hill = "M0 100V96"; for (let x = 0; x <= 260; x += R(3, 6)) hill += `L${n(x)} ${n(97 - 15 * Math.pow(Math.sin((Math.PI * x) / 260), 0.5) * R(0.75, 1.1))}`; hill += "V100Z";
const pk = (d) => `<g transform="translate(0 -12)"><path d="${d}"/></g>`;
const hall = roof(62, 136, 19, 8) + roof(58, 20, 24, 12) + roof(182, 20, 24, 12) + roof(100, 60, 21, 9) + spire(82, 5, 28, 13) + spire(178, 5, 28, 13) + spire(130, 13, 57, 25) + "M123 44h14v-3h-14zM123.2 43v-8h2v8zM134.8 43v-8h2v8zM129.5 20h1v-13h-1z";
writeFileSync(new URL("../public/hill.svg", import.meta.url), `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 100" width="260" height="100"><g fill="#24131c">${pk(hall)}<path d="${hill}"/></g><circle cx="130" cy="43.500" r="2.300" fill="#ffd592" opacity=".85"/></svg>\n`);

// a paddler in a cedar canoe
writeFileSync(new URL("../public/canoe.svg", import.meta.url), `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 80" width="160" height="80"><g fill="#0d070b"><path d="M6 46C5 41 8 38 12 38C16 47 28 50 44 50.500H116C132 50 144 47 148 38C152 38 155 41 154 46C152 56 140 61 122 61H38C20 61 8 56 6 46Z"/><path d="M98 52C96 40 97 31 102 26C107 22 114 25 115 32C116 40 116 46 114 52Z"/><circle cx="106.500" cy="16.500" r="6"/><path d="M96.500 14.500C100 13.500 113 13 117.500 14.800C113 12.700 113 9 107 9C101 9 101 12.700 96.500 14.500Z"/></g><path d="M104 29L91 34L84 28M112 30L98 41L89 46" fill="none" stroke="#0d070b" stroke-width="4.200" stroke-linecap="round" stroke-linejoin="round"/><path d="M83 22L90.500 56" stroke="#0d070b" stroke-width="2" stroke-linecap="round"/><path d="M89 53C87 58 90 67 93 67C96 67 95 57 92 52Z" fill="#0d070b"/><path d="M14 65H146M34 69.500H122" stroke="#0d070b" stroke-width="1.400" stroke-linecap="round" opacity=".4"/></svg>\n`);
