import { useId, useLayoutEffect, useRef, useState } from "react";

// Liquid glass from built-in browser filters. A displacement map bends what is behind the rim and leaves the
// middle clear. Only Chromium can bend a live backdrop; other browsers get the same glass, frosted.
const BENDS = typeof navigator !== "undefined" && /Chrome\//.test(navigator.userAgent) && CSS.supports("backdrop-filter", "blur(1px)");

const map = (w, h, r, rim) => {
  const i = rim * 0.55;
  return "data:image/svg+xml," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}"><defs>
<linearGradient id="x"><stop stop-color="#f00"/><stop offset="1" stop-color="#000"/></linearGradient>
<linearGradient id="y" x2="0" y2="1"><stop stop-color="#00f"/><stop offset="1" stop-color="#000"/></linearGradient>
<filter id="b" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="${rim * 0.42}"/></filter></defs>
<rect width="${w}" height="${h}"/><rect width="${w}" height="${h}" rx="${r}" fill="url(#x)"/>
<rect width="${w}" height="${h}" rx="${r}" fill="url(#y)" style="mix-blend-mode:screen"/>
<rect x="${i}" y="${i}" width="${w - i * 2}" height="${h - i * 2}" rx="${Math.max(0, r - i)}" fill="#800080" filter="url(#b)"/></svg>`);
};

export default function Glass({ children, radius = 28, height, width, dark = 0.3, rim = 22, bend = 58, className = "" }) {
  const ref = useRef(null), id = `glass${useId().replace(/\W/g, "")}`, [box, setBox] = useState(null);
  useLayoutEffect(() => {
    if (!BENDS) return;
    const ro = new ResizeObserver(() => { const w = Math.round(ref.current.offsetWidth), h = Math.round(ref.current.offsetHeight); setBox((b) => (b && b.w === w && b.h === h ? b : { w, h })); });
    ro.observe(ref.current); return () => ro.disconnect();
  }, []);
  const filter = `${box ? `url(#${id}) ` : ""}blur(${box ? 5 : 16}px) saturate(1.55) brightness(1.06)`;
  return (
    <div ref={ref} className={`glass ${className}`} style={{ borderRadius: radius, width, height, "--dark": dark, backdropFilter: filter, WebkitBackdropFilter: filter }}>
      {box && box.w > 0 && (
        <svg width="0" height="0" aria-hidden="true" style={{ position: "absolute" }}>
          <filter id={id} x="0" y="0" width={box.w} height={box.h} filterUnits="userSpaceOnUse" colorInterpolationFilters="sRGB">
            <feImage href={map(box.w, box.h, Math.min(radius, box.h / 2), rim)} width={box.w} height={box.h} preserveAspectRatio="none" result="m" />
            <feDisplacementMap in="SourceGraphic" in2="m" scale={bend} xChannelSelector="R" yChannelSelector="B" />
          </filter>
        </svg>)}
      {children}
    </div>
  );
}
