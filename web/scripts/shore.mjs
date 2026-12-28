// Draws the Georgian Bay shoreline on the home page: node scripts/shore.mjs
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
writeFileSync(new URL("../public/shore.svg", import.meta.url), `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${B}" width="${W}" height="${B}"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a161c"/><stop offset="1" stop-color="#0d070b"/></linearGradient><linearGradient id="r" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#ffb877" stop-opacity="1"/><stop offset=".55" stop-color="#ff9a5c" stop-opacity=".7"/><stop offset="1" stop-color="#ff9a5c" stop-opacity="0"/></linearGradient></defs><g fill="#0d070b">${trees.map(draw).join("")}<path d="${small}"/><path d="${shrubs}"/></g><path d="${top}${boulders}" fill="url(#g)"/><path d="${ridge}" fill="none" stroke="url(#r)" stroke-width="2.4"/></svg>\n`);

// far islands: thin, with a jagged treeline
let isles = "";
for (const [a, b, h] of [[0, 330, 15], [420, 560, 8], [600, 632, 4], [1150, 1290, 7], [1370, 1600, 16]]) {
  isles += `M${a} 40`; for (let x = a; x <= b; x += R(2, 5)) { const u = (x - a) / (b - a), e = Math.pow(Math.sin(Math.PI * Math.min(1, Math.max(0, a === 0 ? 0.5 + u / 2 : b === 1600 ? u / 2 : u))), 0.6); isles += `L${n(x)} ${n(40 - h * e * R(0.55, 1.15))}`; } isles += `L${b} 40Z`;
}
writeFileSync(new URL("../public/isles.svg", import.meta.url), `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 40" width="1600" height="40"><path d="${isles}" fill="#1c0f16"/></svg>\n`);
