import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {loadArchive,ranked,compare,csv} from '../web/measurement/model.mjs';

const read=async file=>JSON.parse(await readFile(new URL('../web/data/measures/'+file,import.meta.url),'utf8'));

test('measurement archive separates the aggregate from both rankings',async()=>{
  const {years}=await loadArchive(read);
  assert.ok(years.size>=2);
  const devices=ranked(years.get(2025),'devices');
  const rates=ranked(years.get(2025),'value');
  assert.equal(rates.length,8);
  assert.ok(devices.every(r=>r.id!=='other'));
  assert.equal(devices[0].id,'retail-petroleum');
  assert.equal(devices[0].devices,135771);
  assert.equal(years.get(2025).get('other').devices,8597);
  assert.equal(rates[0].value,97);
  const output=csv(years);
  assert.equal(output.trim().split('\r\n').length,1+years.size*9);
  assert.ok(output.includes('No (combined),8597,93'));
});

test('measurement comparison uses percentage points and preserves zero changes',()=>{
  assert.match(compare({value:86},{value:87},2025),/1 percentage point lower/);
  assert.match(compare({value:97},{value:95},2025),/2 percentage points higher/);
  assert.match(compare({value:97},{value:97},2025),/same in 2024/);
  assert.match(compare({value:97},null,2024),/first year/);
});

test('reject wrong sector, rates, edition pointers and unsupported archives',async()=>{
  for(const damage of [
    data=>{data[0].rows[0].value=101},
    data=>{data[0].rows[0].id='other'},
    data=>{data[0].hash='invalid'},
    data=>{data[0].rows[0].devices=0},
    data=>{data[0].source='https://example.org/'}
  ]){
    await assert.rejects(loadArchive(async file=>{
      const data=await read(file);
      if(file==='2020s.json')damage(data);
      return data;
    }));
  }
});
