import test from "node:test";
import assert from "node:assert/strict";
import { snapshot } from "../web/world.mjs";
import { match, prepare } from "../web/mix.mjs";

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
