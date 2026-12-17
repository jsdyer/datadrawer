import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { chartCSV, readCard, validateCard } from "../web/wall-data.mjs";
import { destinations } from "../web/tools.mjs";

const card = {
  slug:"pair", k:"population", id:"A", title:"Two towns", start:"2019-01", end:"2021-01",
  group:{rate:"year", publisher:"Town", url:"https://example.org", checked:"2026-12-01"},
};
const pair = {
  slug:card.slug, title:card.title, unit:"people", legend:["Town A","Town B"],
  record:"?drawer=population&id=A&compare=B", other:"B", focus:card.end,
  points:[["2019-01",10,null],["2020-01",0,16],["2021-01",12,18]],
  pos:[[0,20],[1,2],[2,22]], comparison:{provisional:{"2021-01":["B"]}},
};

test("CSV retains missing, zero and provisional observations with their own IDs", () => {
  const lines = chartCSV(card, pair).trimEnd().split("\r\n");
  assert.equal(lines.length, 7);
  assert.match(lines[2], /"2019-01","year","population","B","Town B","","people","No reading"/);
  assert.match(lines[3], /"Town A","0"/);
  assert.match(lines[6], /"Town B","18","people","provisional","Town","https:\/\/example.org","2026-12-01"/);
});

test("Reject a wrong series, swapped dates, missing readings and broken plot coordinates", () => {
  assert.equal(validateCard(card, pair), pair);
  for (const damage of [
    d => d.other = "C", d => d.record = d.record.replace("id=A","id=C"),
    d => d.pos.pop(), d => d.pos[0][0] = Infinity, d => d.points[1][0] = card.start,
    d => d.points[0][1] = null, d => d.points[1][2] = "16", d => d.focus = "2025-01",
    d => d.points[1].reverse(), d => d.slug = "else",
  ]) {
    const broken = structuredClone(pair);
    damage(broken);
    assert.throws(() => chartCSV(card, broken));
  }
});

test("An equally sized chart from a different edition fails before display", async t => {
  const text = JSON.stringify(pair);
  const rev = createHash("sha256").update(text).digest("hex").slice(0,24);
  let body = text;
  t.mock.method(globalThis, "fetch", async url => {
    assert.equal(url, "./feed/pair.json?v=" + rev);
    return new Response(body);
  });
  assert.deepEqual(await readCard({...card,rev}), pair);
  body = text.replace(",18]", ",19]");
  assert.notEqual(body, text);
  await assert.rejects(readCard({...card,rev}), /edition changed/);
});

test("Grocery links keep the product or province and use only available import years", () => {
  const go = (...args) => destinations(...args).find(d => d.handoff)?.path;
  assert.equal(go("grocer","eggs","","1914-01"), "/priceatlas/?product=v1353834290&areas=CA%2CBC%2CON%2CNS#explore");
  assert.equal(go("localcpi","CA-BC"), "/priceatlas/?areas=CA%2CBC&yearArea=BC#year-changes");
  assert.equal(go("localcpi","CA-Vancouver"), undefined);
  assert.equal(go("honey","total","","2023-01"), "/importtrail/records/hs-040900/2023/");
  assert.equal(go("honey","total","","1920-01"), "/importtrail/records/hs-040900/");
});
