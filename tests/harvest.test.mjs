import {test} from 'node:test';
import assert from 'node:assert/strict';
import {harvestPlaces, harvestPair} from '../web/compare-places/harvest.mjs';
import {overlap, rows} from '../web/compare-places/model.mjs';

const file={
  '1':[[2010,10,2,'A','A'],[2011,0,2],[2012,40,0],[2014,60,6,'I','A']],
  '2':[[2010,1,1],[2014,10,5]],
  '3':[[2011,null,6],[2012,40,2]],
  '4':[[1908,1,1],[1909,1,10]]
};
const meta={places:{1:['First',false],2:['Second',false],3:['Third',false],4:['Earlier',false]},flags:{A:'Official',I:'Imputed'}};
test('Harvest comparisons preserve gaps, reported zeros, flags and the two source-specific codes',()=>{
  const list=harvestPlaces(meta,file,'yield',{2:'Alias'});
  const a=list.find(p=>p.id==='1'),b=list.find(p=>p.id==='2');
  assert.deepEqual(a.values,[5,0,null,null,10]);
  assert.deepEqual(a.notes,['Official','','','','Imputed, Official']);
  assert.equal(b.alias,'Second');
  assert.equal(b.name,'Alias');
  assert.deepEqual(overlap([a,b]),{starts:[2010],ends:[2014]});
  assert.deepEqual(rows([a,b],2010,2014).at(-1).changes,[100,100]);
  assert.equal(harvestPlaces(meta,file,'production').find(p=>p.id==='1').values[2],40);
  assert.equal(harvestPlaces(meta,file,'area').find(p=>p.id==='3').values[0],6);
});
test('No cross-era fallback, duplicated places or pairs with only one shared year',()=>{
  const list=harvestPlaces(meta,file,'yield');
  assert.deepEqual(harvestPair(list,['2','1']),['2','1']);
  assert.deepEqual(harvestPair(list,['4','2']),['2','1']);
  assert.deepEqual(harvestPair(list.filter(p=>p.id!=='1'),[]),[]);
});
