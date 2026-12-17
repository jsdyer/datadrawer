import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {branchLink, checkedEditions, coverage, csv, properties} from '../web/building-energy/model.mjs';

function source(name){
  const read=file=>JSON.parse(readFileSync(new URL('../web/data/'+name+'/'+file+'.json',import.meta.url),'utf8'));
  return checkedEditions(read('index'),read('2020s').reverse());
}
const energy=source('onbuildingenergy'),ghg=source('onbuildingghg');
const sites=properties(energy,ghg);
test('matched cohorts, annual IDs, nulls, source and branch handoff',()=>{
  assert.equal(sites.size,3667);
  const albion=sites.get('tpl-AB');
  assert.deepEqual(albion.points.map(p=>p.pid),[28033140,35000294,35000294,35000294,95830928]);
  assert.equal(albion.points.at(-1).eui,1.14);
  assert.equal(albion.points.at(-1).energyMedian,0.86);
  assert.equal(branchLink('tpl-AB','2025'),'https://coolcode.ca/libraryworkbench/toronto-branches/?branch=AB&year=2025');
  const school=[...sites.values()].find(s=>s.type==='school');
  assert.equal(branchLink(school.key,'2025'),'');
  assert.equal(school.points[0].end,'2022-08-31');
  assert.match(school.points.at(-1).source,/2024_final_data_set\.xlsx$/);
  const central=sites.get('tpl-CL');
  assert.equal(central.points[3].rate,null);
  assert.match(csv(central),/2024-12-31",35000350,15609.8,,,0.78,,,24.13,179,false/);
  assert.match(csv({...central,name:'=SUM(1,2)'}),/"'=SUM\(1,2\)"/);
});
test('refuse mixed archives, altered property identities and incorrect medians',()=>{
  for(const patch of [{memberHash:'changed'}, {count:2}, {value:999}, {end:'2021-08'}]){
    const copy=structuredClone(ghg);
    Object.assign(copy[0].records.get('library'),patch);
    assert.throws(()=>properties(energy,copy));
  }
  const changed=structuredClone(energy);
  changed[0].records.get('library').members[0][1]='Another building';
  assert.throws(()=>properties(changed,ghg));
});

test('source workbook reconciliation counts August schools in the previous file',()=>{
  const totals=coverage(energy);
  assert.deepEqual(totals[3],['2024',16717,8255,2187,2611,3664]);
  assert.deepEqual(totals[4],['2025',12180,8298,270,2223,1389]);
  const changed=structuredClone(energy);
  changed[4].records.get('library').exclusions.unexpected=9;
  assert.throws(()=>coverage(changed));
});
