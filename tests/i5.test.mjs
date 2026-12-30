import test from "node:test";
import assert from "node:assert/strict";
import {counties, years, series, growth, asCSV} from "../web/international/counties.mjs";

test("Five whole Washington counties in north-to-south order, with six censuses", () => {
  assert.deepEqual(counties.map(c => c.name),["Whatcom","Skagit","Snohomish","King","Pierce"]);
  assert.deepEqual(years, [1970,1980,1990,2000,2010,2020]);
  const all = counties.map(c => series(c.fips,1970));
  assert.equal(all.flat().length,30);
  const totals = years.map((year,i) => all.reduce(([p,h],rows) => {
    const record=rows[i];
    assert.equal(record.year,year);
    assert.match(record.url,year===2020 ? /wa2020\.pl\.zip$/ : /cph-2-49\.pdf#page=36$/);
    return [p+record.population,h+record.housing_units_including_vacant];
  }, [0,0]));
  assert.deepEqual(totals, [[1971313,697976],[2264124,919465],[2766461,1149436],
    [3313691,1372082],[3757850,1605433],[4375132,1806054]]);
});
test("Revised 2000 counts follow the 2010 historical table", () => {
  for (const [id,p,h] of [["53073",166826,73897],["53033",1737044,742239],["53053",700818,277060]]) {
    const [row] = series(id,2000);
    assert.equal(row.population,p);
    assert.equal(row.housing_units_including_vacant,h);
  }
});
test("A selected chart includes only that county and the visible census years", () => {
  const rows = series("53033",2010);
  assert.equal(rows.length,2);
  const values = growth(rows, "population");
  assert.equal(values[0],0);
  assert.equal(values[1].toFixed(1),"17.5");
  const csv = asCSV(rows);
  assert.equal(csv.trim().split("\r\n").length,3);
  assert.match(csv, /"King County, WA","53033",2020,2269675,969234/);
  assert.doesNotMatch(csv,/Pierce/);
  assert.throws(() => series("00000",1970),RangeError);
  assert.throws(() => series("53073",2020),RangeError);
});
