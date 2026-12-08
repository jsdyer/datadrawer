import test from "node:test";
import assert from "node:assert/strict";
import { pairs, scale, record } from "../web/year-model.mjs";
const meta = { snow: { name: "Ice", default: "a" }, extra: { name: "More" } };
const a = {
  snow: [
    ["a", "Montréal", "cm", 0],
    ["b", "Second", "cm", 20],
    ["c", "Rain", "cm", 1],
  ],
  extra: [["e", "New drawer", "mm", 1]],
};
const b = {
  snow: [
    ["a", "Montréal", "cm", 10],
    ["b", "Second", "cm", 0],
    ["c", "Rain", "mm", 1],
  ],
  extra: a.extra,
};
test("include new collections, spread subjects, preserve zeros and never mix units", () => {
  assert.deepEqual(
    pairs(a, b, meta).map((r) => r.id),
    ["a", "e", "b"],
  );
  assert.deepEqual(
    pairs(a, b, meta, { words: "montreal ice" })[0].values,
    [0, 10],
  );
  assert.equal(pairs(a, b, meta, { gaps: true, group: "snow" }).length, 4);
});
test("use only available dates, sorting the chart window even in reverse", () => {
  const [r] = pairs(a, b, meta);
  assert.match(record(r, ["2020", "1999"]), /from=1999-01&to=2020-01/);
  assert.match(
    record({ ...r, values: [null, 10] }, ["2020", "1999"]),
    /from=1999-01&to=1999-01/,
  );
  assert.deepEqual(scale([-20, 30]).bar(-20), { left: 0, width: 40 });
  assert.equal(scale([0, 0]).zero, 0);
});
test("a matching lake outranks a shared regional keyword", () => {
  const m = { ice: { name: "Lakes", keywords: "Ontario", default: "bas" } };
  const v = {
    ice: [
      ["bas", "Whole basin", "%", 1],
      ["ont", "Lake Ontario", "%", 2],
    ],
  };
  assert.equal(pairs(v, v, m, { words: "Ontario" })[0].id, "ont");
});
