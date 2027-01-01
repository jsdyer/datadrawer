import { test } from "node:test";
import assert from "node:assert/strict";
import { trail } from "../web/revisions/permit-log.mjs";

test("show only exact permit changes, including an absence and reappearance", () => {
  const log = {version: 1, editions: [
    {observed:"a",changes:[["BU123","2017-03-23",null],["BU1234","2017-03-23","West End"]]},
    {observed:"b",changes:[["BU1234","2018-03-23","West End"]]},
    {observed:"c",changes:[["BU123","2019-09-18",null]]},
    {observed:"d",changes:[["BU123",null,null]]},
    {observed:"e",changes:[["BU123","2019-09-18","Downtown"]]},
  ]};
  assert.deepEqual(trail(log, " bu123 "), [
    {observed:"a",issuedate:"2017-03-23",area:null},
    {observed:"c",issuedate:"2019-09-18",area:null},
    {observed:"d",issuedate:null,area:null},
    {observed:"e",issuedate:"2019-09-18",area:"Downtown"},
  ]);
  assert.deepEqual(trail(log, "BU12"), []);
  assert.throws(() => trail({version: 2}, "BU123"));
});

import { readFileSync } from "node:fs";
import { candidates } from "../web/revisions/permit-case.mjs";

test("seven possible dates reproduce the 120 earlier unnamed counts without altering the permit log", () => {
  const load = file => JSON.parse(readFileSync(new URL(`../web/data/vanpermits/${file}.json`, import.meta.url)));
  const entries = [...load("2010s"), ...load("2020s")];
  const unnamed = cutoff => new Map(entries.filter(e => e.observed <= cutoff && e.period <= "2026-12")
    .map(e => [e.period, e.rows.find(r => r.id === "Area unspecified")?.value ?? 0]));
  const [base] = load("permit-log").editions;
  const dates = new Map(base.changes.filter(([, , area]) => area === null).map(([id, day]) => [id, day]));
  const counts = () => {
    const months = new Map([...unnamed("2026-12-25T23:59:59Z").keys()].map(p => [p, 0]));
    for (const day of dates.values()) {
      const p = day.slice(0, 7);
      months.set(p, months.get(p) + 1);
    }
    return months;
  };
  assert.equal(dates.size, 406);
  assert.equal(counts().size, 120);
  assert.deepEqual(counts(), unnamed(base.observed));
  for (const [id, possible, saved] of candidates) {
    assert.equal(dates.get(id), saved);
    dates.set(id, possible);
  }
  assert.deepEqual(counts(), unnamed("2026-12-25T23:59:59Z"));
});
