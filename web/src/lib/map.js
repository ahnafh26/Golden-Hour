import * as maplibregl from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import "maplibre-gl/dist/maplibre-gl.css";
import ONTARIO from "./ontario.json"; // Natural Earth, public domain
import { chanceAt, ease } from "./grid";
import { chanceRgb } from "./scale";

maplibregl.setWorkerUrl(workerUrl);

export { maplibregl };
export const STYLE = "https://tiles.openfreemap.org/styles/dark";
const merc = (la) => Math.log(Math.tan(Math.PI / 4 + (la * Math.PI) / 360)), unmerc = (m) => ((Math.atan(Math.exp(m)) - Math.PI / 4) * 360) / Math.PI;

// The forecast as one picture, cut to the shape of Ontario. It fades out where the forecast area ends.
export function forecastLayer(night) {
  const g = night.grid, S = 0.03, lon0 = g.lon0, lon1 = Math.min(-74.2, g.lon0 + g.step * (g.nlon - 1)), lat0 = g.lat0, lat1 = g.lat0 + g.step * (g.nlat - 1);
  const top = merc(lat1), bot = merc(lat0), k = 2, W = Math.round((lon1 - lon0) / S), H = Math.round(W * (((top - bot) * 180) / Math.PI / (lon1 - lon0)));
  const small = document.createElement("canvas"), x = small.getContext("2d"); small.width = W; small.height = H;
  const im = x.createImageData(W, H);
  for (let r = 0; r < H; r++) {
    const la = unmerc(top + ((bot - top) * (r + 0.5)) / H);
    for (let c = 0; c < W; c++) {
      const lo = lon0 + ((lon1 - lon0) * (c + 0.5)) / W, v = chanceAt(night, la, lo);
      if (v == null) continue;
      im.data.set([...chanceRgb(v), 255 * ease((lat1 - la) / 1.3) * ease((lo - lon0) / 1.6)], (r * W + c) * 4);
    }
  }
  x.putImageData(im, 0, 0);
  const out = document.createElement("canvas"), o = out.getContext("2d"); out.width = W * k; out.height = H * k;
  o.beginPath();
  for (const ring of ONTARIO) ring.forEach(([lo, la], i) => o[i ? "lineTo" : "moveTo"](((lo - lon0) / (lon1 - lon0)) * W * k, ((top - merc(la)) / (top - bot)) * H * k));
  o.clip(); o.imageSmoothingQuality = "high"; o.filter = "blur(3px)"; o.drawImage(small, 0, 0, W * k, H * k);
  return { url: out.toDataURL(), coordinates: [[lon0, lat1], [lon1, lat1], [lon1, lat0], [lon0, lat0]] };
}
export const outline = { type: "Feature", properties: {}, geometry: { type: "MultiLineString", coordinates: ONTARIO } };

// is this point inside the Ontario outline?
export function inOntario(la, lo) {
  let hit = false;
  for (const r of ONTARIO) for (let i = 0, j = r.length - 1; i < r.length; j = i++) if (r[i][1] > la !== r[j][1] > la && lo < ((r[j][0] - r[i][0]) * (la - r[i][1])) / (r[j][1] - r[i][1]) + r[i][0]) hit = !hit;
  return hit;
}

const byZoom = (...stops) => ["interpolate", ["linear"], ["zoom"], ...stops];
// Basemap in the app's colours: near-black land, blue-slate water, dark green parks, warm roads, raised buildings and real hills.
export function dress(m) {
  const set = (id, k, v) => { if (m.getLayer(id)) m.setPaintProperty(id, k, v); };
  const layers = m.getStyle().layers, src = layers.find((l) => l.id === "water")?.source;
  set("background", "background-color", "#0d0d0f"); set("water", "fill-color", "#17212e"); set("waterway", "line-color", "#223040");
  set("landuse_park", "fill-color", "#15211a"); set("landuse_residential", "fill-color", "#1b1a1c"); set("landcover_wood", "fill-pattern", undefined); set("landcover_wood", "fill-color", "#131d16");
  set("highway_minor", "line-color", "#4a4640"); set("highway_minor", "line-width", byZoom(10, 0.3, 12, 0.9, 14, 2.4, 17, 9)); set("highway_minor", "line-opacity", byZoom(9.5, 0, 11.5, 0.9));
  for (const id of ["aeroway-area", "aeroway-runway", "aeroway-taxiway", "aeroway-runway-casing"]) set(id, /area/.test(id) ? "fill-color" : "line-color", "#2b2927");
  set("highway_path", "line-color", "#4d5a4a"); set("highway_major_subtle", "line-color", "#5a544b"); set("highway_major_casing", "line-color", "#1a1816"); set("highway_major_inner", "line-color", "#6e665a");
  set("highway_motorway_subtle", "line-color", "#6b6255"); set("highway_motorway_casing", "line-color", "#1a1612"); set("highway_motorway_inner", "line-color", "#a08a66"); set("railway", "line-color", "#45413c");
  for (const l of layers) {
    if (l.type !== "symbol" || !/^(place|water_name|highway_name)/.test(l.id)) continue;
    const big = /city|state|country/.test(l.id);
    set(l.id, "text-color", /^water/.test(l.id) ? "#8fa5c0" : big ? "#f2ece2" : "#c6bfb4"); set(l.id, "text-halo-color", "rgba(8,8,10,.85)"); set(l.id, "text-halo-width", 1.3);
  }
  if (!src) return;
  const roads = layers.find((l) => /^(aeroway|road|highway)/.test(l.id))?.id, words = layers.find((l) => l.type === "symbol" && !/^(water_name|road_oneway)/.test(l.id))?.id;
  m.addSource("hills", { type: "raster-dem", tiles: ["https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"], encoding: "terrarium", tileSize: 256, maxzoom: 12, attribution: '<a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md" target="_blank" rel="noopener">Terrain Tiles</a>' });
  m.addLayer({ id: "hills", type: "hillshade", source: "hills", paint: { "hillshade-exaggeration": byZoom(5, 0.75, 9, 0.6, 14, 0.25), "hillshade-shadow-color": "#000", "hillshade-highlight-color": "rgba(255,236,205,.42)", "hillshade-accent-color": "rgba(0,0,0,.5)", "hillshade-illumination-direction": 260 } }, roads);
  m.setLayoutProperty("building", "visibility", "none");
  m.addLayer({ id: "blocks", type: "fill-extrusion", source: src, "source-layer": "building", minzoom: 13, paint: { "fill-extrusion-color": byZoom(13, "#26231f", 16, "#38332d"), "fill-extrusion-height": byZoom(13, 0, 14.5, ["coalesce", ["get", "render_height"], 6]), "fill-extrusion-base": ["coalesce", ["get", "render_min_height"], 0], "fill-extrusion-opacity": 0.85 } }, words);
}
// The forecast sits under roads, hills and names, and thins out as you zoom in so the real place shows through.
export function showChance(m, night) {
  const { url, coordinates } = forecastLayer(night), src = m.getSource("chance");
  if (src) { src.updateImage({ url, coordinates }); return; }
  const layers = m.getStyle().layers, first = m.getLayer("hills") ? "hills" : layers.find((l) => l.type === "symbol")?.id;
  m.addSource("chance", { type: "image", url, coordinates }); m.addSource("ontario", { type: "geojson", data: outline });
  m.addLayer({ id: "chance", type: "raster", source: "chance", paint: { "raster-opacity": byZoom(6, 0.8, 8.5, 0.58, 11, 0.27, 14, 0.15), "raster-fade-duration": 0 } }, first);
  if (m.getLayer("water")) m.addLayer({ id: "water-top", type: "fill", source: m.getLayer("water").source, "source-layer": "water", paint: { "fill-color": "#1b2a3d", "fill-opacity": byZoom(8, 0, 10.5, 0.72) } }, first);
  m.addLayer({ id: "ontario", type: "line", source: "ontario", paint: { "line-color": "#fff1da", "line-opacity": byZoom(7, 0.38, 10, 0.12), "line-width": 1 } }, layers.find((l) => l.type === "symbol")?.id);
}
// Town names that carry their own forecast, like the city temperatures on a weather map.
const TOWNS = ["place_other", "place_suburb", "place_village", "place_town", "place_city", "place_city_large"], RANK = { city: 0, town: 1, village: 2, suburb: 3, hamlet: 4 };
export function townOdds(m, getNight, skip) {
  const base = m.getLayer("place_city") && m.getStyle().layers.find((l) => l.id === "place_city");
  if (!base) return () => {};
  m.addSource("towns", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
  const name = ["get", "name"], plain = ["format", name, {}], odds = ["case", ["has", "odds"], ["format", name, {}, "\n", {}, ["get", "odds"], { "font-scale": 1.25, "text-color": "#ffe3b3" }], plain];
  m.addLayer({ id: "towns", type: "symbol", source: "towns", layout: { "text-font": base.layout["text-font"], "text-field": ["step", ["zoom"], plain, 7.6, odds], "text-size": byZoom(5, ["match", ["get", "rank"], 0, 12, 10], 11, ["match", ["get", "rank"], 0, 17, 1, 14, 12]), "text-max-width": 8, "text-line-height": 1.15, "text-padding": 6, "symbol-sort-key": ["get", "sort"] },
    paint: { "text-color": ["match", ["get", "rank"], [0, 1], "#f7f3ec", "#cfc8bd"], "text-halo-color": "rgba(8,8,10,.88)", "text-halo-width": 1.4 } });
  for (const id of TOWNS) if (m.getLayer(id)) m.setLayoutProperty(id, "visibility", "none");
  let last = "";
  const fill = () => {
    const z = m.getZoom(), b = m.getBounds(), night = getNight(), most = z < 7 ? 0 : z < 8.6 ? 1 : z < 10.5 ? 2 : 4, seen = new Map();
    for (const f of m.querySourceFeatures(base.source, { sourceLayer: "place" })) {
      const r = RANK[f.properties.class], [lo, la] = f.geometry.type === "Point" ? f.geometry.coordinates : [], n = f.properties["name:en"] || f.properties.name;
      if (r === undefined || r > most || !n || n === skip || lo === undefined || !b.contains([lo, la])) continue;
      const v = inOntario(la, lo) ? chanceAt(night, la, lo) : null;
      seen.set(`${n}|${la.toFixed(1)}|${lo.toFixed(1)}`, { type: "Feature", geometry: { type: "Point", coordinates: [lo, la] }, properties: { name: n, rank: r, sort: r * 100 + (f.properties.rank ?? 50), ...(v == null ? {} : { odds: `${Math.round(v)}%` }) } });
    }
    const key = night.date + [...seen.keys()].sort().join();
    if (key === last || !seen.size) return;
    last = key; m.getSource("towns").setData({ type: "FeatureCollection", features: [...seen.values()] });
  };
  m.on("idle", fill);
  return fill;
}
