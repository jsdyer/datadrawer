import assert from "node:assert/strict";
import test from "node:test";
import {samples,sizes,readDays,trend} from "../web/check-model.mjs";

const day = "2026-12-25";
const now = Date.parse("2027-01-12T00:00:00Z");
const packet = {day, partial:true, sampled:true, bots:[
  {family:"CoolCode checks",requests:12,bytes:1200},
  {family:"New name",requests:20,bytes:222},
  {family:"Older record",requests:10},
]};
const base = {start:day, through:"2026-12-27", days:[packet]};

test("combined compression uses summed sizes, including extra samples", () => {
  const summed = sizes(samples);
  assert.equal(summed.body,2738082);
  assert.equal(summed.decoded,27202403);
  assert.equal((100*summed.reduction).toFixed(1),"89.9");
  const extra = sizes([...samples,{body:10,decoded:450}]);
  assert.equal(extra.reduction,1-2738092/27202853);
});

test("missing days and unpublished bytes remain gaps, including on newer labels", () => {
  const archive = readDays({...base,days:[packet,{...packet,day:base.through,bots:[
    {family:"New name",requests:10,bytes:0}
  ]}]},now);
  assert.deepEqual(archive.families,["CoolCode checks","New name"]);
  const rows = trend(archive,"New name",base.through);
  assert.equal(rows[0].value.mean,11.1);
  assert.equal(rows[0].value.sampled,true);
  assert.equal(rows[0].value.partial,true);
  assert.equal(rows[1].value,undefined);
  assert.equal(rows[2].value.mean,0);
  assert.equal(trend(archive,"New name",day).length,1);
  assert.equal(trend(archive,"New name","2027-01-10").length,14);
  assert.deepEqual(readDays({start:day,through:null,days:[]},now).families,[]);
});

test("reject early, duplicated or below-threshold releases", () => {
  assert.throws(()=>readDays(base,Date.parse("2026-12-28T23:59:59Z")));
  assert.throws(()=>readDays({...base,days:[packet,packet]},now));
  for(const change of [{requests:9},{bytes:-1},{family:""}]) {
    assert.throws(()=>readDays({...base,days:[{...packet,bots:[{...packet.bots[0],...change}]}]},now));
  }
});
