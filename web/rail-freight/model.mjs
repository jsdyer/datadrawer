export const areas=['Canada','Eastern division','Western division'];
export const monthNames='January February March April May June July August September October November December'.split(' ');
export const label=ym=>monthNames[Number(ym.slice(5))-1]+' '+ym.slice(0,4);
export const full=n=>n==null?'—':n.toLocaleString('en-CA');
export const unitName=unit=>unit==='tonnes'?'tonnes':'rail cars';
export function category(id){
  if(id>=3&&id<=66)return 'Non-intermodal freight';
  if([67,68,73].includes(id))return 'Intermodal traffic';
  if([69,70,71,74,75].includes(id))return 'Receipts from US connections';
  return id===72?'Receipts from Canadian connections':'Totals';
}
const offset=s=>Number(s.slice(0,4))*12+Number(s.slice(5));
export function validate(d){
  const invalid=()=>{throw new Error('Unexpected railway archive')};
  if(!Array.isArray(d.dates)||d.dates.length<333||d.dates[0]!=='1999-01'||Object.keys(d.series).length!==75)invalid();
  d.dates.forEach((p,i)=>{
    if(!/^\d{4}-(0[1-9]|1[012])$/.test(p)||offset(p)-offset(d.dates[0])!==i)invalid();
  });
  for(let i=1;i<=75;i++){
    const item=d.series[i];
    if(!item?.name||Boolean(item.cars)!==(i>=2&&i<=65))invalid();
    for(const key of item.cars?['cars','tonnes']:['tonnes']){
      if(item[key].length!==d.dates.length)invalid();
      for(const v of item[key]){
        if(v.length!==3||!v.every(x=>x===null||(Number.isSafeInteger(x)&&x>=0))||
           (!v.includes(null)&&v[0]!==v[1]+v[2]))invalid();
      }
    }
  }
  return d;
}
export function trend(d,id,unit,year){
  const seq=d.series[id][unit];
  const rows=[];
  for(let j=0;j<12;j++){
    const date=String(year)+'-'+String(j+1).padStart(2,'0');
    const n=d.dates.indexOf(date);
    if(n<0)break;
    rows.push({date,total:seq[n][0],prior:seq[n-12]?.[0]??null});
  }
  const valid=rows.filter(r=>r.total!=null);
  const top=valid.length?Math.max(...valid.map(r=>r.total)):null;
  return {rows,full:valid.length===12,top,peaks:valid.filter(r=>r.total===top).map(r=>r.date),
    scale:Math.max(0,...rows.flatMap(r=>[r.total||0,r.prior||0]))};
}
export function change(value,prior){
  if(value==null||prior==null)return 'A comparison with the same month a year earlier is unavailable.';
  if(value===prior)return 'Unchanged from the same month a year earlier.';
  const pct=prior===0?'':' ('+(Math.abs(value-prior)/prior*100).toLocaleString('en-CA',{maximumFractionDigits:1})+'%)';
  return full(Math.abs(value-prior))+(value>prior?' more':' fewer')+pct+' than in the same month a year earlier.';
}
export function cropLink(id,date){
  const crop={3:'Wheat',7:'Canola'}[id];
  if(!crop)return null;
  const start=Number(date.slice(0,4))-(Number(date.slice(5))<8?1:0);
  const year=start+'-'+(start+1);
  const supported=start>=2006&&start<=2024;
  const params=new URLSearchParams({crop});
  if(supported)params.set('year',year);
  return {year,crop,supported,href:'https://coolcode.ca/prairiegrain/?'+params};
}
export function seriesLink(id,date){
  const code=String(id).padStart(2,'0');
  return '../?'+new URLSearchParams({drawer:'railfreight',id:'ea'+code,compare:'we'+code,from:'1999-01',to:date})+'#explore';
}
export function toCSV(data,id,unit){
  const q=s=>'"'+String(s).replaceAll('"','""')+'"';
  const item=data.series[id];
  const rows=data.dates.map((date,n)=>[date,q(item.name),unitName(unit),...item[unit][n].map(x=>x??''),'23-10-0216'].join(','));
  return ['Month,Component,Measure,Canada,Eastern division,Western division,Statistics Canada table',...rows].join('\r\n')+'\r\n';
}
