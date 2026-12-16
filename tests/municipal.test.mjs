import test from "node:test";
import assert from "node:assert/strict";
import { currentExport } from "../web/shared.mjs";
test("Historical download links follow only the matching municipal export", () => {
  const old = "https://data.seattle.gov/api/views/65db-xm6k/rows.csv?accessType=DOWNLOAD";
  const active = "https://data.seattle.gov/api/v3/views/65db-xm6k/export.csv";
  assert.equal(currentExport(old), active);
  assert.equal(currentExport(active), active);
  assert.equal(currentExport(old + "&year=2019"), old + "&year=2019");
  assert.equal(currentExport("/other/"), "/other/");
});
