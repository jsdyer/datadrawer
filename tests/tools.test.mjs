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
import { organizationLinks } from "../web/trails.mjs";
test("encode company names independently for the four receiving tools", () => {
  const links = organizationLinks("A&B #2").map((x) => x[1]);
  assert.equal(links.length, 4);
  assert.ok(links.includes("/lobbytrail/#query=A%26B+%232"));
  assert.ok(links.includes("/granttrail/#q=A%26B+%232"));
  assert.match(
    destinations("ports", "10 Gbps port")[0].path,
    /service=10\+Gbps\+port#history/,
  );
});
import { satellite } from "../web/trails.mjs";
test("a station day opens the corresponding satellite date and longitude-first extent", () => {
  const u = new URL(satellite("2026-12-01", ["2026-12-08", 49, -123]));
  assert.equal(u.searchParams.get("t"), "2026-12-01");
  assert.equal(u.searchParams.get("v"), "-126.000,47.000,-120.000,51.000");
  assert.match(u.searchParams.get("l"), /Thermal_Anomalies/);
});
