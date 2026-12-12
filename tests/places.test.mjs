import {test} from 'node:test';
import assert from 'node:assert/strict';
import {matchName,places,overlap,windowFor,rows,csv} from '../web/compare-places/model.mjs';

test('Scottish councils sort under city names and retain aliases',()=>{
  const areas={S12000049:{name:'City of Glasgow',start:'2020-01'},S12000036:{name:'City of Edinburgh',start:'2020-01'}};
  const [e,g]=places({areas},true);
  assert.equal(e.name,'Edinburgh');
  assert.ok(matchName(e,'edinburg'));
  assert.ok(matchName(g,'Glasgow Scotland'));
  assert.ok(matchName(g,'city of glasgow'));
  assert.deepEqual([e,g].map(r=>r.id),['S12000036','S12000049']);
});
test('year ranges preserve gaps, zeros and source values in exports',()=>{
  const areas={CAN:{name:'Canada',start:2017,values:[1,2,0,4,5,null,8,12]},GBR:{name:'United Kingdom',start:2019,values:[10,10,15,16,17,18]}};
  const pair=places({areas},false,true);
  assert.deepEqual(windowFor(overlap(pair),NaN,NaN,1),[2020,2024]);
  const series=rows(pair,2020,2024);
  assert.deepEqual(series[2].amounts,[null,16]);
  assert.deepEqual(series[4].changes,[200,80]);
  assert.match(csv(series,pair,false,'years'),/^"Year","Canada years \(CAN\)"/);
});
