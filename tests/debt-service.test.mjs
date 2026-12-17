import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {historyRows,files,selection,links,movement,quarter} from '../web/debt-service/model.mjs';
const read=name=>JSON.parse(readFileSync(new URL('../web/data/debtservice/'+name,import.meta.url),'utf8'));
const index=read('index.json'),buckets=files(index).map(read);
const rows=historyRows(index,buckets);

test('all quarters and all seven shares resolve the current edition by ID',()=>{
  assert.ok(rows.length>=147);
  assert.equal(quarter(rows[146].period),'2026 Q3');
  const reversed=structuredClone(buckets);
  reversed[0][0].rows.reverse();
  assert.deepEqual(historyRows(index,reversed),rows);
  const stale={...reversed[0][0],rows:[],hash:'a'.repeat(64)};
  reversed[0].push(stale);
  assert.deepEqual(historyRows(index,reversed),rows);
  reversed[0].push(reversed[0][0]);
  assert.throws(()=>historyRows(index,reversed));
});

test('quarter boundaries, missing observations and wrong identifiers fail closed',()=>{
  const missing=structuredClone(index);
  delete missing.latest['1993-04'];
  assert.throws(()=>files(missing));
  const bad=structuredClone(index);
  bad.latest['2000-01'].file='../2000s.json';
  assert.throws(()=>files(bad));
  for(const fields of [{payment_vector:'v1001757403'},{value:123},{income_millions:0},{id:'v1001696814'}]){
    const copy=structuredClone(buckets);
    const row=copy[0].find(e=>e.hash===index.latest[e.period].hash).rows[0];
    Object.assign(row,fields);
    assert.throws(()=>historyRows(index,copy));
  }
});

test('comparison links preserve the exact quarter pair and series',()=>{
  const ref={first:0,last:146,id:'v1001696819'};
  const urls=links(rows,ref);
  assert.deepEqual(selection(rows,urls.page),ref);
  assert.equal(urls.archive,'../?drawer=debtservice&id=v1001696819&from=1990-01&to=2026-07#explore');
  assert.deepEqual(selection(rows,'?to=1990-01'),{first:0,last:1,id:'v1001696813'});
  assert.equal(selection(rows,'?id=constructor').id,'v1001696813');
  assert.equal(selection(rows,'?from=2010-04&to=1990-04').first,0);
  assert.equal(movement(14.67,14.45),'22¢ less');
  assert.equal(movement(6.99,7),'1¢ more');
  assert.equal(movement(1.5,2.8),'$1.30 more');
});
