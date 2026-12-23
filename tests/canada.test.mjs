import test from 'node:test';
import assert from 'node:assert/strict';
import {compare,amount,toCSV,displayTime} from '../web/world/compare.mjs';

test('Banknote CSV keeps Canadian amounts and omits Japanese inputs even for cached rows',()=>{
  const data={places:{'CA-25':{'2018-01':[0.00005,1,2e6,'CAD','K1F']},
    'JP-2000':{'2018-01':[30,300,1000,'JPY','MACCV201D5']},
    'JP-1000':{'2018-01':[15,null,null,'JPY','MACCV2@03']}}};
  for (const [a,b] of [['CA-25','JP-2000'],['JP-2000','CA-25'],['JP-2000','JP-1000']]) {
    const {rows}=compare(data,'banknotes',a,b,'all');
    assert.equal(displayTime(rows[0].m,'banknotes'),'2018');
    const file=toCSV(rows,'banknotes',a,b,['Bank of Japan']);
    const [header,record]=file.trim().split('\r\n');
    assert.equal(header.split(',').length,record.split(',').length);
    assert.match(header,/percentage_points/);
    assert.doesNotMatch(header,/JP-\d+_(denomination_value|total_notes_value)/);
    assert.doesNotMatch(record,/,300,1000,|null/);
    assert.match(record,/JPY,MACCV201D5/);
    if ([a,b].includes('CA-25')) {
      assert.notEqual(amount(data.places['CA-25']['2018-01'][0],'banknotes'),'0.00');
      assert.match(record,/1,2000000,CAD,K1F/);
    }
  }
});
test('Fiscal year labels, credit and costs stay paired when export order changes',()=>{
  const rows=[{m:'2019-01',x:[25,1,4,'ZAR','30 Jun 2019',false,'sum of expense lines','2026-12-08'],y:[50,1,2,'CAD','nearest 31 Dec 2019',false,'reported',null],delta:-25}];
  const file=toCSV(rows,'municipal','ZA-CPT','CA-5915022');
  assert.match(file,/ZA-CPT_treasury_publication/);
  assert.match(file,/2019,25,50,-25,1,4,ZAR,30 Jun 2019,false,sum of expense lines,2026-12-08,1,2,CAD/);
});
