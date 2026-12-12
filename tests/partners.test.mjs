import test from "node:test";
import assert from "node:assert/strict";
import { departments, seasons } from "../web/new-charts/partners.mjs";
import { destinations, origin } from "../web/tools.mjs";

test("missing estimates and true zero remain distinct in the calendar", () => {
  const months = [{month:"2022-01",hours:0}, {month:"2023-05",hours:90}];
  const data = seasons({months});
  assert.equal(data.peak,"2023-05");
  assert.equal(data.hours.get("2022-01"),0);
  assert.equal(data.hours.get("2022-02"),undefined);
  assert.throws(() => seasons({months:[...months,...months]}));
});

test("department coverage reconciles against the current total", () => {
  const doc = {total:5,matched:3,departments:[{id:"one",total:5,matched:3}]};
  assert.equal(departments(doc)[0].matched,3);
  assert.throws(() => departments({...doc,matched:4}));
});

test("companion links preserve supported dates and selections", () => {
  const path = (...args) => destinations(...args)[0].path;
  assert.equal(origin("localmovements").id, "planehere");
  assert.equal(path("localmovements","5100","169","2026-02"),
    "/planehere/airport-traffic/?metric=share&a=5100&b=169&month=2026-02");
  assert.equal(path("canolashare","10","11","1972-01"),
    "/harvestcompare/#source=ca&crop=16&metric=production&a=10&b=11&year=1972");
  assert.equal(path("uslobbyreports","reports"),"/lobbytrail/us/");
  assert.equal(path("cordisstarts","all"),"/researchgrants/?view=europe&eu=canada");
  assert.equal(path("castudypermits","all"),"/processinghistory/#permit-volume");
  for (const key of ["mobile","broadband","internet"])
    assert.ok(destinations(key,"CAN").some(t=>t.path==="/telecompulse/#world"));
});
