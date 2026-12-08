import test from "node:test";
import assert from "node:assert/strict";
import { delta, changed, csv, latest, match } from "../web/model.mjs";
test("missing is distinct from zero, incompatible units cannot be subtracted", () => {
  assert.equal(delta({ value: 0 }, { value: 2 }), 2);
  assert.equal(delta({ value: null }, { value: 0 }), null);
  assert.equal(
    delta({ value: 1, unit: "HA" }, { value: 2, unit: "SQ-M" }),
    null,
  );
  assert(changed({ detail: "Owned" }, { detail: "Leased" }));
});
test("select indexed revision, normalized search and safe CSV", () => {
  assert.deepEqual(
    latest(
      [
        { period: "x", hash: "a" },
        { period: "x", hash: "b" },
      ],
      { x: { hash: "b" } },
    ),
    [{ period: "x", hash: "b" }],
  );
  assert(match({ name: "Québec" }, "quebec"));
  assert(csv([["=1+1"]]).includes("'="));
});
