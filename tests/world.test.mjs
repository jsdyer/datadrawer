import test from "node:test";
import assert from "node:assert/strict";
import { snapshot, barScale } from "../web/world.mjs";
import { groundMetres } from "../web/exhibits.mjs";
import { match, prepare } from "../web/mix.mjs";
import { crawlReading } from "../web/profiles.mjs";

test("crawl selector uses counts from the selected year and release", () => {
  const samples = [["A", 1, 10], ["B", 9, 9]];
  assert.deepEqual(crawlReading(samples), {part:10, total:19, ratio:10/19});
  assert.equal(crawlReading(samples, "B").ratio, 1);
  assert.equal(crawlReading(samples, "absent"), null);
  assert.equal(crawlReading([["A", 6, 1], ["B", 12, 1]]).ratio, 9);
});

test("opposite signs share zero and negative pairs point left", () => {
  assert.deepEqual(barScale([{value:-2},{value:3}]), [
    {zero:40,start:0,width:40},{zero:40,start:40,width:60},
  ]);
  assert.deepEqual(barScale([{value:-2},{value:-1}])[1], {zero:100,start:50,width:50});
  assert.equal(barScale([{value:null},{value:0}])[0].width, 0);
});

test("map distance uses geographic positions independently of pixel spacing", () => {
  const d = groundMetres([1,2,0,0],[4,5,1,0]);
  assert.equal(Math.round(d),111195);
  assert.equal(groundMetres([1,2,0,0],[100,200,0,0]),0);
});

test("a budget buys either item at the selected date, with no invented prices", () => {
  const series = { a: ["A", { t: 2.5 }], b: ["B", { earlier: 1, t: 0 }] };
  const at = (t, budget) => snapshot(series, ["a", "b"], t, budget).map((r) => r.value);
  assert.deepEqual(at("t", 20), [8, null]);
  assert.deepEqual(at("earlier", 10), [null, 10]);
  assert.deepEqual(at("t"), [2.5, 0]);
});

test("World tour combines with search and keeps the public source filter", () => {
  const deck = prepare({
    groups: { a: { publicSource: true }, b: { publicSource: false } },
    cards: [
      { k: "a", title: "Texas", world: true }, { k: "a", title: "Canada", world: true },
      { k: "b", title: "Texas", world: true }, { k: "a", title: "Texas" },
    ],
  });
  assert.deepEqual(match(deck, { shelf: "world", stream: "1", q: "Texas" }), [deck[0]]);
});
