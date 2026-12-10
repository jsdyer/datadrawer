import test from "node:test";
import assert from "node:assert/strict";
import {
  changedMonths,
  iodaWindow,
  weekdayPeaks,
  monthValues,
  sunlitPath,
} from "../web/profiles.mjs";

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

test("month shortcuts compare every leader before rounding and keep the chart index", () => {
  assert.deepEqual(
    changedMonths(
      [["2024-01"], ["2023-01"], ["2022-01"]],
      [
        [31, 29],
        [31, 30],
        [31, 31],
      ],
    ),
    [
      [0, "2024 · Jan → Jan and Feb"],
      [1, "2023 · Jan → Feb"],
      [2, "2022 · Jan and Feb → Feb"],
    ],
  );
});

test("weekday peak frequency includes tied hours and ignores weekend counts", () => {
  const data = [
    [0, 5, 5],
    [0, 3, 4],
    [9, 1, 0],
  ].map((row) => [
    [20, 9],
    [row, [50, 0, 0]],
  ]);
  assert.deepEqual(weekdayPeaks(data), {
    typical: 2,
    count: 2,
    peaks: [[1, 2], [2], [0]],
  });
});

test("IODA links use the same four UTC days and country, even over a leap day", () => {
  const { chart, api } = iodaWindow("CA", "2022-07-07");
  assert.equal(chart, "https://ioda.inetintel.cc.gatech.edu/country/CA?from=1657152000&until=1657497600");
  assert.equal(api, "https://api.ioda.inetintel.cc.gatech.edu/v2/signals/raw/country/CA?from=1657152000&until=1657497600&datasource=bgp");
  const q = new URL(iodaWindow("US", "2024-02-28").api).searchParams;
  assert.equal(Number(q.get("until")) * 1000, Date.parse("2024-03-03T00:00:00Z"));
  assert.equal(iodaWindow("CA", "2025-02-29"), null);
  assert.equal(iodaWindow("../", "2025-01-01"), null);
});
