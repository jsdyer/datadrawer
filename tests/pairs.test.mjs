import { test } from "node:test";
import assert from "node:assert/strict";
import { compare, pairFor, finding, toCSV } from "../web/world/compare.mjs";

test("a year missing one joint month cannot be used for birth seasonality", () => {
  const series = Object.fromEntries(
    Array.from({ length: 24 }, (_, i) => [
      2023 + Math.floor(i / 12) + "-" + String((i % 12) + 1).padStart(2, "0"),
      [92 + i, 101, 31],
    ]),
  );
  const other = { ...series };
  delete other["2024-06"];
  const d = { places: { CAN: series, NOR: other } };
  const r = compare(d, "births", "NOR", "CAN", "2024");
  assert.equal(r.range, "2023");
  assert.equal(r.rows.length, 12);
  assert.equal(r.peaks[0], 11);
  assert.equal(r.wide, 0);
  assert.match(
    toCSV(r.rows, "births", "NOR", "CAN"),
    /NOR_births,CAN_births,calendar_days/,
  );
});
test("different months, a tie, and a negative rate use point gaps", () => {
  const places = {
    CAN: { "2022-04": [0], "2022-05": [2], "2022-06": [-1] },
    PER: { "2022-05": [2], "2022-06": [0] },
  };
  const d = { places };
  const r = compare(d, "rates", "CAN", "PER", "all");
  assert.deepEqual(pairFor(d, "rates", "PER", "PER"), ["PER", "CAN"]);
  assert.deepEqual(pairFor(d, "rates", "__proto__", "abc"), ["CAN", "PER"]);
  assert.equal(r.near, 0);
  assert.equal(r.wide, 1);
  assert.equal(r.rows[1].delta, -1);
  assert.match(finding(r, "rates"), /matched in 1 of 2/);
});
test("guest nights stay within their table and export whole years with credit", () => {
  const places = {
    RAK: { "2019-01": [182], "2020-01": [53] },
    AGA: { "2019-01": [125], "2020-01": [60] },
    FRA: {},
    GBR: {},
  };
  const d = {
    places,
    groups: { RAK: "place", AGA: "place", FRA: "origin", GBR: "origin" },
  };
  assert.deepEqual(pairFor(d, "morocco", "FRA", "RAK"), ["FRA", "GBR"]);
  const link = compare(d, "morocco", "RAK", "AGA", "12");
  assert.match(
    finding(link, "morocco", ["A", "B"]),
    /B took the lead in 2020 by 7 guest nights/,
  );
  assert.match(
    toCSV(link.rows, "morocco", "RAK", "AGA", ["MTAESS, ODbL"]),
    /2020,53,60,-7,"MTAESS, ODbL"/,
  );
});
test("last 12 months exclude out-of-window readings despite a gap", () => {
  const months = Object.fromEntries(
    Array.from({ length: 14 }, (_, i) => [
      i < 12 ? "2023-" + String(i + 1).padStart(2, "0") : "2024-0" + (i - 11),
      [i],
    ]),
  );
  const second = { ...months };
  delete second["2023-12"];
  const result = compare(
    { places: { one: months, two: second } },
    "policy",
    "one",
    "two",
    "12",
  );
  assert.equal(result.rows.length, 11);
  assert.equal(result.rows[0].m, "2023-03");
});
