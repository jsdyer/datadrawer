import test from "node:test";
import assert from "node:assert/strict";
import { monthValues, sunlitPath } from "../web/profiles.mjs";

test("February averages use real calendar days without changing the saved counts", () => {
  const counts = [31, 812];
  assert.deepEqual(monthValues(counts, 2024, true), [1, 28]);
  assert.deepEqual(monthValues(counts, 2023, true), [1, 29]);
  assert.deepEqual(monthValues(counts, 2024, false), [31, 812]);
});

test("the lit area goes from empty to half to a full disk", () => {
  assert.equal(sunlitPath(0), "");
  assert.match(sunlitPath(0.25), /A0.5 1 0 0 0/);
  assert.match(sunlitPath(0.5), /A0 1/);
  assert.match(sunlitPath(0.75), /A0.5 1 0 0 1/);
  assert.match(sunlitPath(1), /A1 1 0 0 1 0 -1Z/);
});
