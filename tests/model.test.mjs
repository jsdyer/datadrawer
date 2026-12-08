import test from "node:test";
import assert from "node:assert/strict";
import { delta, changed, csv, latest, match } from "../web/model.mjs";
test("missing is distinct from zero, incompatible units cannot be subtracted", () => {
  assert.equal(delta({ value: 0 }, { value: 2 }), 2);
  assert.equal(delta({ value: null }, { value: 0 }), null);
  assert.equal(
    delta({ value: 1, unit: "HA" }, { value: 2, unit: "SQ-M" }),
    null,
  );
  assert(changed({ detail: "Owned" }, { detail: "Leased" }));
});
test("select indexed revision, normalized search and safe CSV", () => {
  assert.deepEqual(
    latest(
      [
        { period: "x", hash: "a" },
        { period: "x", hash: "b" },
      ],
      { x: { hash: "b" } },
    ),
    [{ period: "x", hash: "b" }],
  );
  assert(match({ name: "Québec" }, "quebec"));
  assert(csv([["=1+1"]]).includes("'="));
});
import { monthFor, rank } from "../web/discover.mjs";
test("old shared links retain their month and cross-month comparisons", () => {
  const periods = ["2026-12-08T12:00:00Z", "2027-01-01T00:00:00Z"];
  assert.equal(
    monthFor(
      periods,
      new URLSearchParams({ from: periods[0], to: periods[0] }),
    ),
    "2026-12",
  );
  assert.equal(
    monthFor(
      periods,
      new URLSearchParams({ from: periods[0], to: periods[1] }),
    ),
    "all",
  );
  assert.equal(monthFor(periods, new URLSearchParams()), "2027-01");
});
test("a place brings up multiple topics before duplicate matches", () => {
  const a = {
    dates: [],
    cards: [
      ["x", "Montréal", "", [], 0],
      ["y", "Montréal East", "", [], 0],
    ],
  };
  const hits = rank(
    { a, b: a },
    { a: { name: "Jobs" }, b: { name: "Water" } },
    "montreal",
  );
  assert.deepEqual(
    hits.slice(0, 2).map((x) => x.k),
    ["a", "b"],
  );
  assert.equal(rank({ a }, { a: { name: "Jobs" } }, "montreal jobs").length, 2);
});
import { related } from "../web/discover.mjs";
test("same names connect comparable places while Georgia the state stays separate from the country", () => {
  const data = {
    dates: ["2020-01"],
    cards: [["G", "Georgia", "people", [[0, 100]], 1]],
  };
  const index = {
    pop: data,
    ustemp: data,
    usrain: data,
    internet: data,
    forest: data,
  };
  const meta = {
    pop: {},
    ustemp: {},
    usrain: {},
    internet: { indicator: "x" },
    forest: { indicator: "y" },
  };
  assert.deepEqual(
    related(index, meta, "ustemp", "G").map((c) => c.k),
    ["usrain"],
  );
  assert.deepEqual(
    related(index, meta, "internet", "G").map((c) => c.k),
    ["forest"],
  );
});
import { schedule, coverage, credit } from "../web/updates.mjs";
test("show actual collection intervals separately from observation dates and attribution", () => {
  assert.deepEqual([0, 720, 1440, 10080, 40320].map(schedule), [
    "Every run",
    "Every 12 hours",
    "Daily",
    "Weekly",
    "Every 28 days",
  ]);
  const d = {
    period: "year",
    first: "1924-01",
    last: "2025-01",
    stat_product: "Production and value of honey",
  };
  assert.equal(coverage("honey", d), "1924 – 2025");
  assert.match(
    credit("honey", d),
    /Statistics Canada, Production and value of honey, 1924 – 2025/,
  );
  assert.equal(coverage("cstation", { ...d, first: d.last }), "2025");
});
