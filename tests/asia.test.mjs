import test from 'node:test';
import assert from 'node:assert/strict';
import {overlap,rows,csv} from '../web/compare-places/model.mjs';
import {compare,toCSV,displayTime} from '../web/world/compare.mjs';

test('changes in points preserve deflation, missing observations and zero',()=>{
  const pair=[{id:'CAN',name:'Canada',start:2020,values:[0,null,3]},{id:'b',name:'B',start:2020,values:[-2,2,1]}];
  assert.deepEqual(overlap(pair,true),{starts:[2020],ends:[2022]});
  const series=rows(pair,2020,2022,true);
  assert.deepEqual(series[1].changes,[null,4]);
  assert.deepEqual(series[2].changes,[3,3]);
  assert.match(csv(series,pair,false,'%',true,'World Bank'),/percentage points/);
});
test('mining uses common years and keeps source quantities and units',()=>{
  const data={places:{ca:{'2020-01':[100,30,'kg',false],'2021-01':[120,36,'kg',true]},cd:{'2020-01':[99,134,'kg',false]}}};
  const {rows}=compare(data,'mines','ca','cd','all');
  assert.equal(rows.length,1);
  assert.equal(displayTime(rows[0].m,'mines'),'2020');
  assert.match(toCSV(rows,'mines','ca','cd'),/30,kg,false,134,kg,false/);
  assert.match(toCSV([{m:'2026-01',x:[1,1,100],y:[3,3,100],delta:-2}],'cars','e','h'),/1,3,100/);
});
