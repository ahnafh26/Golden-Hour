// Runs the current site's own functions beside the ported ones and requires identical answers.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
import * as F from "../src/lib/forecast.js";

const read = (f) => readFileSync(new URL(`../../docs/${f}`, import.meta.url), "utf8");
const html = read("index.html");
const script = html.slice(html.indexOf('<script>\n"use strict"') + 8);
const part = (from, to) => { const a = script.indexOf(from), b = script.indexOf(to, a); assert.ok(a >= 0 && b > a, `${from} not found in the old page`); return script.slice(a, b); };
const old = vm.createContext({ Date, Intl, Math, atob, Uint8Array });
vm.runInContext(`const TZ="America/Toronto"; const cap=(s)=>s?s[0].toUpperCase()+s.slice(1):s;
${part("function solar", "function countTo")}
let RAYS=null; const rayCache={};
${part("function profileAt", "function drawDiagram")}
${part("const COMPASS", "const KIND")}
${part("function confidence", "function show(p)")}
function setup(d,n,r){DATA=d;NOW=n;RAYS=r;nights=d.nights;}
function setIdx(i){nightIdx=i}
globalThis.api={setup,setIdx,lookup,sunTimes,verdict,reasons,confidence,profileAt,bearing,km};`, old);
const api = old.api, same = (a, b, m) => assert.deepEqual(JSON.parse(JSON.stringify(a)), JSON.parse(JSON.stringify(b)), m);

const data = JSON.parse(read("data.json")), rays = JSON.parse(read("rays.json"));
const real = JSON.parse(read("nowcast.json"));
const nights = data.nights;
const points = [];
for (let la = 41; la <= 51; la += 0.37) for (let lo = -91.5; lo <= -73.5; lo += 0.41) points.push([la, lo]);

for (const [label, now] of [["forecast only", null], ["with satellite update", { ...real, date: nights[0].date }]]) {
  test(`matches the current site: ${label}`, () => {
    const ctx = { data, now, rays }; api.setup(data, now, rays);
    let covered = 0;
    nights.forEach((n, k) => {
      api.setIdx(k);
      for (const [la, lo] of points) {
        const a = api.lookup(n, la, lo), b = F.lookup(ctx, n, la, lo);
        same(a, b, `${n.date} ${la},${lo}`);
        same(api.sunTimes(la, lo, n.date), F.sunTimes(la, lo, n.date));
        if (!a) continue;
        covered++;
        same(api.confidence(n, a), F.confidence(n, b, k));
        same(api.profileAt(n, la, lo), F.profileAt(ctx, n, la, lo));
        assert.equal(api.verdict(a.p)[0], F.verdict(b.p));
      }
    });
    assert.ok(covered > 500, `only ${covered} covered points compared`);
  });
}
test("links round-trip and bad ones are ignored", () => {
  const p = { name: "Côte, St. ~ x", lat: 44.389, lon: -79.69, date: "2026-12-28" };
  const q = F.parseHash(F.hashOf(p));
  assert.equal(q.name, p.name); assert.equal(q.lat, p.lat); assert.equal(q.date, p.date);
  assert.equal(F.parseHash("#nope"), null); assert.equal(F.parseHash("#%E0%A4%A"), null);
});
