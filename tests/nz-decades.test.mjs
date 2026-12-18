import {test} from "node:test";
import assert from "node:assert/strict";
import {totals, totalsCSV} from "../web/nz-decades.mjs";
import {dateText} from "../web/mix.mjs";
import {toCSV} from "../web/revisions/model.mjs";

const points = Array.from({length:17}, (_, i) => [(1850 + i * 10) + "-01", i]);
const checked = "2026-12-18T00:00:00Z";

test("DigitalNZ exports include only the selected aggregate and dates", () => {
  for (const key of ["images", "newspapers"]) {
    const data = totals(key, points, checked);
    assert.equal(data.length, 17);
    assert.deepEqual(data[0], {decade_start:1850, decade_end:1859, [key + "_records"]:0, checked_utc:checked});
    const csv = totalsCSV(key, points, checked).trim().split("\r\n");
    assert.equal(csv.length, 18);
    assert.equal(csv[17], '"2010","2019","16","2026-12-18T00:00:00Z"');
    assert.equal(dateText("2010-01", "decade"), "2010s");
  }
});

test("DigitalNZ exports reject a missing decade, a second series, a missing check time or a blank", () => {
  for (const rows of [points.slice(1), points.toReversed(), points.map(r=>[...r,5]), points.map(([t])=>[t,null])])
    assert.throws(() => totals("images", rows, checked));
  assert.throws(() => totals("images", points));
  assert.throws(() => totals("all", points, checked));
});

test("DigitalNZ revisions download only the chosen category over two dates", () => {
  const r = {id:"images", x:{value:41, detail:"excluded"}, y:{value:43}};
  const a = {period:"1850-01", observed:"2026-12-11T00:00:00Z"}, b = {...a, observed:checked};
  const csv = toCSV("nzdecades", [r], a, b).trim().split("\r\n");
  assert.equal(csv.length, 3);
  assert.equal(csv[0], '"decade_start","decade_end","checked_utc","images_records"');
  assert.equal(csv[1], '"1850","1859","2026-12-11T00:00:00Z","41"');
  assert.throws(() => toCSV("nzdecades", [r, r], a, b));
});
