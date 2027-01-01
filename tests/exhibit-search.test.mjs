import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { findExhibits } from "../web/mix.mjs";

test("all interactive exhibits are discoverable and have a destination", () => {
  const directory = readFileSync(new URL("../web/explore/index.html", import.meta.url), "utf8");
  const paths = new Set([...directory.matchAll(/href="\.\.\/([a-z-]+(?:\/[a-z-]+)*)\//g)].map((m) => "./" + m[1] + "/"));
  const queries = ["honey revisions", "weekend clocks", "rail freight", "ice cores", "plastic", "Ontario library", "copper", "greenhouse gas", "household debt", "Measurement Canada", "Ontario solar eclipse"];
  const urls = queries.map((q) => {
    const [hit] = findExhibits(q);
    assert.ok(hit, q);
    assert.ok(existsSync(new URL("../web/" + hit.url + "index.html", import.meta.url)));
    return hit.url;
  });
  assert.deepEqual(new Set(urls), paths);
});
test("ice cores match ordinary spellings without leaking into unrelated queries", () => {
  for (const q of ["Ice core", "ice-core", "CO₂", "CO2", "Deep climate", "800,000 years", "Antarctic ice", "ice cores"]) {
    assert.deepEqual(findExhibits(q).map((c) => c.url), ["./deep-climate/"], q);
  }
  for (const q of ["", "the", "a", "railroad ice", "ice Toronto", "<img>"]) assert.deepEqual(findExhibits(q), []);
});
