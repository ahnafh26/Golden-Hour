import { blockAt, dirWord } from "./forecast.js";

// The light diagram in plain words. Thresholds match blockAt: low cloud of 60% or more can stop the light.
const near = (a) => (a[0] + a[1] + a[2] + a[3]) / 4;
export function pathVerdict(prof, dir) {
  const block = blockAt(prof), upper = Math.max(near(prof.H), near(prof.M)), toward = dirWord(dir);
  if (near(prof.L) >= 70) return { kind: "low", title: "Low cloud overhead", line: "A thick low layer above you will probably keep the sky grey." };
  if (block !== null) return { kind: "blocked", title: "Light may be blocked", line: `Low cloud about ${block} km ${toward} could stop it before it reaches ${upper >= 30 ? "the clouds above you" : "you"}.` };
  return { kind: "clear", title: "Light gets through", line: upper >= 65 ? "Lots of cloud above you to catch the colour." : upper >= 30 ? "Some cloud above you to catch the colour." : "But there's little cloud above you to catch the colour." };
}
export const does = {
  H: (v) => (v < 10 ? "none to catch colour" : v < 35 ? "a little to catch colour" : v < 65 ? "some to catch colour" : "lots to catch colour"),
  M: (v) => (v < 10 ? "none to glow" : v < 35 ? "a little that can glow" : v < 65 ? "some that can glow" : "can glow, or go grey if thick"),
  L: (v) => (v < 35 ? "light can get through" : v < 60 ? "light can partly get through" : "can block the light"),
};
// made-up evenings for comparison; always shown with an "Example" badge
const DIST = [0, 25, 50, 75, 100, 150, 200, 250, 300, 400, 500, 600, 700], H = [90, 92, 90, 85, 80, 65, 40, 15, 5, 0, 0, 0, 0], M = [35, 35, 25, 15, 5, 0, 0, 0, 0, 0, 0, 0, 0];
export const EXAMPLES = {
  blocked: { prof: { dist: DIST, H, M, L: [5, 5, 5, 8, 15, 55, 95, 95, 60, 15, 0, 0, 0] }, p: 0.1, title: "Light blocked", line: "A bank of low cloud stops the light on its way in, so the clouds above you stay grey." },
  clear: { prof: { dist: DIST, H, M, L: Array(13).fill(0) }, p: 0.62, title: "Light gets through", line: "Nothing is in the way, so the clouds above you light up from below." },
};
