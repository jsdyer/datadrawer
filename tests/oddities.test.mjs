import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {dates,filterDates} from "../web/oddities/model.mjs";
const rows = dates(readFileSync(new URL("../web/oddities/permit-dates.csv",import.meta.url), "utf8"));

test("permit comparison uses exact edition pair, boundaries and direction", () => {
  for (const [key, expected] of Object.entries({all:433,month:431,year:230,same:2,earlier:213,later:220})) {
    assert.equal(filterDates(rows,"",key).length,expected);
  }
  assert.deepEqual(filterDates(rows," bu468027 ","earlier"),[["BU468027","2017-06-07","2017-01-11"]]);
  assert.equal(filterDates(rows,"BU467876","all").length,0);
  assert.equal(filterDates(rows,"BP-2021-03085","later").length,1);
  assert.equal(filterDates(rows,"BP-2021-03085","year").length,0);
  assert.throws(() => dates("<html>oops</html>"));
});

test("saved revision examples show the published dates and values", () => {
  for (const [drawer,period,id,a,b,previous,current] of [
    ["planets","2016-01","transit","2026-12-09","2026-12-16",1432,1431],
    ["planets","2016-01","all","2026-12-09","2026-12-16",1504,1503],
    ["internet","2025-01","SST","2026-12-08","2026-12-23",0,75.5],
    ["internet","2025-01","MNA","2026-12-08","2026-12-23",0,68.8],
  ]) {
    const editions = JSON.parse(readFileSync(new URL(`../web/data/${drawer}/${period.slice(0,3)}0s.json`,import.meta.url)))
      .filter(entry => entry.period===period);
    assert.deepEqual(editions.slice(0,2).map(e => [e.observed.slice(0,10),e.rows.find(r=>r.id===id).value]),[[a,previous],[b,current]]);
  }
});
