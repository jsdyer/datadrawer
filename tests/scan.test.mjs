import test from "node:test";
import assert from "node:assert/strict";
import {allFlags, comparison, find, exportFlags} from "../web/oddities/scan/model.mjs";
const group={drawer:"honey",file:"2020s.json",period:"2025-01",earlier:0,later:1,
  hits:[{id:"a+b",name:"=Test",flags:["large","old"],x:21,y:15},{id:"c",flags:["old"]}]};
const rows=allFlags({groups:[group]}).map(r=>({...r,haystack:"quebec 2025"}));

test("priority and age counts remain distinct",()=>{
  assert.equal(find(rows,{reason:"focus"}).length,1);
  assert.equal(find(rows,{reason:"old",search:"2025 Québec"}).length,2);
  assert.equal(find(rows,{drawer:"other"}).length,0);
  assert.equal(find(rows,{reason:"sign"}).length,0);
});

test("comparison links and CSV preserve both editions",()=>{
  assert.match(comparison(rows[0]),/id=a%2Bb&earlier=0&later=1/);
  assert.equal(comparison({group:{period:"permits"}}),null);
  const out=exportFlags(rows,"https://example.org/oddities/scan/");
  assert.ok(out.includes("'=Test"));
  assert.ok(out.includes("https://example.org/data/honey/2020s.json"));
  assert.equal(out.trim().split("\r\n").length,3);
});
