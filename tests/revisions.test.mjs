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

import {recentRows, recentCSV, differenceUnit, warning} from "../web/revisions/model.mjs";
const index={checked:"2026-12-17",latest_changes:2,drawers:{
  bees:{name:"Honey",rate:"year",periods:{"2025-01":{editions:2,first:"a",last:"b",changed:1}}},
  city:{name:"Urban",rate:"month",periods:{"2026-12":{editions:4,first:"a",previous:"c",last:"d",changed:0,adjacent:{changed:1}}}}
}};
const feed={checked:"2026-12-17",pairs:[
  {drawer:"bees",period:"2025-01",first:"a",last:"b",observed:"2026-12-08T12:00:00Z",saved:"2026-12-15T12:00:00Z",
    records:[{id:"v47879",name:"Production",unit:"lb",x:84080000,y:83449000}]},
  {drawer:"city",period:"2026-12",first:"c",last:"d",observed:"2026-12-12T02:03:04Z",saved:"2026-12-16T13:00:00Z",
    records:[{id:"x&y",name:"Urban share",unit:"% of population",x:3.1,y:3.2,earlier:"Provisional"}]}
]};
test("recent changes compare only the last two saved copies in newest-save order",()=>{
  const result=recentRows(index,feed);
  assert.deepEqual(result.map(r=>r.delta),[0.1,-631000]);
  assert.deepEqual(result.map(r=>r.underway),[true,false]);
  assert.equal(result[0].href,"?drawer=city&period=2026-12&id=x%26y&earlier=2&later=3");
  assert.equal(differenceUnit("% of population"),"percentage points");
  assert.equal(differenceUnit("percentage points"),"percentage points");
  assert.equal(differenceUnit("kg"),"kg");
  assert.equal(warning({detail:"Provisional"}),"Provisional");
  assert.equal(warning({detail:"final"}),"");
  assert.ok(precisionNote(-1e-13,"% of population").includes("rounding"));
  assert.equal(precisionNote(0,"% of population"),"");
  assert.equal(precisionNote(0.05,"%"),"");
  assert.equal(precisionNote(1e-13,"kg"),"");
  const csv=recentCSV(result);
  assert.match(csv,/percentage points/);
  assert.match(csv,/Provisional/);
  assert.match(csv,/"-631000"/);
});
test("stale previous hashes, duplicate latest groups, gaps and malformed changes fail closed",()=>{
  assert.throws(()=>recentRows(index,{...feed,checked:"old"}));
  assert.throws(()=>recentRows(index,{...feed,pairs:feed.pairs.slice(1)}));
  assert.throws(()=>recentRows(index,{...feed,pairs:[feed.pairs[0],feed.pairs[0]]}));
  for(const edit of [{first:"a"},{saved:"2000-01-01"},{records:[{id:"x",x:null,y:1}]},{records:[{id:"x",x:1,y:1}]}]){
    assert.throws(()=>recentRows(index,{...feed,pairs:[feed.pairs[0],{...feed.pairs[1],...edit}]}));
  }
  assert.throws(()=>checkArchive([first,last],"2020-01",{first:"1",last:"2",previous:"bad",editions:2}));
  assert.throws(()=>compare({...first,rows:[...first.rows,first.rows[0]]},last));
});

import {verifyRecent,precisionNote} from "../web/revisions/model.mjs";
import {createHash} from "node:crypto";
test("the compact feed must match its published SHA-256, even when counts are unchanged",async()=>{
  const valid=new TextEncoder().encode(JSON.stringify(feed));
  const digest=createHash("sha256").update(valid).digest("hex");
  assert.deepEqual(await verifyRecent(valid,digest),feed);
  const wrong=new TextEncoder().encode(JSON.stringify(feed).replace("83449000","83449001"));
  await assert.rejects(()=>verifyRecent(wrong,digest),/changed/);
});
