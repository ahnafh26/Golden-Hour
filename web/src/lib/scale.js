// One colour scale for "chance" everywhere: pins, lists, the map and its legend. Slate to ember to gold, always getting lighter.
const STOPS = [[0, [27, 32, 45]], [15, [52, 51, 70]], [27, [98, 67, 82]], [40, [166, 86, 72]], [54, [226, 137, 70]], [72, [255, 214, 138]]];
export const TOP = 72;
export function chanceRgb(v) {
  let i = 0; while (i < STOPS.length - 2 && v > STOPS[i + 1][0]) i++;
  const [a, x] = STOPS[i], [b, y] = STOPS[i + 1], k = Math.min(1, Math.max(0, (v - a) / (b - a)));
  return x.map((c, j) => c + (y[j] - c) * k);
}
export const chanceCss = (p) => (p == null ? "#6b675f" : `rgb(${chanceRgb(p * 100).map(Math.round).join(" ")})`);
export const LEGEND = `linear-gradient(90deg, ${STOPS.map(([v, c]) => `rgb(${c.join(" ")}) ${((v / TOP) * 100).toFixed(1)}%`).join(", ")})`;
