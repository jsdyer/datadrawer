import test from "node:test";
import assert from "node:assert/strict";
import { mix, prepare, match, dateText } from "../web/mix.mjs";
const groups = {
  a: { topic: "Weather", rate: "day", name: "Montréal" },
  b: { topic: "Space", rate: "year" },
  c: { topic: "Travel", rate: "year" },
};
const cards = prepare({
  groups,
  cards: Array.from({ length: 103 }, (_, i) => ({
    k: i < 100 ? "a" : i === 100 ? "b" : "c",
    slug: "s" + i,
    title: "Reading " + i,
    start: i === 100 ? "1700-01" : "2024-01",
    end: "2025-01",
    game: i === 100,
  })),
});
test("a large collection gets one turn in the opening deal and no duplicates", () => {
  const first = mix(cards, 19);
  assert.equal(new Set(first.slice(0, 3).map((c) => c.k)).size, 3);
  assert.deepEqual(first, mix(cards, 19));
  assert.notDeepEqual(first, mix(cards, 20));
  assert.equal(new Set(first).size, cards.length);
  const picked = cards.map((c, i) => ({ ...c, featured: i % 4 === 0 }));
  assert.ok(
    mix(picked, 3)
      .slice(0, 2)
      .every((c) => c.featured),
  );
});
test("combine search, century, topic, saved and playable filters", () => {
  assert.equal(match(cards, { q: "montreal", period: "day" }).length, 100);
  assert.deepEqual(
    match(
      cards,
      { topic: "Space", period: "century", guess: "1", shelf: "saved" },
      new Set(["s100"]),
    ),
    [cards[100]],
  );
  assert.equal(match(cards, { q: "Montreal", guess: "1" }).length, 0);
  assert.equal(dateText("2020-04", "quarter"), "2020 Q2");
});
test("rain excludes trains, ferries finds ferry, and a place in a linked tool does not match every row", () => {
  const a = prepare({
    groups: {
      halifax: { name: "Halifax ferry passengers", topic: "Travel" },
      rain: { name: "Rainfall" },
      rail: { name: "Passenger trains" },
    },
    cards: ["halifax", "rain", "rail"].map((k) => ({ k, title: k })),
  });
  assert.deepEqual(
    match(a, { q: "ferries" }).map((c) => c.k),
    ["halifax"],
  );
  assert.deepEqual(
    match(a, { q: "rain" }).map((c) => c.k),
    ["rain"],
  );
});
test("search keywords never replace the public licence caption", () => {
  const deck = prepare({groups:{a:{terms:"Original counts", keywords:"campus"}}, cards:[{k:"a"}]});
  assert.equal(match(deck, {q:"campus"}, new Set())[0].group.terms, "Original counts");
});
test("legacy bookmarks find the agency charts while names and places remain searchable", () => {
  const deck = prepare({
    groups: {
      eggs: {keywords:"economic history",publisher:"US Bureau of Labor Statistics"},
      sky: {publisher:"Fred Espenak"}, snow: {name:"Fredericton"}
    },
    cards: ["eggs","sky","snow"].map(k=>({k})),
  });
  const find = q => match(deck,{q},new Set()).map(c=>c.k);
  assert.deepEqual(find("economic history"),["eggs"]);
  assert.deepEqual(find("FRED"),["eggs"]);
  assert.deepEqual(find("Federal Reserve Economic Data"),["eggs"]);
  assert.deepEqual(find("Fred Espenak"),["sky"]);
  assert.deepEqual(find("Fredericton"),["snow"]);
});

test("hands-on filters combine with public sources and guessing", () => {
  const set = prepare({
    groups: { a: { publicSource: true }, b: { publicSource: false } },
    cards: [
      { interactive: true, k: "a", game: false },
      { interactive: true, k: "b", game: true },
      { k: "a", game: true },
    ],
  });
  const opts = { stream: 1, shelf: "interactive", q: "" };
  assert.deepEqual(match(set, opts, new Set()), [set[0]]);
  assert.deepEqual(
    match(set, { ...opts, sources: "all" }, new Set()),
    set.slice(0, 2),
  );
  assert.deepEqual(match(set, { ...opts, stream: 0, guess: true }, new Set()), [
    set[1],
  ]);
});

test("punctuation in provincial initials does not split them into single letters", () => {
  const index = prepare({groups, cards:[
    {k:"a", title:"BC and N.S.", slug:"regions"},
    {k:"a", title:"Buy cars", slug:"cars"},
  ]});
  for (const q of ["BC","B.C.","NS","N.S."]) {
    assert.deepEqual(match(index,{q},new Set()).map(c => c.slug),["regions"]);
  }
});
