import test from "node:test";
import assert from "node:assert/strict";
import {
  deal,
  neighbours,
  stroke,
  error,
  bounds,
  split,
} from "../web/play-model.mjs";
import { destinations } from "../web/tools.mjs";
test("daily deal is repeatable and distributes subjects", () => {
  const a = Array.from({ length: 100 }, (_, i) => ({
    k: String(i % 9),
    slug: String(i),
  }));
  assert.deepEqual(deal(a, "day"), deal(a, "day"));
  assert.equal(new Set(deal(a, "day").map((c) => c.k)).size, 9);
});
test("closest shapes exclude the same collection and keep one per other group", () => {
  const cards = ["a", "a", "b", "b", "c"].map((k, i) => ({ k, slug: i }));
  const shapes = [
    [0, 10],
    [0, 10],
    [0, 3],
    [0, 9],
    [0, 5],
  ].map((v) => [v, "2020"]);
  assert.deepEqual(
    neighbours(cards[0], cards, shapes).map((c) => c.slug),
    [3, 4],
  );
});
test("reverse sketch, negative scale, constant prefix and mean absolute error", () => {
  const a = [];
  stroke(a, 2, 2, 0, -2);
  assert.deepEqual(a, [-2, 0, 2]);
  assert.equal(error([0, 1, 2], a), 1);
  assert.ok(bounds([0, 0])[0] < 0);
  assert.equal(split(8), 4);
});
test("regional and clock links carry the actual selection", () => {
  assert.match(
    destinations("glow", "CAN007008", "", "2016-01")[0].path,
    /city=halifax&a=CAN007008.*year=2016/,
  );
  const url = new URL(
    destinations("clocks", "Pacific/Apia|7", "", "2012-01")[0].path,
    "https://coolcode.ca",
  );
  const p = new URLSearchParams(url.hash.slice(1));
  assert.equal(p.get("zone"), "Pacific/Apia");
  assert.equal(Number(p.get("at")), Date.UTC(2012, 6, 1, 12) / 1000);
});
test("Christmas calendar receives the selected station, metric and year", () => {
  assert.equal(
    destinations("christmassnow", "8202250:3", "", "1991-01")[0].path,
    "/weatherarchive/christmas/?station=8202250&year=1991&metric=MAX_TEMPERATURE",
  );
});
test("an eclipse chart year opens that year in the atlas", () => {
  assert.equal(
    destinations("eclipse", "*", "", "1979-01")[0].path,
    "/eclipseatlas/#year=1979",
  );
});
