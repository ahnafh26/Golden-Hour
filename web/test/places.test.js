import assert from "node:assert/strict";
import test from "node:test";
import { ADDRESS_WAIT, findPlaces, MSG, readSuggestion, resolvePlace, split } from "../src/lib/places.js";

const night = { grid: { lat0: 41.5, lon0: -95.5, step: 0.5, nlat: 32, nlon: 44 }, spots: [{ name: "Barrie waterfront", lat: 44.39, lon: -79.69 }] };
const ok = (j) => Promise.resolve({ ok: true, json: () => Promise.resolve(j) });
const hang = (s) => new Promise((_, no) => s.addEventListener("abort", () => no(new Error("aborted"))));
const town = { results: [{ name: "Barrie", admin1: "Ontario", country_code: "CA", latitude: 44.4, longitude: -79.67 }] };
const addr = { features: [{ properties: { housenumber: "100", street: "Queen Street West", city: "Toronto", state: "Ontario" }, geometry: { coordinates: [-79.38, 43.65] } }] };
async function run(q, onTown, onAddr, signal, key, onEsri) {
  const seen = [], t0 = Date.now(), real = globalThis.fetch;
  globalThis.fetch = (u, o) => (u.includes("open-meteo") ? onTown(o.signal) : u.includes("arcgis") ? onEsri(u) : onAddr(o.signal));
  try { await findPlaces(q, night, signal, (r) => seen.push({ ...r, at: Date.now() - t0 }), key); } finally { globalThis.fetch = real; }
  return { seen, last: seen.at(-1), names: (r) => r.items.map((x) => x.name) };
}
test("a hanging address service does not hold up towns, and is given up on", async () => {
  const { seen, last, names } = await run("Barrie", () => ok(town), hang), first = seen.find((r) => names(r).includes("Barrie"));
  assert.ok(first.at < 500, `towns took ${first.at} ms`); assert.ok(first.busy);
  assert.ok(last.at >= ADDRESS_WAIT - 50 && last.at < ADDRESS_WAIT + 1000); assert.equal(last.busy, false); assert.equal(last.msg, "");
});
test("says the address service is the problem, not the address", async () => {
  assert.equal((await run("100 Queen Street West", () => ok({}), () => Promise.reject(new Error("down")))).last.msg, MSG.noAddress);
  assert.equal((await run("zzzz", () => ok({}), () => ok({ features: [] }))).last.msg, MSG.none);
  assert.equal((await run("zzzz", () => Promise.reject(new Error("x")), () => Promise.reject(new Error("x")))).last.msg, MSG.offline);
});
test("addresses come first when you type a number", async () => {
  const { last } = await run("100 Queen", () => ok(town), () => ok(addr)); assert.equal(last.items[0].name, "100 Queen Street West"); assert.equal(last.items[0].sub, "Toronto, Ontario"); assert.equal(last.msg, "");
});
test("a search you have typed past says nothing", async () => { const c = new AbortController(); c.abort(); assert.equal((await run("Barrie", () => ok(town), () => ok(addr), c.signal)).seen.length, 0); });
test("split finds the typed part", () => { assert.deepEqual(split("Barrie", "bar"), ["", "Bar", "rie"]); assert.deepEqual(split("Barrie", "x"), ["Barrie", "", ""]); });
test("the exact town leads, and far-away namesakes only show when nothing is nearby", async () => {
  const far = { name: "Barrie", country: "France", country_code: "FR", latitude: 45, longitude: 3 }, a = await run("barrie", () => ok({ results: [far, ...town.results] }), () => ok({}));
  assert.deepEqual(a.names(a.last), ["Barrie", "Barrie waterfront"]); assert.equal(a.last.items[0].sub, "Ontario");
  const b = await run("Paris", () => ok({ results: [{ ...far, name: "Paris" }] }), () => ok({})); assert.equal(b.last.items[0].off, true);
});
const sug = (text) => ({ text, magicKey: "m" }), never = () => { throw new Error("should not be called"); };
test("reads Esri suggestions and drops other provinces", () => {
  const a = readSuggestion(sug("CN Tower, 290 Bremner Blvd, Toronto, ON, M5J, CAN")); assert.equal(a.name, "CN Tower"); assert.equal(a.sub, "290 Bremner Blvd, Toronto, Ontario");
  assert.equal(readSuggestion(sug("100 Queen St, Winnipeg, MB, CAN")), null);
});
test("Esri answers first, one Barrie not two, and Photon is left alone", async () => {
  const { last } = await run("barrie", () => ok(town), never, undefined, "k", () => ok({ suggestions: [sug("Barrie, ON, CAN"), sug("Barrie Ave, Toronto, ON, M6C, CAN")] }));
  assert.deepEqual(last.items.map((x) => x.name), ["Barrie", "Barrie waterfront", "Barrie Ave"]); assert.equal(last.items[0].lat, 44.4);
});
test("Photon takes over when Esri says no", async () => {
  const { last } = await run("100 Queen", () => ok({}), () => ok(addr), undefined, "k", () => ok({ error: { code: 498, message: "Invalid Token" } })); assert.equal(last.items[0].lat, 43.65); assert.equal(last.msg, "");
});
test("a picked suggestion gets a position and is marked not to be saved", async () => {
  const real = globalThis.fetch; globalThis.fetch = () => ok({ candidates: [{ location: { x: -79.38, y: 43.65 } }] });
  try { const p = await resolvePlace(readSuggestion(sug("100 Queen St W, Toronto, ON, M5H 2N1, CAN")), undefined, "k"); assert.equal(p.lat, 43.65); assert.equal(p.temporary, true); assert.equal(p.magicKey, undefined); } finally { globalThis.fetch = real; }
});
