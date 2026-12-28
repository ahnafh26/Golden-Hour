import assert from "node:assert/strict";
import test from "node:test";
import { does, EXAMPLES, pathVerdict } from "../src/lib/path.js";
import { blockAt } from "../src/lib/forecast.js";

const dist = EXAMPLES.clear.prof.dist, flat = (v) => Array(13).fill(v), at = (i, v) => flat(0).map((_, j) => (j === i ? v : 0));
test("verdict matches the clouds", () => {
  assert.equal(pathVerdict({ dist, H: flat(100), M: flat(100), L: flat(5) }, "WSW").title, "Light gets through");
  assert.match(pathVerdict({ dist, H: flat(0), M: flat(0), L: flat(0) }, "W").line, /little cloud/);
  const b = pathVerdict({ dist, H: flat(80), M: flat(0), L: at(9, 80) }, "WSW"); assert.equal(b.kind, "blocked"); assert.match(b.line, /400 km west-southwest/);
  assert.equal(pathVerdict({ dist, H: flat(80), M: flat(0), L: flat(90) }, "W").kind, "low");
});
test("the examples are what they claim to be", () => { assert.equal(blockAt(EXAMPLES.clear.prof), null); assert.notEqual(blockAt(EXAMPLES.blocked.prof), null); });
test("low cloud wording changes at the same point the light is blocked", () => { assert.equal(does.L(60), "can block the light"); assert.notEqual(does.L(59), "can block the light"); assert.equal(does.H(100), "lots to catch colour"); });
