import { useEffect, useRef, useState } from "react";
import { chanceCss } from "./lib/scale";

const P = {
  sun: <><path d="M4 17a8 8 0 0 1 16 0M2 17h20M7 21h10M12 3v2.5M4.6 7.6l1.6 1.6M19.4 7.6l-1.6 1.6" /></>,
  home: <path d="M4 11.2 12 4l8 7.2V20h-5.5v-5.5h-5V20H4z" />,
  pin: <><path d="M12 21s-7-6.1-7-11.5a7 7 0 0 1 14 0C19 14.9 12 21 12 21z" /><circle cx="12" cy="9.5" r="2.5" /></>,
  chart: <path d="M5 20v-6M12 20V9M19 20V4" />,
  info: <><circle cx="12" cy="12" r="9" /><path d="M12 11v6M12 7.5v.01" /></>,
  search: <><circle cx="11" cy="11" r="7" /><path d="m20 20-3.9-3.9" /></>,
  share: <path d="M12 15V3.5M8 7l4-3.8L16 7M7 11H5v9.5h14V11h-2" />,
  camera: <><path d="M4 7h3l2-3h6l2 3h3v12H4z" /><circle cx="12" cy="13" r="3.5" /></>,
  locate: <><circle cx="12" cy="12" r="7" /><circle cx="12" cy="12" r="2.2" fill="currentColor" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3" /></>,
  close: <path d="M6 6l12 12M18 6 6 18" />,
  chev: <path d="m9 6 6 6-6 6" />,
  play: <path d="M8 5.5v13l10.5-6.5z" fill="currentColor" />,
  pause: <path d="M8 5.5v13M16 5.5v13" strokeWidth="3.4" />,
};
export const Icon = ({ name, size = 22 }) => (
  <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{P[name]}</svg>
);

export function useMedia(query) {
  const [on, set] = useState(() => matchMedia(query).matches);
  useEffect(() => { const m = matchMedia(query), f = () => set(m.matches); f(); m.addEventListener("change", f); return () => m.removeEventListener("change", f); }, [query]);
  return on;
}
// true once the element has come near the viewport
export function useNear(margin = "300px") {
  const ref = useRef(null), [near, set] = useState(false);
  useEffect(() => {
    if (near || !ref.current) return;
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { set(true); io.disconnect(); } }, { rootMargin: margin });
    io.observe(ref.current); return () => io.disconnect();
  }, [near, margin]);
  return [ref, near];
}
export function Dialog({ title, onClose, children }) {
  const ref = useRef(null);
  useEffect(() => { ref.current.showModal(); }, []);
  return (
    <dialog ref={ref} className="sheet" aria-label={title} onClose={onClose} onClick={(e) => { if (e.target === ref.current) ref.current.close(); }}>
      <div className="sheet-in">
        <header><h2>{title}</h2><button type="button" className="icon-btn" aria-label="Close" onClick={() => ref.current.close()}><Icon name="close" /></button></header>
        {children}
      </div>
    </dialog>
  );
}
export const SpotRow = ({ name, sub, p, onClick }) => (
  <button type="button" className="row" onClick={onClick}>
    <span><b>{name}</b><small>{sub}</small></span><strong style={{ "--c": chanceCss(p) }}>{p == null ? "–" : `${Math.round(p * 100)}%`}</strong>
  </button>
);
