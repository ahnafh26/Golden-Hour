const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
export const ease = (k) => { k = clamp(k, 0, 1); return k * k * (3 - 2 * k); };

// smooth value between the four nearest grid points, or null outside the grid
function sample(g, la, lo) {
  const y = (la - g.lat0) / g.step, x = (lo - g.lon0) / g.step;
  if (x < 0 || y < 0 || x > g.nlon - 1 || y > g.nlat - 1) return null;
  const i = Math.min(g.nlat - 2, Math.floor(y)), j = Math.min(g.nlon - 2, Math.floor(x)), fy = y - i, fx = x - j;
  let s = 0, w = 0;
  for (const [r, c, k] of [[i, j, (1 - fy) * (1 - fx)], [i, j + 1, (1 - fy) * fx], [i + 1, j, fy * (1 - fx)], [i + 1, j + 1, fy * fx]]) { const v = g.p[r * g.nlon + c]; if (v >= 0) { s += v * k; w += k; } }
  return w > 0 ? s / w : null;
}
// chance in percent at any point: the detailed grid where there is one, easing into the coarse grid at its edge
export function chanceAt(night, la, lo) {
  const wide = sample(night.grid, la, lo), g = night.fine, fine = g && sample(g, la, lo);
  if (fine == null) return wide;
  if (wide == null) return fine;
  const edge = Math.min(la - g.lat0, g.lat0 + g.step * (g.nlat - 1) - la, lo - g.lon0, g.lon0 + g.step * (g.nlon - 1) - lo);
  return wide + (fine - wide) * ease(edge / 0.45);
}
