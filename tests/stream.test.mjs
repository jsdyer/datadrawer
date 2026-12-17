import test from "node:test";
import assert from "node:assert/strict";
import { explore, landmarks, difference, previousYear } from "../web/stream.mjs";
import { prepare, match } from "../web/mix.mjs";

const groups = {
  a: { topic: "Food", publicSource: true },
  b: { topic: "Food", publicSource: true },
  c: { topic: "Travel", publicSource: true },
  d: { topic: "Sky", publicSource: true },
  extra: { topic: "Private" },
};
const cards = prepare({
  groups,
  cards: Object.keys(groups).flatMap((k, j) =>
    Array.from({ length: j ? 9 : 700 }, (_, i) => ({
      k,
      slug: k + i,
      title: k + i,
      style: i % 2 ? "line" : "calendar",
      featured: i < 2,
    })),
  ),
});
test("every subject gets a turn, even with very unequal collection sizes", () => {
  const deck = match(cards, { stream: "1" }, new Set());
  assert.equal(deck.length, cards.length - 9);
  assert.equal(
    match(cards, { stream: "1", sources: "all" }, new Set()).length,
    cards.length,
  );
  const a = explore(deck, 12);
  assert.deepEqual(a, explore(deck, 12));
  assert.notDeepEqual(a, explore(deck, 13));
  assert.equal(new Set(a.map((c) => c.slug)).size, deck.length);
  for (let i = 0; i < 27; i += 3)
    assert.equal(new Set(a.slice(i, i + 3).map((c) => c.group.topic)).size, 3);
  for (let i = 1; i < 27; i++)
    assert.notEqual(a[i].group.topic, a[i - 1].group.topic);
  const food = explore(
    match(cards, { stream: "1", topic: "Food" }, new Set()),
    15,
  );
  assert.equal(new Set(food.slice(0, 2).map((c) => c.k)).size, 2);
  assert.deepEqual(explore([], 4), []);
  assert.deepEqual(explore(deck.slice(0, 1), 4), deck.slice(0, 1));
});
test("jump targets use actual observations, with earliest ties", () => {
  assert.deepEqual(
    landmarks([
      ["a", 4],
      ["b", -2],
      ["c", 5],
      ["d", 5],
    ]),
    [
      ["First", 0],
      ["Low", 1],
      ["High", 2],
      ["Latest", 3],
    ],
  );
});
test("common words reach the intended charts without unrelated table rows", () => {
  const all = prepare({
    groups: {
      pantry: { keywords: "coffee wheat" },
      uscoffee: { name: "Coffee prices" },
      air: { name: "Airline passengers" },
      planets: { name: "Planets" },
      nsbirth: { keywords: "birth rates" },
    },
    cards: [
      ["pantry", "Coffee"],
      ["pantry", "Wheat"],
      ["uscoffee", "Coffee prices"],
      ["air", "Canada"],
      ["planets", "Planets"],
      ["nsbirth", "Birth rate"],
      ["nsbirth", "Death rate"],
    ].map(([k, title]) => ({ k, title })),
  });
  const find = (q) => match(all, { q }, new Set()).map((c) => c.title);
  assert.deepEqual(find("coffee"), ["Coffee", "Coffee prices"]);
  assert.deepEqual(find("cost of coffee"), ["Coffee prices"]);
  assert.deepEqual(find("planes"), ["Canada"]);
  assert.deepEqual(find("babies"), ["Birth rate"]);
});

test("pinned differences retain units and tiny changes without implying relative growth", () => {
  assert.equal(
    difference(25, 20, "% of population"),
    "is 5 percentage points lower.",
  );
  assert.equal(difference(0, 0, "people"), "has the same value.");
  assert.equal(difference(-0.0000001, 0, "mm"), "is 0.0000001 mm higher.");
});
test("supplying tools, public publishers and topics are independent filters", () => {
  const items = prepare({
    groups: {
      pantry: { publicSource: true, topic: "Food" },
      grocer: { publicSource: true, topic: "Food" },
      fees: { publicSource: true, topic: "Education" },
      ports: { topic: "Networks" },
    },
    cards: ["pantry", "grocer", "fees", "ports"].map((k) => ({
      k,
      slug: k,
      title: k,
    })),
  });
  const keys = (params) =>
    match(items, { stream: "1", via: "tools", ...params }, new Set()).map(
      (c) => c.k,
    );
  assert.deepEqual(keys({}), ["grocer", "fees"]);
  assert.deepEqual(keys({ topic: "Food" }), ["grocer"]);
  assert.deepEqual(keys({ via: "tuitiontrail" }), ["fees"]);
  assert.deepEqual(keys({ via: "ix-ledger" }), []);
  assert.deepEqual(keys({ sources: "all" }), ["grocer", "fees", "ports"]);
});

test("match exact prior calendar month even when months are skipped", () => {
  const points = [["2024-09", 0], ["2024-11", 7], ["2025-09", 3], ["2025-10", 5], ["2025-11", 9]];
  assert.equal(previousYear(points, 2), 0);
  assert.equal(previousYear(points, 3), -1);
  assert.equal(previousYear(points, 4), 1);
  assert.equal(previousYear(points, 0), -1);
  assert.equal(previousYear([["2024-01", null], ["2025-01", 9]], 1), -1);
});
