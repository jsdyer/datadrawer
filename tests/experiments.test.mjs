import test from "node:test";
import assert from "node:assert/strict";
import {
  interval,
  displacement,
  distances,
  solarValues,
} from "../web/exhibits.mjs";
import { centre, seconds, revision } from "../web/comparisons.mjs";
test("missing, rounded and suspect survey results stay distinct", () => {
  assert.match(interval([null, null, null]), /No published/);
  assert.match(interval(["0s", "0s", "0s"]), /round/);
  assert.match(interval([35, 37, 40]), /does not bracket/);
  assert.match(interval([35, 33, 37]), /95%/);
});
test("map centres run from northwest, and model units survive conversion", () => {
  assert.deepEqual(centre([0, 0, 96, 96], 0, 0), [0.5, 95.5]);
  assert.deepEqual(displacement({ up: -2, horizontal: 4 }, 50), {
    up: -10,
    horizontal: 20,
  });
  assert.ok(
    Math.abs(
      distances([
        [0, 0],
        [0, 1],
      ])[1] - 111.19,
    ) < 0.01,
  );
  assert.deepEqual(
    solarValues(
      [
        [3, 4],
        [5, 6],
      ],
      1,
      5,
    ),
    [20, 30],
  );
  assert.equal(seconds(1000, 8), 1024);
  assert.equal(
    revision(0.3, 0.9),
    "0.6 percentage points higher than the first estimate",
  );
  assert.match(revision(0.3, -0.2), /lower/);
});
import { temperatureBand } from "../web/comparisons.mjs";
test("crossing requires both readings strictly beyond zero", () => {
  assert.deepEqual(
    [
      [-1, 1],
      [0, 1],
      [-1, 0],
      [0, 0],
      [null, 1],
    ].map(temperatureBand),
    [1, 2, 0, 0, 3],
  );
});
