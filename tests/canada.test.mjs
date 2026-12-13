import test from 'node:test';
import assert from 'node:assert/strict';
import {compare,amount,toCSV,displayTime} from '../web/world/compare.mjs';

test('Banknote values keep their own currency, denominator and small shares',()=>{
  const data={places:{a:{'2018-01':[0.00005,1,2e6,'CAD','K1F']},b:{'2018-01':[30,3,10,'JPY','MACCV201D5']}}};
  const {rows}=compare(data,'banknotes','a','b','all');
  assert.equal(displayTime(rows[0].m,'banknotes'),'2018');
  assert.notEqual(amount(rows[0].x[0],'banknotes'),'0.00');
  const file=toCSV(rows,'banknotes','a','b');
  assert.match(file,/percentage_points/);
  assert.match(file,/1,2000000,CAD,K1F,3,10,JPY,MACCV201D5/);
});
test('Fiscal year labels, credit and costs stay paired when export order changes',()=>{
  const rows=[{m:'2019-01',x:[25,1,4,'ZAR','30 Jun 2019',false,'sum of expense lines','2026-12-08'],y:[50,1,2,'CAD','nearest 31 Dec 2019',false,'reported',null],delta:-25}];
  const file=toCSV(rows,'municipal','ZA-CPT','CA-5915022');
  assert.match(file,/ZA-CPT_treasury_publication/);
  assert.match(file,/2019,25,50,-25,1,4,ZAR,30 Jun 2019,false,sum of expense lines,2026-12-08,1,2,CAD/);
});
