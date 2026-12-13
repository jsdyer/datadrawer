import test from "node:test";
import assert from "node:assert/strict";
import {compare, finding, value, toCSV, displayTime} from "../web/world/compare.mjs";
test("Fisheries show annual indices and export model years",()=>{
 const sample={places:{a:{"2015-01":[100,133,"tonnes",null],"2016-01":[95,126.35,"tonnes",null]},b:{"2015-01":[100,150,"tonnes",2024]}}};
 const report=compare(sample,"fisheries","a","b","all");
 assert.equal(report.rows.length,1);
 assert.equal(displayTime(report.rows[0].m,"fisheries"),"2015");
 assert.match(toCSV(report.rows,"fisheries","a","b"),/index_points.*assessment_year/);
 assert.match(finding(report,"fisheries",["a","b"]),/matched its 2015 weight/);
 assert.equal(value(133,"fisheries"),"133.00");
});
test("Crude rates retain monthly volumes and day counts",()=>{
 const rows=[{m:"2024-02",x:[112,112,"m³/day",true,3248,29],y:[100,7,"Sm³/day",false,203,29],delta:12}];
 assert.match(toCSV(rows,"oil","a","b"),/3248,29,7,Sm³\/day,false,203,29/);
 assert.match(finding({rows},"oil",["a","b"]),/above its 2016 daily average/);
});
test("Sales export each market separately and label provisional data",()=>{
 const rows=[{m:"2025-01",x:[90,9,10,true],y:[70,7,10,true],delta:20}];
 assert.match(finding({rows},"sales",["a","b"]),/provisional/);
 assert.match(toCSV(rows,"sales","a","b"),/9,10,true,7,10,true/);
});
