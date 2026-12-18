import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {receiptLink, vectors} from "../web/cpi-receipt.mjs";

const stamp = "2026-12-13T04:35:19Z";
test("Each allowed vector belongs to exactly that geography in the CPI archive", () => {
  const {vectors: source} = JSON.parse(readFileSync("web/data/localcpi/about.json"));
  for(const [id, vector] of Object.entries(vectors)){
    assert.equal(source["v"+vector].id,id);
    const [label,path] = receiptLink("localcpi", id, "2026-10", "v"+vector, stamp,{from:"2025-10"});
    assert.equal(label,"Check October 2026 in Release Receipt");
    const u = new URL(path,"https://coolcode.ca");
    assert.equal(u.hash,"#observed");
    assert.deepEqual(Object.fromEntries(u.searchParams),{vectorAt:vector,period:"2026-10",captured:stamp,from:"2025-10"});
  }
});
test("No substitute city, component, quarterly GDP, wrong vector or missing capture", () => {
  for(const [key,id,period,vector,captured] of [
    ["localcpi","CA-HFX","2026-10","v41691513",stamp],
    ["localcpi","CA-RENT","2026-10","v41690973",stamp],
    ["localcpi","CA-NS","2026-10","v41690973",stamp],
    ["localcpi","CA-NS","2022-01","v41691513",stamp],
    ["localcpi","CA-NS","2026-10","v41691513",""],
    ["gdprevisions","CAN","2026-10","v41690973",stamp]
  ])assert.equal(receiptLink(key,id,period,vector,captured),null);
});
