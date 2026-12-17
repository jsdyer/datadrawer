import test from "node:test";
import assert from "node:assert/strict";
import { match, prepare } from "../web/mix.mjs";
import { rank } from "../web/discover.mjs";
import { destinations, retailSearch } from "../web/tools.mjs";

test("CPI topics, examples and chart notes cannot masquerade as local data", () => {
  const groups = {localcpi: {name:"Canadian inflation", keywords:"rent Halifax Iqaluit"}};
  const labels = ["Halifax · all items", "Canada · rent", "Iqaluit · all items"];
  const items = labels.map((name, i) => ({k:"localcpi",id:String(i),title:name,
    words:i === 0 ? "The Iqaluit series starts later" : "",seriesNames:[name]}));
  const deck = prepare({groups, cards:items});
  const index = {localcpi:{dates:[],cards:labels.map((name,i)=>[String(i), name, "%", [], 1])}};
  for (const [q, ids] of [["Halifax inflation", ["0"]], ["rent in Halifax", []], ["Iqaluit inflation", ["2"]]]) {
    assert.deepEqual(match(deck, {q}, new Set()).map(c=>c.id), ids);
    assert.deepEqual(rank(index, groups, q).map(c=>c.id), ids);
  }
});

test("a comparison includes both places and a new series is immediately searchable", () => {
  const deck = prepare({groups:{carents:{name:"Rental comparison", keywords:"Halifax Victoria"}},
    cards:[{k:"carents",id:"a",title:"Rent in Halifax and Vancouver",seriesNames:["Halifax","Vancouver"]},
      {k:"carents",id:"b",title:"Victoria",seriesNames:["Victoria"]},
      {k:"carents",id:"c",title:"Victoriaville",seriesNames:["Victoriaville"]}]});
  assert.deepEqual(match(deck, {q:"Vancouver rent"}).map(c=>c.id), ["a"]);
  assert.deepEqual(match(deck, {q:"Victoria rent"}).map(c=>c.id), ["b"]);
});

test("retail links preserve package size and omit unsupported geography or dates", () => {
  const deck = prepare({groups:{grocer:{keywords:"Canadian food prices"}},cards:[{k:"grocer",title:"Dozen eggs"}]});
  assert.equal(match(deck,{q:"egg prices"}).length, 1);
  for (const q of ["milk prices", "1L milk", "price of milk", "MILK 1 litre", "1000 mL milk"]) {
    assert.equal(retailSearch(q).path, "/priceatlas/?product=v1353834283&areas=CA%2CBC%2CON%2CNS#explore");
  }
  for (const q of ["2 L milk", "US milk prices", "milk 1990", "eggnog"]) assert.equal(retailSearch(q), undefined);
});

test("map rent and vacancy identifiers independently and never guess a former market", () => {
  for (const [k,id,name] of [["carents","r125","Toronto"],["cavacancy","v10","Montréal"],["carents","r6","St. John's"]]) {
    const target = new URL(destinations(k,id,"","1990-01")[0].path,"https://coolcode.ca");
    assert.equal(target.searchParams.get("market"), name + ", Census metropolitan area (CMA)");
    assert.equal(target.searchParams.get("measure"), "Average asking rent");
    assert.equal(target.searchParams.get("unit"), "Apartment - 2 bedrooms");
    assert.equal(target.searchParams.has("quarter"), false);
  }
  for (const id of ["r126","r30","r64","r105","r106","v24"])
    assert.equal(destinations("carents",id)[0].path,"/housing-pulse/");
});

test("city rents exclude incidental matches and only egg rows match egg prices", () => {
  const sample = rows => ({dates:[], cards:rows.map(id=>[id,id,"",[],1])});
  const index = {tpl:sample(["Brentwood"]),grocer:sample(["Bread","Eggs"]),carents:sample(["Toronto","Vancouver"])};
  const meta = {tpl:{name:"Toronto libraries"},grocer:{name:"Food prices",keywords:"eggs bread"},
    carents:{name:"Rental statistics", keywords:"Toronto Vancouver"}};
  assert.deepEqual(rank(index,meta,"Toronto rent").map(x=>x.id), ["Toronto"]);
  assert.deepEqual(rank(index,meta,"egg prices").map(x=>x.id), ["Eggs"]);
});
