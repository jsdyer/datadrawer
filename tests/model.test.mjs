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
import { schedule, coverage, credit, filterApis } from "../web/updates.mjs";
test("short provider names match whole words while ordinary queries keep partial matches", () => {
  const apis = [{name:"Grid", use:"Price adjustments"}, {name:"STM Montréal",trip_updates:"example/tripUpdates"},
                {name:"Transitland",use:"STM backup"}];
  assert.deepEqual(filterApis(apis,"stm"),apis.slice(1));
  assert.deepEqual(filterApis(apis,"montre"),[apis[1]]);
  assert.deepEqual(filterApis(apis,"Transitland STM"),[apis[2]]);
  assert.deepEqual(filterApis(apis,"tripupdates"),[apis[1]]);
  assert.equal(filterApis(apis,"").length,3);
  assert.deepEqual(filterApis([{name:"Christmas snow",tool:"weatherarchive"}],"STM"),[]);
});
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

test("collection titles and specific phrases rank above incidental matches", () => {
  const sample = (...names) => ({
    dates: ["2025-01"],
    cards: names.map((n) => [n, n, "", [[0, 1]], 1]),
  });
  const index = {
    address: sample("40 Calgary Avenue"),
    cal: sample("Ridership"),
    maple: sample(
      "All maple products in syrup equivalent",
      "Maple syrup production",
    ),
  };
  const meta = { address: {}, cal: { name: "Calgary Transit" }, maple: {} };
  assert.equal(rank(index, meta, "Calgary")[0].k, "cal");
  assert.equal(
    rank(index, meta, "maple syrup")[0].name,
    "Maple syrup production",
  );
});

test("a province connects jobs, migration and agriculture while county figures stay separate", () => {
  const sample = (name) => ({
    dates: ["2025-01"],
    cards: [["id", name, "", [[0, 1]], 1]],
  });
  const index = {
    jobbank: sample("Québec"),
    move: sample("Quebec · arrivals"),
    honey: sample("Quebec · Bee colonies"),
    nsbirth: sample("Halifax County · live births"),
    ns: sample("Halifax County · marriages"),
    pop: sample("Nova Scotia"),
  };
  const meta = Object.fromEntries(Object.keys(index).map((k) => [k, {}]));
  const matches = (k) =>
    related(index, meta, k, "id")
      .map((c) => c.k)
      .sort();
  assert.deepEqual(matches("honey"), ["jobbank", "move"]);
  assert.deepEqual(matches("nsbirth"), ["ns"]);
  assert.deepEqual(matches("pop"), []);
});
import { spread, selectEvents } from "../web/findings.mjs";
test("a shared shuffle is reproducible and mixes collections before repeating", () => {
  const cards = Array.from({ length: 18 }, (_, i) => ({ k: i % 3, id: i }));
  const a = spread(cards, 14);
  assert.deepEqual(a, spread(cards, 14));
  assert.notDeepEqual(a, spread(cards, 15));
  assert.equal(new Set(a.slice(0, 3).map((x) => x.k)).size, 3);
  assert.equal(new Set(a).size, cards.length);
});
test("a crossover can be found by either partner and the later year", () => {
  const data = {
    eia: [["cross", "gas", "2015-01", "2016-01", 1, 3, "coal", 2, 2]],
  };
  const index = {
    eia: {
      cards: [
        ["gas", "Gas", "GWh", [], 2],
        ["coal", "Coal", "GWh", [], 2],
      ],
      dates: [],
    },
  };
  const hits = [{ k: "eia", id: "coal" }];
  assert.equal(
    selectEvents(data, index, hits, "cross", "2016", 1)[0].partner.name,
    "Coal",
  );
  assert.equal(selectEvents(data, index, hits, "mix", "2015", 1).length, 0);
});
test("direct place matches stay ahead of unrelated rows sharing a collection keyword", () => {
  const hits = rank(
    {
      glow: {
        dates: [],
        cards: [
          ["CAN007008", "Halifax", "", [], 1],
          ["CAN002014", "Greater Vancouver", "", [], 1],
        ],
      },
      bcmun: {
        dates: [],
        cards: [
          ["1", "Langley, District", "", [], 1],
          ["2", "Langley, City", "", [], 1],
        ],
      },
    },
    {
      glow: { name: "Night", keywords: "Langley" },
      bcmun: { name: "Population" },
    },
    "Langley",
  );
  assert.deepEqual(
    hits.map((c) => c.id),
    ["1", "2", "CAN002014", "CAN007008"],
  );
});

import { stationStanding } from "../web/model.mjs";
test("station ranks use the complete year and only unambiguous pairs", () => {
  const rows = [2385044, 5742168, 2259677, null, 0].map((value, i) => ({
    id: String(i), name: String(i), value,
  }));
  const first = stationStanding(rows, "1");
  assert.equal(first.rank, 1);
  assert.equal(first.count, 4);
  assert.equal(first.total, 10386889);
  assert.equal(first.combined, 4644721);
  assert.equal(first.gap, 1097447);
  assert.equal(stationStanding(rows, "0").rank, 2);
  assert.equal(stationStanding(rows, "3"), null);
  assert.equal(stationStanding(rows, "4").pair, undefined);
  rows[4].value = rows[2].value;
  assert.equal(stationStanding(rows, "1").pair, undefined);
  assert.equal(stationStanding(rows, "4").rank, 3);
  assert.ok(stationStanding(rows, "2").tied);
  assert.equal(stationStanding([{id:"0", value:0}], "0"), null);
});
