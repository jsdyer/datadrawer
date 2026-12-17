import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {settings,address,bounds,cores,nearest,files,modern,maunaLink} from '../web/deep-climate/model.mjs';
const read=name=>JSON.parse(readFileSync(new URL('../web/'+name,import.meta.url),'utf8'));
const data=read('deep-climate/records.json');
test('core estimates remain independently dated and preserve gaps',()=>{
  const {gas, ice}=cores(data);
  assert.deepEqual(nearest(gas,21000),{x:20964.43,value:190.87,sigma:.82});
  assert.equal(nearest(ice,21000).x,21014.8594);
  assert.equal(nearest(ice,21000).value,-9.25);
  assert.equal(nearest(ice,125000).value,1.11);
  assert.equal(nearest(ice,0).x,38.37379);
  assert.equal(nearest(gas,800000).x,798681.30);
  assert.equal(nearest(ice,2219).isotope,null);
  assert.throws(()=>cores({...data,count:7701}));
});
test('zoom and pins round trip, even a zero age',()=>{
  const ref={pin:0,age:600000,range:bounds(600000,40000)};
  assert.deepEqual(settings(address(ref)),ref);
  assert.equal(settings('?age=-1&pin=NaN&older=1300000').age,21000);
  assert.equal(settings('?age=800000&span=40000&older=42000').range.younger,760000);
  assert.equal(settings('?age=0&span=160000').range.older,160000);
});
test('calendar years have independent dated sources and edition pointers',()=>{
  const data=read('data/co2/index.json'),buckets=files(data).map(f=>read('data/co2/'+f));
  const rows=modern(data,buckets);
  assert.equal(rows[0].year,1959);
  assert.equal(rows.at(-1).year,1958+Object.keys(data.latest).length);
  assert.equal(maunaLink(1959,2000),'../?drawer=co2&id=mlo&from=1959-01&to=2000-01#explore');
  assert.throws(()=>modern(data,buckets.slice(1)));
  const temp=structuredClone(data);
  temp.latest['1960-01'].file='../wrong.json';
  assert.throws(()=>files(temp));
  const original=buckets[0][0],v={...original,hash:'0'.repeat(64),rows:[{id:'mlo',value:205}]};
  assert.deepEqual(modern(data,[[...buckets[0],v],...buckets.slice(1)]),rows);
  assert.throws(()=>modern(data,[[...buckets[0],original],...buckets.slice(1)]));
});
