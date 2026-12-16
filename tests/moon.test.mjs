import test from "node:test";
import assert from "node:assert/strict";
import { currentExport } from "../web/shared.mjs";

test("Archived NASA links open the correct annual file", () => {
  const base = "https://svs.gsfc.nasa.gov/vis/a000000/";
  const root = "https://science.nasa.gov/specials/apps/dial-a-moon/jsons/years/";
  for (const [year, path] of [[2026, "a005500/a005587/"], [2027, "a005600/a005691/"]]) {
    const name = "mooninfo_" + year + ".json";
    const old = base + path + name;
    assert.equal(currentExport(old), root + name);
    assert.equal(currentExport(root + name), root + name);
    assert.equal(currentExport(old + "?version=1"), old + "?version=1");
  }
});
