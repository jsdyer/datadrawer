import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { availableTours } from "../web/tours.mjs";

const { stories } = JSON.parse(readFileSync(new URL("../web/stories.json", import.meta.url), "utf8"));

test("each tour has a stable link and four different charts from the story catalogue", () => {
  const tours = availableTours(stories);
  assert.deepEqual(tours.map(t => t.id), ["halifax", "sky", "web", "breakfast", "showtime", "spring"]);
  const seen = new Set();
  for (const tour of tours) {
    assert.ok(tour.title && tour.description);
    assert.equal(tour.stops.length, 4);
    for (const { slug, prompt } of tour.stops) {
      assert.ok(prompt.includes("?"), slug);
      assert.ok(!seen.has(slug), slug);
      seen.add(slug);
    }
  }
});

test("a partial feed keeps the tour order, skips missing charts and drops tours with fewer than two stops", () => {
  const cards = ["halifax-glow", "sunspots", "ferry", "ferry", "unrelated"].map(slug => ({slug}));
  const tours = availableTours(cards);
  assert.deepEqual(tours.map(t => t.id), ["halifax"]);
  assert.deepEqual(tours[0].stops.map(s => s.slug), ["ferry", "halifax-glow"]);
  assert.deepEqual(availableTours([]), []);
});
