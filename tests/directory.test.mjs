import {test} from "node:test";
import assert from "node:assert/strict";
import {directoryIndex, directoryMatches} from "../web/directory.mjs";

const group=(k,topic,name,publisher)=>({k,group:{topic,name,publisher}});
const tourism=group("guest","Travel","Nights in Montréal","Tourisme Québec");
const airport=group("airport","Travel","Airport traffic","Transport Canada");
const weather=group("ghg","Weather & nature","CO₂ readings","Environment Canada");
const unknown=group("unknown","Other","Outside observations","Residents");
const cards=[tourism,airport,weather,tourism,unknown];

test("directory totals come from eligible charts and group keys",()=>{
  const index=directoryIndex(cards);
  assert.equal(index.count,5);
  assert.equal(index.groups.length,4);
  assert.deepEqual(index.subjects.map(s=>s.name),["Travel","Weather & nature","Other"]);
  const travel=index.subjects[0];
  assert.equal(travel.count,3);
  assert.deepEqual(travel.groups.map(g=>[g.key,g.count]),[["airport",1],["guest",2]]);
  assert.match(travel.examples,/Nights in Montréal/);
  assert.equal(index.groups.reduce((sum,g)=>sum+g.count,0),cards.length);
  assert.equal(index.subjects.reduce((sum,s)=>sum+s.count,0),cards.length);
  assert.deepEqual(directoryIndex([]),{count:0,groups:[],subjects:[]});
});

test("subjects and publishers can be searched together, including accents and numerals",()=>{
  const index=directoryIndex(cards);
  const lookup=(text,subject=null)=>directoryMatches(index,subject,text).groups.map(g=>g.key);
  assert.deepEqual(lookup("travel canada"),["airport"]);
  assert.deepEqual(lookup("quebec Montreal"),["guest"]);
  assert.deepEqual(lookup("Co2"),["ghg"]);
  assert.deepEqual(lookup("canada"),["airport","ghg"]);
  assert.deepEqual(lookup("canada",index.subjects[0]),["airport"]);
  assert.deepEqual(lookup("",index.subjects[0]),["airport","guest"]);
  assert.deepEqual(lookup("nonsense"),[]);
  assert.deepEqual(directoryMatches(index,null,"nature").subjects.map(s=>s.name),["Weather & nature"]);
});

test("new and same-named collections keep their own identity and totals",()=>{
  const extra=group("archive","Space","Airport traffic","Sky Archive");
  const index=directoryIndex([...cards, extra]);
  assert.deepEqual(directoryMatches(index,null,"airport").groups.map(g=>g.key),["airport","archive"]);
  assert.deepEqual(directoryMatches(index,null,"sky").groups.map(g=>g.key),["archive"]);
  assert.equal(index.subjects.find(s=>s.name==="Space").count,1);
});
