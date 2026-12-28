// Sky colours by minutes from sunset, blended between a grey evening and a vivid one.
const V = [
  [-60, ["#2f5b8c", "#7f9fbd", "#e6c998", "#ffdc96"]],
  [-20, ["#23406f", "#866f88", "#e59a5c", "#ffc66a"]],
  [0, ["#182450", "#6d406b", "#d95f3b", "#ffae52"]],
  [15, ["#0f1436", "#56264f", "#bb3a34", "#f57a3c"]],
  [40, ["#03050c", "#0d0f24", "#2c1730", "#6b2f2c"]],
];
const G = [
  [-60, ["#46525d", "#727d86", "#9a9fa1", "#aeada8"]],
  [-20, ["#343e48", "#5a646d", "#7f8486", "#97928b"]],
  [0, ["#232a32", "#3f474f", "#5d6164", "#777069"]],
  [15, ["#151a20", "#292f36", "#3d4145", "#524d4a"]],
  [40, ["#040507", "#0b0d11", "#15181c", "#212226"]],
];
const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
export const hex = (c) => "#" + c.map((v) => Math.round(Math.max(0, Math.min(1, v)) * 255).toString(16).padStart(2, "0")).join("");
export const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
function at(keys, t) {
  let i = 0;
  while (i < keys.length - 2 && t > keys[i + 1][0]) i++;
  const [t0, a] = keys[i], [t1, b] = keys[i + 1], k = clamp((t - t0) / (t1 - t0));
  return a.map((h, j) => mix(rgb(h), rgb(b[j]), k));
}
// how vivid the drawn sky is, from the chance: 8% is grey, 70% (about as high as forecasts go) is full colour
export const vividness = (p) => { const k = clamp((p - 0.08) / 0.62); return k * k * (3 - 2 * k); };
export function palette(t, q) {
  const v = at(V, t), g = at(G, t), [top, mid, low, horizon] = v.map((c, i) => mix(g[i], c, q));
  const dusk = clamp((t + 60) / 100);
  return {
    top, mid, low, horizon,
    sea: mix(mix(top, mid, 0.35), [0, 0, 0], 0.35 + dusk * 0.25),
    sun: mix(horizon, [1, 0.97, 0.88], 0.86),
    altitude: -t / 60 * 0.34, // sun height above the horizon, as a share of the sky
  };
}
