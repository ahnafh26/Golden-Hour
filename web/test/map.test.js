import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { chanceAt } from "../src/lib/grid.js";
import { chanceRgb } from "../src/lib/scale.js";

const data = JSON.parse(readFileSync(new URL("../../docs/data.json", import.meta.url)));
test("map value equals the forecast at every grid point away from the seam", () => {
  let n = 0;
  for (const night of data.nights) for (const [g, inset] of [[night.fine, 0.5], [night.fine ? null : night.grid, 0]]) {
    if (!g) continue;
    for (let i = 0; i < g.nlat; i++) for (let j = 0; j < g.nlon; j++) {
      const m = Math.min(i, j, g.nlat - 1 - i, g.nlon - 1 - j) * g.step, v = g.p[i * g.nlon + j];
      if (m < inset || v < 0) continue;
      assert.ok(Math.abs(chanceAt(night, g.lat0 + i * g.step, g.lon0 + j * g.step) - v) < 0.01); n++;
    }
  }
  assert.ok(n > 2000);
});
test("a higher chance is always a lighter colour", () => {
  const lum = (v) => { const [r, g, b] = chanceRgb(v); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  for (let v = 1; v <= 72; v++) assert.ok(lum(v) > lum(v - 1), `at ${v}%`);
});
