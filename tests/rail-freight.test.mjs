import {test} from 'node:test';
import assert from 'node:assert/strict';
import {category,change,cropLink,seriesLink,toCSV,trend,validate} from '../web/rail-freight/model.mjs';

test('Western crop years turn over in August. Do not pass an unavailable year',()=>{
  assert.match(cropLink('3','2024-07').href,/crop=Wheat&year=2023-2024/);
  assert.match(cropLink('7','2024-08').href,/crop=Canola&year=2024-2025/);
  assert.equal(cropLink('3','2025-08').supported,false);
  assert.ok(!cropLink('3','1999-11').href.includes('year='));
  assert.equal(cropLink('28','2014-03'),null);
  assert.match(seriesLink('3','2025-01'),/id=ea03&compare=we03.*to=2025-01/);
});
test('seasonal peaks keep ties and show incomplete years without filling blanks',()=>{
  const data={dates:Array.from({length:14},(_,i)=>new Date(Date.UTC(2020,i,1)).toISOString().slice(0,7)),
    series:{3:{name:'Wheat',tonnes:[0,1,2,3,4,9,6,7,9,8,4,2,null,0].map(x=>[x,0,x])}}};
  const y=trend(data,3,'tonnes',2020),z=trend(data,3,'tonnes',2021);
  assert.deepEqual(y.peaks,['2020-06','2020-09']);
  assert.equal(y.full,true);
  assert.equal(z.full,false);
  assert.equal(z.rows[0].total,null);
  assert.equal(z.rows[0].prior,0);
  assert.equal(z.top,0);
  assert.match(toCSV(data,3,'tonnes'),/2021-01,"Wheat",tonnes,,0,,23-10-0216/);
  assert.ok(!change(24,0).includes('%'));
  assert.match(change(1,null),/unavailable/);
  assert.notEqual(category(3),category(2));
});
test('equal-length data with a repeated month or swapped totals is refused',()=>{
  const dates=Array.from({length:333},(_,i)=>new Date(Date.UTC(1999,i,1)).toISOString().slice(0,7));
  const series={};
  for(let i=1;i<=75;i++){
    series[i]={name:'Sample',tonnes:dates.map(()=>[5,2,3])};
    if(i>=2&&i<=65)series[i].cars=dates.map(()=>[0,0,0]);
  }
  validate({dates,series});
  const broken=dates.slice();broken[10]=broken[9];
  assert.throws(()=>validate({dates:broken,series}));
  series[56].tonnes[120][2]=4;
  assert.throws(()=>validate({dates,series}));
});
