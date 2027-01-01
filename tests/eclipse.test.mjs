import {test} from 'node:test';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {compare, readCSV, selection,clock} from '../web/new-charts/eclipse/model.mjs';

const csv=readFileSync(new URL('../web/new-charts/eclipse/april.csv',import.meta.url),'utf8');
const data=readCSV(csv);

test('eclipse hour and the other Monday means use separate series', ()=>{
  const solar=compare(data,selection(''));
  assert.deepEqual(solar.profile.slice(14,17),[243,80,231]);
  assert.equal(solar.reference[15],349.75);
  assert.equal(solar.demandChange,944);
  const demand=compare(data,selection('?view=demand&hour=16'));
  assert.deepEqual(demand.profile.slice(14,17),[14986,15930,15219]);
  assert.equal(demand.demandChange,-711);
  assert.equal(demand.solarChange,151);
  const other=compare(data,selection('?day=15'));
  assert.equal(other.reference[15],(80+383+419+255)/4);
});

test('exactly one Monday rebounds, and midnight has no prior row',()=>{
  const pairs=compare(data,selection('?view=mondays')).pairs;
  assert.deepEqual(pairs.map(p=>[p.day,p.start,p.end]),[
    [1,383,303],[8,80,231],[15,342,303],[22,419,358],[29,255,183]
  ]);
  assert.equal(compare(data,selection('?hour=0')).demandChange,null);
  assert.equal(compare(data,selection('?hour=23')).first,22);
  assert.deepEqual(selection('?hour=24&day=31&view=unknown'),selection(''));
  assert.equal(clock(24),'12 am');
});

test('reject missing, duplicate, misaligned and invalid rows',()=>{
  const first=csv.split('\n')[1]+'\n';
  for(const damaged of [csv.replace(first,''),csv+first,csv.replace('2024-03-31','2024-04-01'),
    csv.replace(',80,15930',',-80,15930')]) assert.throws(()=>readCSV(damaged));
});
