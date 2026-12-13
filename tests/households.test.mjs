import test from "node:test";
import assert from "node:assert/strict";
import {
  catalogue,
  comparison,
  discover,
  sample,
  selection,
} from "../web/households/model.mjs";

const indicators = {
  electricity: "Electricity",
  mobile: "Mobile phone",
  radio: "Radio",
};
const rounds = [
  {
    id: "KE2022DHS",
    country: "KE",
    name: "Kenya",
    year: 2022,
    label: "2022",
    values: {
      electricity: [57.8, 90.4, 35.7],
      mobile: [93.5, 97.4, 90.9],
      radio: [65.8, 71.2, 62.1],
    },
  },
  {
    id: "ZZ2010DHS",
    country: "ZZ",
    name: "Example",
    year: 2010,
    label: "2010",
    values: { mobile: [0, 0, null], radio: [30, 20, 36] },
  },
  {
    id: "KE1993DHS",
    country: "KE",
    name: "Kenya",
    year: 1993,
    label: "1993",
    values: { electricity: [10.9, null, null], radio: [51.9, null, null] },
  },
  {
    id: "KE2008DHS",
    country: "KE",
    name: "Kenya",
    year: 2008,
    label: "2008-09",
    values: { electricity: [23, null, null], mobile: [61.5, 85.6, 53] },
  },
];
const groups = catalogue({ surveys: rounds, indicators });
const choose = (query) => selection(groups, indicators, query);

test("Default shows the latest Kenya survey and ranks published shares", () => {
  assert.deepEqual([...groups.keys()], ["ZZ", "KE"]);
  const state = choose({});
  assert.equal(state.round.id, "KE2022DHS");
  assert.equal(state.item, "mobile");
  assert.deepEqual(state.ranking, ["mobile", "radio", "electricity"]);
  const stats = comparison(state);
  assert.deepEqual(stats.higher, ["mobile", "radio"]);
  assert.equal(stats.aboveElectricity, 35.7);
  assert.equal(stats.urbanMinusRural, 6.5);
});

test("Change uses the first and last observed rounds for this item alone", () => {
  const state = choose({ country: "KE", survey: "KE2008DHS", item: "mobile" });
  assert.equal(state.round.label, "2008-09");
  assert.deepEqual(
    state.rounds.map((r) => sample(r, state.item)),
    [null, 61.5, 93.5],
  );
  const stats = comparison(state);
  assert.equal(stats.first.label, "2008-09");
  assert.equal(stats.last.label, "2022");
  assert.equal(stats.change, 32);
  assert.equal(stats.aboveElectricity, 38.5);
});

test("No unavailable indicator, invalid survey or different country can leak values", () => {
  assert.equal(
    choose({ country: "KE", survey: "KE1993DHS", item: "mobile" }).item,
    "electricity",
  );
  assert.equal(
    choose({ country: "ZZ", survey: "KE2008DHS", item: "radio" }).round.id,
    "ZZ2010DHS",
  );
  assert.equal(
    choose({ country: "__proto__", item: "constructor" }).item,
    "mobile",
  );
  const stats = comparison(choose({ country: "ZZ", item: "radio" }));
  assert.equal(stats.urbanMinusRural, -16);
  assert.equal(stats.aboveElectricity, null);
  assert.equal(stats.higher, null);
  assert.equal(stats.change, null);
});

test("A zero percentage is displayed while missing or invalid shares remain absent", () => {
  const state = choose({ country: "ZZ", item: "mobile" });
  assert.equal(sample(state.round, "mobile"), 0);
  assert.equal(sample(state.round, "mobile", 2), null);
  assert.equal(comparison(state).urbanMinusRural, null);
  for (const value of [null, undefined, -5, 104, "12", Infinity]) {
    assert.equal(sample({ values: { radio: [value] } }, "radio"), null);
  }
  assert.throws(
    () => catalogue({ surveys: [], indicators }),
    /No survey rounds/,
  );
});

test("Tied items are not counted as more common than electricity", () => {
  const tied = catalogue({
    indicators,
    surveys: [
      {
        ...rounds[0],
        values: { electricity: [25, 20, 30], mobile: [25, 30, 20] },
      },
    ],
  });
  const stats = comparison(selection(tied, indicators, {}));
  assert.deepEqual(stats.higher, []);
  assert.equal(stats.aboveElectricity, 0);
});

test("Surprise offers another country with a real survey and the strongest item when possible", () => {
  assert.deepEqual(discover(groups, indicators, "ZZ"), {
    country: "KE",
    survey: "KE2022DHS",
    item: "mobile",
  });
  assert.equal(
    choose(discover(groups, indicators, "KE")).round.id,
    "ZZ2010DHS",
  );
});
