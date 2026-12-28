import { memo, useEffect, useRef } from "react";
import { hex, palette, vividness } from "./lib/palette";

const VERT = `#version 300 es
in vec2 p; void main(){ gl_Position = vec4(p, 0., 1.); }`;
// Sky and cloud. Cloud amount comes from the forecast; nearby cloud is lit from below by the low sun.
const FRAG = `#version 300 es
precision highp float;
out vec4 o;
uniform vec2 uRes; uniform float uTime, uAlt, uVivid, uHigh, uLow, uSunX, uHorizonY;
uniform vec3 uTop, uMid, uLowC, uHor, uSun, uRip; uniform vec2 uLook;
float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
  return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), f.x), f.y); }
float fbm(vec2 p){ float a = .5, s = 0.; mat2 m = mat2(1.6, 1.2, -1.2, 1.6);
  for (int i = 0; i < 5; i++){ s += a * noise(p); p = m * p; a *= .5; } return s; }
// the air above the horizon at a screen point; "soft" skips cloud detail for the reflection
vec3 air(vec2 uv, float asp){
  float h = clamp((uv.y - uHorizonY) / (1. - uHorizonY), 0., 1.);
  vec3 c = mix(uHor, uLowC, smoothstep(0., .22, h));
  c = mix(c, uMid, smoothstep(.12, .55, h));
  c = mix(c, uTop, smoothstep(.42, 1., h));
  vec2 d = vec2((uv.x - uSunX) * asp, (uv.y - uHorizonY) - uAlt * (1. - uHorizonY));
  float r = length(d), up = smoothstep(-.14, .02, uAlt), v = mix(.2, 1., uVivid);
  c = mix(c, mix(uHor, uSun, .45), exp(-r * 6.5) * .8 * v * up);
  c = mix(c, uHor, exp(-r * 2.1) * .4 * v * mix(.4, 1., up));
  // clouds sit on a plane, so they crowd together toward the horizon
  float persp = 1. / (h + .16);
  vec2 q = vec2((uv.x - .5 + uLook.x * .02) * asp * persp * 1.5, persp * 2.3) + vec2(uTime * .012, uTime * .003);
  float warp = fbm(q * .7 + 3.);
  float n = fbm(q * vec2(.85, 1.9) + warp * 1.5);
  float lit = fbm(q * vec2(.85, 1.9) + warp * 1.5 + vec2(-d.x, -.55) * .22);
  float cover = mix(.74, .4, uHigh);
  float m = smoothstep(cover, cover + .26, n) * smoothstep(0., .1, h);
  float edge = clamp((n - lit) * 3.2 + .5, 0., 1.), glow = exp(-r * 1.25) * v;
  // the sun goes behind the cloud, not in front of it
  float disc = smoothstep(.052, .047, r);
  c += uHor * (exp(-max(r - .048, 0.) * 24.) * .42 + exp(-r * 5.) * .16) * v * up;
  c = mix(c, uSun, disc * mix(.18, 1., uVivid));
  vec3 fire = mix(uLowC, mix(uHor, uSun, glow * .25), clamp(edge * .8 + glow * .5, 0., 1.));
  vec3 cloud = mix(mix(uTop, uMid, .55) * .72, fire, clamp(edge * mix(.35, .95, uVivid) * (.35 + glow), 0., 1.));
  c = mix(c, cloud, m * mix(.86, .16, disc * uVivid));
  // low cloud: a bank along the horizon that hides the sun
  float bank = fbm(vec2(uv.x * asp * 4. + uTime * .01, 2.)) * .16 + .02;
  c = mix(c, mix(uTop, uMid, .4) * .6, smoothstep(bank + .05, bank - .03, h) * smoothstep(.25, .9, uLow) * .92);
  return c;
}
// Water: small waves seen at a low angle, reflecting the same sky.
vec4 waves(vec2 uv, float asp){                         // where the reflection comes from, wave height, depth
  float dep = (uHorizonY - uv.y) / uHorizonY;            // 0 at the horizon, 1 at your feet
  float z = 1. / (dep + .018);
  vec2 w = vec2((uv.x - .5 + uLook.x * .035) * asp * z * 1.35, z * 1.9);
  float t = uTime * .55;
  float a = fbm(w * vec2(1.1, 2.6) + vec2(t * .35, t)) - .47;
  float b = noise(w * vec2(3.1, 8.5) + vec2(-t * .8, t * 1.9)) - .5;
  float rip = 0.;
  if (uRip.z >= 0.) {
    vec2 e = vec2((uv.x - uRip.x) * asp, (uv.y - uRip.y) * 3.2);
    float l = length(e), front = uRip.z * .34;
    rip = sin((l - front) * 62.) * exp(-pow((l - front) * 9., 2.)) * exp(-uRip.z * 1.1);
  }
  float amp = mix(.08, 1., smoothstep(0., .5, dep)), s = a * 1.15 + b * .5 + rip * 1.4;
  vec2 up = vec2(uv.x + s * .028 * amp, uHorizonY + (uHorizonY - uv.y) * .8 + abs(s) * .24 * amp + .004);
  return vec4(up, s, dep);
}
vec3 wet(vec3 c, vec2 uv, float asp, float s, float dep){
  float amp = mix(.08, 1., smoothstep(0., .5, dep));
  c *= mix(.93, .5, smoothstep(0., .9, dep));
  vec3 deep = mix(uTop, uMid, .2) * .3;
  c = mix(c, deep, clamp(.1 + dep * .5 - s * .75 * amp, 0., .88));
  // the path of sunlight, broken into glints by the waves
  float x = (uv.x - uSunX) * asp, width = .035 + dep * .2;
  float path = exp(-x * x / (width * width)) * smoothstep(-.14, .03, uAlt) * mix(.12, 1., uVivid) * (1. - smoothstep(.3, .9, uLow) * .85);
  float spark = smoothstep(.02, .42, s + (1. - dep) * .16);
  return c + mix(uHor, uSun, .35) * path * spark * mix(.85, .4, dep);
}
void main(){
  vec2 uv = gl_FragCoord.xy / uRes;
  float asp = uRes.x / uRes.y;
  bool sea = uv.y <= uHorizonY;
  vec4 w = sea ? waves(uv, asp) : vec4(uv, 0., 0.);
  vec3 c = air(w.xy, asp);
  if (sea) c = wet(c, uv, asp, w.z, w.w);
  c = mix(c, uHor * .9, exp(-abs(uv.y - uHorizonY) * 170.) * .3 * mix(.4, 1., uVivid)); // haze on the horizon line
  c /= max(1., mix(1., max(c.r, max(c.g, c.b)), .7)); // keep the hue of very bright light
  c += (hash(gl_FragCoord.xy + fract(uTime)) - .5) / 160.;
  o = vec4(c, 1.);
}`;
const UNIFORMS = ["uRes", "uTime", "uAlt", "uVivid", "uHigh", "uLow", "uSunX", "uHorizonY", "uTop", "uMid", "uLowC", "uHor", "uSun", "uRip", "uLook"];

function startSky(canvas, ready) {
  const gl = canvas.getContext("webgl2", { alpha: false, antialias: false, powerPreference: "high-performance" });
  if (!gl) return () => {};
  const pr = gl.createProgram(), ext = gl.getExtension("KHR_parallel_shader_compile");
  for (const [t, src] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG]]) { const sh = gl.createShader(t); gl.shaderSource(sh, src); gl.compileShader(sh); gl.attachShader(pr, sh); }
  gl.bindAttribLocation(pr, 0, "p"); gl.linkProgram(pr);
  // the first compile can take over a second; wait for it in the background instead of freezing the page
  let timer = 0;
  const poll = () => {
    if (gl.isContextLost()) return;
    if (ext && !gl.getProgramParameter(pr, ext.COMPLETION_STATUS_KHR)) { timer = setTimeout(poll, 30); return; }
    if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) { console.error(gl.getProgramInfoLog(pr)); return; }
    ready(drawer(gl, pr, canvas));
  };
  poll();
  return () => { clearTimeout(timer); gl.deleteProgram(pr); };
}
function drawer(gl, pr, canvas) {
  gl.useProgram(pr);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  const u = Object.fromEntries(UNIFORMS.map((k) => [k, gl.getUniformLocation(pr, k)]));
  return (s, time, sunX, look, rip) => {
    // soft clouds don't need full resolution
    const w = Math.max(1, Math.round(canvas.clientWidth * 0.75)), h = Math.max(1, Math.round(canvas.clientHeight * 0.75));
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    const c = palette(s.t, s.q);
    gl.viewport(0, 0, w, h);
    gl.uniform2f(u.uRes, w, h); gl.uniform1f(u.uTime, time); gl.uniform1f(u.uAlt, c.altitude); gl.uniform1f(u.uVivid, s.q);
    gl.uniform1f(u.uHigh, s.high); gl.uniform1f(u.uLow, s.low); gl.uniform1f(u.uSunX, sunX); gl.uniform1f(u.uHorizonY, HORIZON);
    gl.uniform3fv(u.uTop, c.top); gl.uniform3fv(u.uMid, c.mid); gl.uniform3fv(u.uLowC, c.low); gl.uniform3fv(u.uHor, c.horizon); gl.uniform3fv(u.uSun, c.sun); gl.uniform2f(u.uLook, look, 0); gl.uniform3f(u.uRip, rip.x, rip.y, rip.at < 0 ? -1 : time - rip.at);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
}
const HORIZON = 0.34; // share of the scene that is water
const KEYS = ["t", "q", "high", "low"];

// The scene behind every screen. t = minutes from sunset, p = chance, high/low = forecast cloud (0-1).
export default memo(function Sky({ t = 0, p = 0.4, high = 0.5, low = 0, reduced, sunX = 0.5, shore }) {
  const canvas = useRef(null), root = useRef(null);
  const goal = useRef(null), live = useRef(null), wake = useRef(() => {});
  goal.current = { t, q: vividness(p), high, low };
  const sunRef = useRef(sunX); sunRef.current = sunX;

  useEffect(() => {
    let draw = null;
    const stop = startSky(canvas.current, (d) => { draw = d; canvas.current?.setAttribute("data-on", ""); kick(); });
    live.current = { ...goal.current };
    let raf = 0, last = 0, time = 40, on = true, lastDraw = 0, look = 0, aim = 0;
    const rip = { x: 0, y: 0, at: -1 };
    const loop = (now) => {
      raf = 0;
      const dt = last ? Math.min(0.1, (now - last) / 1000) : 0; last = now;
      const L = live.current, G = goal.current; let moving = false;
      for (const k of KEYS) {
        const gap = G[k] - L[k];
        if (Math.abs(gap) < (k === "t" ? 0.05 : 0.002)) L[k] = G[k];
        else { L[k] = reduced ? G[k] : L[k] + gap * (1 - Math.exp(-dt * 5)); moving = true; }
      }
      if (!reduced) time += dt;
      look += (aim - look) * (1 - Math.exp(-dt * 2.5));
      if (rip.at >= 0 && time - rip.at > 5) rip.at = -1;
      // drifting cloud is slow: 30 fps is plenty unless the sky is being dragged
      if (draw && (moving || reduced || now - lastDraw > 30)) { draw(L, time, sunRef.current, look, rip); lastDraw = now; }
      if (on && !document.hidden && (moving || !reduced)) raf = requestAnimationFrame(loop);
    };
    const kick = () => { if (!raf && on && !document.hidden) { last = 0; raf = requestAnimationFrame(loop); } };
    wake.current = kick;
    const io = new IntersectionObserver(([e]) => { on = e.isIntersecting; kick(); });
    const ro = new ResizeObserver(kick);
    // the view leans with the pointer, and touching the water sends out a ripple
    const move = (e) => { if (!reduced && e.pointerType === "mouse") aim = e.clientX / innerWidth - 0.5; };
    const tap = (e) => {
      if (reduced || e.target.closest("a, button, input, [role=slider], dialog")) return;
      const b = root.current.getBoundingClientRect(), y = 1 - (e.clientY - b.top) / b.height;
      if (y > 0 && y < HORIZON) Object.assign(rip, { x: (e.clientX - b.left) / b.width, y, at: time });
    };
    addEventListener("pointermove", move, { passive: true }); addEventListener("pointerdown", tap, { passive: true });
    io.observe(root.current); ro.observe(root.current);
    document.addEventListener("visibilitychange", kick);
    kick();
    return () => { stop(); cancelAnimationFrame(raf); io.disconnect(); ro.disconnect(); document.removeEventListener("visibilitychange", kick); removeEventListener("pointermove", move); removeEventListener("pointerdown", tap); };
  }, [reduced]);
  useEffect(() => { wake.current(); }, [t, p, high, low, sunX]);

  // plain gradient in the same colours until the shader is ready, and for browsers without WebGL
  const c = palette(t, vividness(p));
  return (
    <div className="sky" ref={root} aria-hidden="true" style={{ background: `linear-gradient(${hex(c.top)}, ${hex(c.mid)} 34%, ${hex(c.low)} 55%, ${hex(c.horizon)} 66%, ${hex(c.sea)} 78%)` }}>
      <canvas ref={canvas} className="sky-air" />
      {shore && <div className="shore"><img className="isles" src="/isles.svg" alt="" /><img className="hill" src="/hill.svg" alt="" /><img className="toronto" src="/toronto.svg" alt="" /><img className="land" src="/shore.svg" alt="" /><img className="land-wet" src="/shore.svg" alt="" /><img className="canoe" src="/canoe.svg" alt="" /></div>}
      <div className="sky-shade" />
    </div>
  );
});
