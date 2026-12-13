import test from 'node:test';
import assert from 'node:assert/strict';
import {spring,votes,waves,beach,wells} from '../web/new-charts/pair-model.mjs';

test('only same-region shared years appear',()=>{
  const doc=[[2000,'i','ON','Ontario','Ice',71,5],[2002,'i','ON','Ontario','Ice',72,7],
    [2002,'p','ON','Ontario','Peeper',76,9],[2003,'p','ON','Ontario','Peeper',56,9],
    [2000,'p','BC','British Columbia','Peeper',60,9]];
  const {rows}=spring(doc,{a:'i',b:'p'});
  assert.deepEqual(rows.map(r=>[r.label,r.a,r.b]),[['2002',72,76]]);
});
test('zero net seats does not erase gains and losses',()=>{
  const doc={rows:[{id:1,province:'ON',first:'A',winner:'B'},{id:2,province:'ON',first:'B',winner:'A'}]};
  const {rows}=votes(doc,{party:'A'});
  assert.match(rows[0].note,/1 new leads and 1 former leads/);
  doc.rows[1].id=1;
  assert.throws(()=>votes(doc));
});
test('buoy readings align to valid time with a ten-minute tolerance',()=>{
  const p={prediction:1.2, measured:1.5, observed:'2020-01-02T00:10Z',valid:'2020-01-02T00:00Z'};
  const doc={model:'ECMWF WAM',stations:{A:'Alpha'},runs:[{run:'2020-01-01T00:00Z',stations:{A:{leads:{24:p}}}}]};
  assert.equal(waves(doc).rows.length,1);
  p.observed='2020-01-02T00:11Z';
  assert.throws(()=>waves(doc));
});
test('exclude incomplete and intermediate precipitation totals',()=>{
  const doc={columns:['date','medianCFU','numericSamples','omittedSamples','mm1DayBefore','mm2DaysBefore','mm3DaysBefore'],
    stations:{Toronto:{name:'A'}},beaches:{x:{name:'X',city:'Toronto',series:{test:[
    ['2020-06-01',2,1,0,0,0,0],['2020-06-02',70,1,0,0,null,0],
    ['2020-06-03',80,1,0,1,2,0],['2020-06-04',7,1,0,2,3,0]]}}}};
  assert.deepEqual(beach(doc).rows.map(r=>[r.a,r.b]),[[2,7]]);
});
test('a layer boundary is in exactly one interval',()=>{
  const doc=[{place:'Example',province:'BC',id:'123',layers:[[0,1250,'sand'],[1250,1300,'clay']]}];
  const {rows}=wells(doc,{depth:'381'});
  assert.equal(rows.length,1);
  assert.match(rows[0].note,/clay/);
});
