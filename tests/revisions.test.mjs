import test from "node:test";
import assert from "node:assert/strict";
import {compare,checkArchive,partial,toCSV} from "../web/revisions/model.mjs";
import {exhibits} from "../web/routes.mjs";
const make = (id,value,unit="%",name="Sample")=>({id,value,unit,name});
const first = {period:"2020-01",rows:[make("a",3.3),make("b",null),make("c",2),make("d",7),make("e",-1),make("g",0)],hash:"1"};
const last = {period:"2020-01",rows:[make("b",0),make("a",3.4),make("f",5),make("d",5,"lb"),make("e",3,"%","=TEST"),make("g",null)],hash:"2"};
test("Revisions match stable identifiers, keep missing and zero separate and avoid floating point noise",()=>{
  const r=compare(first,last);
  assert.deepEqual(r.map(x=>x.kind),["changed","availability","removed","definition","definition","availability","added"]);
  assert.deepEqual(r.map(x=>x.delta),[0.1,null,null,null,null,null,null]);
  const csv=toCSV("test",r,first,last,"%");
  assert.ok(csv.includes("'=TEST") && csv.includes('"-1"'));
  assert.equal(csv.trim().split("\r\n").length,8);
});
test("Mixed releases and windows still in progress",()=>{
  const ref={first:"1",last:"2",editions:2};
  assert.throws(()=>checkArchive([last,first],"2020-01",ref));
  assert.throws(()=>checkArchive([first,last,last],"2020-01",ref));
  assert.equal(checkArchive([first,last],"2020-01",ref).length,2);
  assert.ok(partial("year","2026-01","2026-12-01T00:00:00Z"));
  assert.ok(!partial("quarter","2026-01","2026-04-01T00:00:00Z"));
});
test("Exhibit links preserve the selected period, vector and commodity",()=>{
  const href=(...args)=>exhibits(...args)[0]?.[1];
  assert.equal(href("honey","v47879","2025-01",null,{honey:["2025-01"]}),"./revisions/?drawer=honey&period=2025-01&id=v47879");
  assert.equal(href("honey","v47879","2024-01",null,{honey:["2025-01"]}),undefined);
  assert.ok(href("railfreight","we03","2024-10").includes("commodity=3&month=2024-10"));
  assert.ok(href("wastediversion","v1670642105","2024-01").includes("year=2024&id=v1670642105"));
  assert.ok(href("camineraltrade","X152","2024-10").includes("metal=copper&month=2024-10&form=152"));
});
