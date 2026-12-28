// Place search. Each service reports as soon as it answers, so a slow one can never hold up the others.
import { inGrid } from "./forecast.js";

export const ADDRESS_WAIT = 3000, TOWN_WAIT = 6000;
// public by design: it only works from the live site and can only look up addresses. Without it, Photon does the job.
const KEY = import.meta.env?.VITE_ESRI_KEY || "", ESRI = "https://geocode-api.arcgis.com/arcgis/rest/services/World/GeocodeServer";
const ONTARIO = "-95.2,41.6,-74.3,52.0";
export const MSG = {
  none: "No matches. Try a nearby town.",
  noAddress: "Address search isn't answering. Try your town.",
  offline: "Search is offline. Try “Use my location”.",
};

async function getJson(url, signal, ms) {
  if (signal?.aborted) throw new Error("aborted");
  const c = new AbortController(), stop = () => c.abort(), timer = setTimeout(stop, ms);
  signal?.addEventListener("abort", stop, { once: true });
  try { const r = await fetch(url, { signal: c.signal }); if (!r.ok) throw new Error(r.status); return await r.json(); }
  finally { clearTimeout(timer); signal?.removeEventListener("abort", stop); }
}
const towns = (q, signal) => getJson(`https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(q)}&count=10&language=en&format=json`, signal, TOWN_WAIT)
  .then((j) => (j.results || []).map((x) => ({ name: x.name, sub: [x.admin1, x.country_code === "CA" ? "" : x.country].filter(Boolean).join(", "), kind: "town", lat: x.latitude, lon: x.longitude })));
const photon = (q, signal) => getJson(`https://photon.komoot.io/api/?q=${encodeURIComponent(q)}&limit=6&lang=en&bbox=${ONTARIO}`, signal, ADDRESS_WAIT)
  .then((j) => (j.features || []).map((f) => {
    const p = f.properties || {}, [lon, lat] = f.geometry.coordinates;
    return { name: [p.housenumber, p.street].filter(Boolean).join(" ") || p.name || "", sub: [p.housenumber || p.street ? p.city || p.district : "", p.state].filter(Boolean).join(", "), kind: p.housenumber ? "address" : "town", lat, lon };
  }).filter((x) => x.name));

async function esri(path, params, key, signal) {
  const j = await getJson(`${ESRI}/${path}?${new URLSearchParams({ f: "json", ...params, token: key })}`, signal, ADDRESS_WAIT);
  if (j.error) throw new Error(j.error.message); // Esri reports errors with a 200
  return j;
}
// "100 Queen St W, Toronto, ON, M5H 2N1, CAN" -> name and a readable second line
export function readSuggestion({ text, magicKey }) {
  const [name, ...rest] = text.split(", ");
  if (!rest.includes("ON")) return null;
  return { name, sub: rest.slice(0, rest.indexOf("ON")).concat("Ontario").join(", "), kind: "address", text, magicKey };
}
const suggest = (q, signal, key) => esri("suggest", { text: q, countryCode: "CAN", maxSuggestions: 8, returnCollections: false, location: "-79.4,43.7", searchExtent: ONTARIO,
  category: "Address,Postal,Populated Place,Parks and Outdoors,Land Features,Water Features,Arts and Entertainment" }, key, signal).then((j) => (j.suggestions || []).map(readSuggestion).filter(Boolean));
const addresses = (q, signal, key) => (key ? suggest(q, signal, key).catch(() => photon(q, signal)) : photon(q, signal));

// a suggestion has no position until it is picked. Esri's terms don't allow keeping the answer, so it is marked not to be saved.
export async function resolvePlace(it, signal, key = KEY) {
  if (!it.magicKey) return it;
  const j = await esri("findAddressCandidates", { SingleLine: it.text, magicKey: it.magicKey, maxLocations: 1 }, key, signal), at = j.candidates?.[0]?.location;
  if (!at) throw new Error("not found");
  return { name: it.name, sub: it.sub, kind: "address", lat: at.y, lon: at.x, temporary: true };
}

export function merge(q, night, town, addr) {
  const local = night.spots.filter((s) => s.name.toLowerCase().includes(q.toLowerCase())).slice(0, 3).map((s) => ({ name: s.name, sub: "Sunset spot", kind: "spot", lat: s.lat, lon: s.lon }));
  const seen = new Set(), remote = (/\d/.test(q) ? [...addr, ...town] : [...town, ...addr]).filter((x) => {
    const k = `${x.name}|${x.sub}`.toLowerCase(); if (seen.has(k)) return false; seen.add(k); return true;
  }).map((x) => ({ ...x, off: x.lat != null && !inGrid(night.grid, x.lat, x.lon) }));
  // the exact place you typed, then the rest of Ontario; places we have no forecast for only show when there is nothing else
  const rank = (x) => (x.name.toLowerCase() === q.toLowerCase() ? -1 : 0) + (/ontario|sunset spot/i.test(x.sub || "") ? 0 : 2);
  const all = [...local, ...remote].sort((x, y) => rank(x) - rank(y)), near = all.filter((x) => !x.off);
  return (near.length ? near : all).slice(0, 5);
}

// calls onUpdate({ q, items, msg, busy }) each time there is more to show
export async function findPlaces(q, night, signal, onUpdate, key = KEY) {
  let town = [], addr = [], townDown = false, addrDown = false, left = 2;
  const send = () => {
    if (signal?.aborted) return;
    const items = merge(q, night, town, addr), busy = left > 0;
    const msg = busy ? "" : townDown && addrDown && !items.length ? MSG.offline : addrDown && (!items.length || /\d/.test(q)) ? MSG.noAddress : items.length ? "" : MSG.none;
    onUpdate({ q, items, msg, busy });
  };
  send();
  await Promise.all([
    towns(q, signal).then((r) => { town = r; }, () => { townDown = true; }).then(() => { left--; send(); }),
    addresses(q, signal, key).then((r) => { addr = r; }, () => { addrDown = true; }).then(() => { left--; send(); }),
  ]);
}
// splits a name so the part you typed can be shown in bold
export function split(name, q) {
  const i = name.toLowerCase().indexOf(q.trim().toLowerCase());
  return i < 0 || !q.trim() ? [name, "", ""] : [name.slice(0, i), name.slice(i, i + q.trim().length), name.slice(i + q.trim().length)];
}
