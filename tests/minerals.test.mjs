import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import {comparison, coverage, lookup, change, historyCSV, metals} from "../web/minerals/model.mjs";

const load = key => path => JSON.parse(fs.readFileSync(new URL("../web/data/" + key + "/" + path, import.meta.url)));
const production = load("cametals"), trade = load("camineraltrade");
const p = production("index.json"), t = trade("index.json");
const data = coverage(p, t);
data.production = await lookup(p, data.months, production);
data.trade = await lookup(t, data.months, trade);
const month = data.months.at(-1);

test("compare national tonnes and dollar flows only for matching months and product forms", () => {
  assert.equal(month, [data.lastProduction, data.lastTrade].sort()[0]);
  for (const [metal, spec] of Object.entries(metals)) {
    for (const code of Object.keys(spec.forms)) {
      const selected = comparison(data, metal, code, month);
      assert.equal(selected.length, 13);
      for (const item of selected) {
        assert.deepEqual(item.rows.map(r => r.id), [spec.id, "X" + code, "M" + code]);
      }
      const csv = historyCSV(selected, metal, code);
      assert.equal(csv.trim().split("\r\n").length, 14);
      for (const row of selected.at(-1).rows) assert.ok(csv.includes(row.vector));
    }
  }
  assert.throws(() => comparison(data, "nickel", "152", month));
  assert.throws(() => comparison(data, "iron", "151", "1900-01"));
  assert.equal(comparison(data, "iron", "151", "2020-01").length, 1);
});

test("read the assigned edition and reject stale, duplicate or missing months", async () => {
  const missing = structuredClone(p);
  delete missing.latest["2020-04"];
  assert.throws(() => coverage(missing, t));
  const file = p.latest[month].file;
  const actual = production(file).find(d => d.period === month && d.hash === p.latest[month].hash);
  const stale = {...actual, hash:"old", rows:[]};
  const selected = await lookup(p, [month], () => [actual, stale]);
  assert.equal(selected.get(month).size, p.latest[month].count);
  await assert.rejects(lookup(p, [month], () => [actual, actual]));
  await assert.rejects(lookup(p, [month], () => [stale]));
  await assert.rejects(lookup(p, [month], () => [{...actual, rows:actual.rows.slice(1)}]));
});

test("missing values stay blank, even when zero is a valid nearby value", () => {
  const rows = Array.from({length:13}, () => ({value:1}));
  rows[12].value = 1.25;
  assert.match(change(rows), /25.0% higher/);
  rows[0].value = 0;
  assert.match(change(rows), /zero/);
  rows[0].value = null;
  assert.doesNotMatch(change(rows), /%/);
  const selected = structuredClone(comparison(data, "nickel", "153", month));
  Object.assign(selected[0].rows[0], {value:null, status:"x"});
  selected[0].rows[1].value = 0;
  assert.match(historyCSV(selected, "nickel", "153"), /"153","","v1146005205","x","0"/);
});
