import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { destinations } from "../web/tools.mjs";
test("every published collection has distinct local destinations with explanations", () => {
  const { drawers } = JSON.parse(
    readFileSync(new URL("../web/data/status.json", import.meta.url)),
  );
  for (const [key, d] of Object.entries(drawers)) {
    const links = destinations(key, d.default || "");
    assert.ok(links.length, key);
    assert.equal(new Set(links.map((t) => t.path)).size, links.length);
    for (const t of links) {
      assert.match(t.path, /^\/[a-z0-9-]+\//);
      assert.ok(t.title && t.description);
    }
  }
});
test("carry only known geographic IDs, including leading zeros and both Langleys", () => {
  assert.equal(
    destinations("bcmun", "15001", "15002")[0].path,
    "/census-lens/?left=2021A00055915001&right=2021A00055915002",
  );
  assert.match(destinations("bcmun", "1003")[0].path, /5901003/);
  assert.equal(destinations("bcmun", "15999")[0].path, "/census-lens/");
  assert.match(
    destinations("move", "Nova Scotia-in", "Ontario-out")[0].path,
    /000212&right=2021A000235/,
  );
});
test("select the exact visit, airport, currency and departure direction", () => {
  assert.equal(
    destinations("webeditions", "canada", "", "2026-12-01T00:00:00Z")[0].path,
    "/govtrackercensus/#visit=2026-12-01T00%3A00%3A00Z&id=canada",
  );
  assert.match(
    destinations("checkpointtime", "Halifax|PBS")[0].path,
    /airport=annual-Halifax/,
  );
  assert.match(destinations("boc", "FXMJPYCAD")[0].path, /series=FXJPYCAD/);
  assert.match(destinations("halifax", "FerryDH")[0].path, /alderney-ferry/);
  assert.match(
    destinations("halifax", "FerryHW")[0].path,
    /halifax-ferry-terminal/,
  );
});
