import test from "node:test";
import assert from "node:assert/strict";
import { regions, sharedMonths, targets, roundFor, challengeLink, clues, limits, gap } from "../web/world/challenge-model.mjs";

function sample() {
  const places = {CAN:{}, "CA-NEW":{}};
  for (let i=0; i<25; i++) {
    const t = new Date(Date.UTC(2020,6+i,1)).toISOString().slice(0,7);
    places.CAN[t] = [1.0,100,101,"v11"];
    places["CA-NEW"][t] = [2.0,100,102,"v12"];
  }
  return {
    labels:{CAN:"Canada · all items","CA-NEW":"New town · all items", "CA-RENT":"Canada · rent", BRA:"Brazil · all items"},
    drawerFor:{CAN:"localcpi","CA-NEW":"localcpi","CA-RENT":"localcpi", BRA:"brazilprices"},
    places
  };
}
const game = data => roundFor(data,"CA-NEW","2022-06","2021-12");

test("Only Canadian all-items places qualify, including newly published places",()=>{
  const data = sample();
  assert.deepEqual(regions(data),[["CA-NEW","New town"]]);
  assert.deepEqual(targets(sharedMonths(data,"CA-NEW")),["2022-06","2022-07"]);
  assert.deepEqual(sharedMonths(data,"__proto__"),[]);
  assert.equal(roundFor(data,"CA-NEW","2022-06",null).cut,"2021-12");
  assert.equal(roundFor(data,"CA-NEW","2022-06","2022-06"),null);
  assert.equal(roundFor(data,"CA-NEW","2022-06","2021-05"),null);
  assert.equal(roundFor(data,"CA-NEW","2022-06","2021-06").index,11);
  assert.equal(roundFor(data,"CA-NEW","2022-06","2022-05").index,22);
});
test("A gap or mismatched record prevents a round. Deflation and zero are observations",()=>{
  const data = sample();
  data.places.CAN["2021-08"] = [-0.5,100,99.5,"v11"];
  data.places["CA-NEW"]["2021-08"] = [0,100,100,"v12"];
  assert.ok(game(data));
  data.places["CA-NEW"]["2021-08"] = [0,100,100];
  assert.equal(game(data),null);
  delete data.places["CA-NEW"]["2021-08"];
  assert.equal(game(data),null);
});
test("Only the national line stays visible. The hidden values do not influence the scale",()=>{
  const data = sample();
  const first = game(data);
  data.places["CA-NEW"]["2022-06"] = [55,100,155,"v12"];
  const second = game(data);
  assert.deepEqual(clues(first,false),clues(second,false));
  assert.deepEqual(limits(first),limits(second));
  assert.equal(clues(first,false).filter(p=>p.local===null).length,6);
  assert.equal(clues(second,false).at(-1).country,1);
  assert.equal(clues(second,true).at(-1).local,55);
});
test("Replays pin both lines and the cutoff. Appending later observations preserves the link",async()=>{
  const data = sample();
  const first = await challengeLink(game(data));
  assert.deepEqual([...first.keys()], ["challenge","end","cut","edition"]);
  data.places.CAN["2022-08"] = [2,100,102,"v11"];
  assert.equal(String(await challengeLink(game(data))),String(first));
  data.places["CA-NEW"]["2022-06"][1] = 100.01;
  assert.notEqual(String(await challengeLink(game(data))),String(first));
  data.places["CA-NEW"]["2022-06"][1] = 100;
  data.places.CAN["2020-10"][0] = 1.5;
  assert.notEqual(String(await challengeLink(game(data))),String(first));
});
test("Explains signed percentage point differences without floating point noise",()=>{
  assert.equal(gap(9.1,8.1),"1.0 percentage point above");
  assert.equal(gap(7.9,9.1),"1.2 percentage points below");
  assert.equal(gap(-1.1,-1.1),"the same as");
});
