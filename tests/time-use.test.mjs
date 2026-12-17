import test from "node:test";
import assert from "node:assert/strict";
import {
  byActivity,
  category,
  compare,
  duration,
  hour,
  intervalStatus,
  levels,
  readings,
} from "../web/life-in-minutes/model.mjs";

test("survey clocks wrap at midnight and noon", () => {
  assert.deepEqual(
    [0, 96, 144, 287].map((i) => hour(i)),
    ["12:00 am", "8:00 am", "12:00 pm", "11:55 pm"],
  );
  assert.equal(hour(287, 4), "11:59 pm");
  assert.equal(duration(348), "5h 48m");
  assert.equal(duration(null), "—");
  assert.equal(duration(0), "0m");
});

test("largest gap uses the earliest tied tenth of a point, never a missing cell", () => {
  const days = [Array(288).fill([null]), Array(288).fill([90])];
  days[0][5] = ["0s"];
  days[0][6] = [1.7];
  days[1][6] = [1.6];
  days[0][8] = [0.2];
  days[1][8] = [0.3];
  assert.deepEqual(compare(days), { paired: [6, 8], largest: 6 });
  assert.throws(() => compare([[0], [0]]));
});

test("exclude unreliable bounds even when both limits are present", () => {
  // StatCan 45-10-0105, sleep aged 15–34, 00:00 weekday.
  assert.match(intervalStatus([74.7, 70.8, 70.8]), /excludes/);
  assert.equal(intervalStatus([27.3, 25.8, 29]), "");
  assert.notEqual(
    intervalStatus(["0s", "0s", "0s"]),
    intervalStatus([null, null, null]),
  );
});

test("age-specific activity filters keep parent and component rows separate", () => {
  const selected = { geo: "Ontario", age: "Ages 15+", gender: "Everyone" };
  const rows = Array.from({ length: 26 }, (_, i) => ({
    ...selected,
    id: "r1a" + (i + 1) + "y1g1",
    value: i === 12 ? null : i,
  }));
  rows.push({ ...rows[0], geo: "Quebec" });
  const all = byActivity(rows, selected, "all");
  assert.equal(all.length, 13);
  assert.equal(category(all[0]), 26);
  assert.deepEqual(
    byActivity(rows, selected, "11").map(category),
    [15, 14, 12, 13],
  );
  assert.equal(new Set(Object.values(levels).flat()).size, 26);
});

test("a new release cannot silently select an older year's revision", () => {
  const latest = { "2022-01": { file: "2020s", hash: "b", count: 1 } };
  const data = { period: "2022-01", hash: "a", rows: [{ id: "id" }] };
  const next = { ...data, hash: "b" };
  assert.deepEqual(readings(latest, { "2020s": [data, next] }), [next]);
  assert.throws(() => readings(latest, { "2020s": [data] }));
  assert.throws(() => readings(latest, { "2020s": [{ ...next, rows: [] }] }));
});
