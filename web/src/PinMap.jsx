import { useEffect, useRef, useState } from "react";
import { dress, maplibregl, STYLE } from "./lib/map";

export default function PinMap({ place, onMove }) {
  const el = useRef(null), move = useRef(onMove), [bad, setBad] = useState(false); move.current = onMove;
  useEffect(() => {
    let map; try { map = new maplibregl.Map({ container: el.current, style: STYLE, center: [place.lon, place.lat], zoom: 13 }); } catch { setBad(true); return; }
    map.once("style.load", () => dress(map));
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }));
    const mk = new maplibregl.Marker({ draggable: true, color: "#ffb35c" }).setLngLat([place.lon, place.lat]).addTo(map);
    mk.on("dragend", () => { const p = mk.getLngLat(); move.current(p.lat, p.lng); });
    map.on("click", (e) => { mk.setLngLat(e.lngLat); move.current(e.lngLat.lat, e.lngLat.lng); });
    return () => map.remove();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  return bad ? <p className="note">The map couldn't load. The forecast still works without it.</p> : <div ref={el} className="pin-map" role="application" aria-label="Map: drag the pin or click to move it" />;
}
