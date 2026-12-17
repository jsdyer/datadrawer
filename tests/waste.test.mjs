import {readFileSync} from 'node:fs';
import test from 'node:test';
import assert from 'node:assert/strict';
import {drawers, all, comparison, depot, edition, flags, prepare, regionsFor, shift, tableCSV} from '../web/waste/model.mjs';

function records(key){
  const read=name=>JSON.parse(readFileSync(new URL('../web/data/'+key+'/'+name,import.meta.url)));
  const index=read('index.json');
  const files=[...new Set(Object.values(index.latest).map(e=>e.file))];
  return edition(read('about.json'),index,files.map(read));
}
const db=prepare(drawers.flatMap(records));
const canada='11124';

test('the four sets of survey years align only where published',()=>{
  assert.equal(db.places.size,12);
  assert.equal(db.rows.filter(r=>r.year<=2024).length,5207);
  assert.equal(db.disposal(2023,canada),undefined);
  assert.ok(db.diversion(2023,canada).value>0);
  assert.equal(db.diversion(2024,canada,all,1).status,'..');
  assert.ok(db.diversion(2016,canada,all,1).value>0);
  assert.equal(db.diversion(2016,canada,'Plastics',1),undefined);
  assert.equal(db.diversion(2024,'59','Plastics').id,'v1670642105');
  assert.equal(db.diversion(2002,'24','Mixed metals'),undefined);
  assert.equal(flags(db.diversion(2002,'24','Mixed metals')),'No record');
  assert.equal(db.diversion(2002,'10','Construction, renovation and demolition').value,0);
  assert.ok(db.rows.some(r=>r.value===null&&flags(r).includes('Suppressed')));
});

test('each change uses the actual preceding survey in its own series',()=>{
  const get=y=>db.diversion(y,canada,'Plastics');
  assert.equal(shift(db,2024,get).prior,2023);
  assert.equal(shift(db,2024,y=>db.disposal(y,canada)).prior,2022);
  assert.equal(shift(db,2018,get),undefined);
  assert.equal(shift(db,2024,y=>({...get(y),value:y===2023?null:7})),undefined);
});

test('a disagreement remains visible and missing cells never become zero',()=>{
  assert.equal(comparison([{value:67157},{value:58954},{value:8206}]),3);
  assert.equal(comparison([{value:3},{value:3},{value:null}]),undefined);
  assert.equal(comparison([{value:3},{value:3},{value:0}]),0);
  assert.throws(()=>prepare([db.rows[0],db.rows[0]]));
  assert.throws(()=>prepare([{...db.rows[0],status:'x',value:0}]));
});

test('export is local, quotes geographic names and retains source flags',()=>{
  const csv=tableCSV(db,'6');
  assert.match(csv,/"Yukon, Northwest Territories and Nunavut"/);
  assert.match(csv,/,"Unavailable/);
  assert.match(csv,/https:\/\/www150.statcan.gc.ca\/n1\/tbl\/csv\/38100179-eng.zip/);
  assert.doesNotMatch(csv,/British Columbia/);
  assert.match(depot('24','White goods')[0],/example=quebec-city-appliances/);
  assert.equal(depot('6','Plastics')[0],'https://coolcode.ca/depotfinder/');
});

test('compare the ten provinces and grouped territories without the national total',()=>{
  const places=regionsFor(db,2002,'Mixed metals');
  assert.equal(places.length,11);
  assert.ok(places.every(p=>p.area!=='11124'));
  assert.equal(places.find(p=>p.area==='24').row,undefined);
  assert.equal(places.at(-1).row?.value??null,null);
  assert.match(depot('12','Glass')[0],/nova-scotia-beverage-container-depots/);
});
