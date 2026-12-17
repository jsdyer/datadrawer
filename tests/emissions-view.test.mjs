import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {inventory,compare,revision,download} from '../web/emissions/model.mjs';

const read=name=>JSON.parse(readFileSync(new URL('../web/data/caemissions/'+name,import.meta.url)));
const about=read('about.json'), index=read('index.json');
const files=[...new Set(Object.values(index.latest).map(r=>r.file))];
const captures=files.map(read), db=inventory(about,index,captures);

test('one consistent report for all years, sectors in tenths and a separately rounded total',()=>{
  const result=compare(db,2005,2024,'electricity');
  assert.equal(result.items.length,7);
  assert.equal(result.points.length,20);
  assert.equal(db.years.at(-1),Number(db.report)-2);
  assert.ok(Math.abs(result.sectorChange-result.total.change)<=16);
  if(db.report==='2026'){
    assert.equal(result.total.change,-780);
    assert.equal(result.sectorChange,-782);
    assert.equal(result.focus.change,-663);
    assert.equal(result.items[0].id,'electricity');
    assert.equal(result.items.at(-1).id,'oil');
  }
  assert.throws(()=>compare(db,2020,2020,'electricity'));
  assert.throws(()=>compare(db,2020,2024,'other'));
});

test('revision links use the same measured year and sector, and require multiple editions',()=>{
  assert.ok(db.reports(2020)>=5);
  assert.equal(revision(db,2020,'oil'),'../revisions/?drawer=caemissions&period=2020-01&id=oil');
  assert.equal(revision(db,db.years.at(-1),'canada'),undefined);
  assert.equal(revision(db,2020,'invalid'),undefined);
});

test('reject stale entries, mixed inventories, duplicate labels and implausible rounding',()=>{
  const period='2020-01';
  for(const tamper of [
    e=>{e.revision='2020'},
    e=>{e.hash='missing'},
    e=>{e.rows[1].id=e.rows[0].id},
    e=>{e.rows[1].name='Renamed'},
    e=>{e.rows[1].value+=1.9},
    e=>{e.rows[2].value=null}
  ]){
    const entries=structuredClone(captures).flat();
    const record=entries.find(e=>e.period===period&&e.hash===index.latest[period].hash);
    tamper(record);
    assert.throws(()=>inventory(about,index,[entries]));
  }
});

test('download includes one report and links to the appropriate publisher table',()=>{
  const csv=download(db,2019,2020);
  assert.match(csv,/national-en.csv/);
  assert.match(csv,/sector-en.csv/);
  assert.equal(csv.trim().split('\n').length,17);
  assert.ok(csv.trim().split('\n').slice(1).every(line=>line.split(',')[1]==='"'+db.report+'"'));
});
