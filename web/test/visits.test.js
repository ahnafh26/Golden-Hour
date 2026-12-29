import test from "node:test";
import assert from "node:assert/strict";
import { countable } from "../src/lib/visits.js";

test("a counted visit never carries the place someone looked up", () => {
  const at = (rest) => countable({ type: "pageview", url: "https://x.app/" + rest }).url;
  assert.equal(at("#43.642,-79.387,CN%20Tower~2026-12-29"), "https://x.app/");
  assert.equal(at("?screen=spots#43.642,-79.387,CN%20Tower"), "https://x.app/spots");
  assert.equal(at("?screen=how"), "https://x.app/how");
  assert.equal(at("?screen=12%20Main%20St&q=secret"), "https://x.app/");
});
