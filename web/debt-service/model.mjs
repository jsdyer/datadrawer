import {latest} from '../model.mjs';

export const feed = 'https://www150.statcan.gc.ca/n1/tbl/csv/11100065-eng.zip';
export const measures = {
  v1001696813:['All debt payments', 'v1001696804', 'Required principal and interest on all household debt.'],
  v1001696814:['Mortgage payments', 'v1001696805', 'Required principal and interest on mortgages.'],
  v1001696815:['Other debt payments', 'v1001696806', 'Required principal and interest on non-mortgage debt.'],
  v1001696816:['All interest', 'v1001696810', 'The interest portion of all debt payments.'],
  v1001696817:['Mortgage interest', 'v1001696811', 'The interest portion of mortgage payments.'],
  v1001696818:['Other debt interest', 'v1001696812', 'Interest on non-mortgage debt, including consumer debt.'],
  v1001696819:['Consumer debt interest', 'v1001757403', 'A subset of interest on non-mortgage debt.']
};
export const quarter=p=>p.slice(0,4)+' Q'+(1+(Number(p.slice(5))-1)/3);
export const dollars=x=>'$'+x.toFixed(2);
const check=condition=>{if(!condition)throw Error('Incomplete debt service archive')};

export function files(index){
  const names=new Set(), periods=Object.keys(index.latest).sort();
  check(periods.length>=147);
  periods.forEach((p,i)=>{
    const entry=index.latest[p];
    check(p===(1990+Math.floor(i/4))+'-'+['01','04','07','10'][i%4]);
    check(entry.file===p.slice(0,3)+'0s.json' && entry.count===7 && /^[a-f0-9]{64}$/.test(entry.hash));
    names.add(entry.file);
  });
  return [...names];
}

// Resolve the exact editions named by the index, even if multiple vintages coexist.
export function historyRows(index,buckets){
  const names=files(index);
  check(names.length===buckets.length);
  const selected=latest(buckets.flat(),index.latest);
  check(selected.length===Object.keys(index.latest).length);
  return selected.map(entry=>{
    check(entry.source===feed && entry.rows.length===7);
    const bucket=buckets[names.indexOf(index.latest[entry.period].file)];
    check(bucket.filter(e=>e.period===entry.period && e.hash===entry.hash).length===1);
    const byID=Object.fromEntries(entry.rows.map(r=>[r.id,r]));
    const income=byID.v1001696813?.income_millions;
    check(Number.isSafeInteger(income) && income>0);
    for(const [id,[,payment]] of Object.entries(measures)){
      const r=byID[id];
      check(r?.payment_vector===payment && Number.isFinite(r.value) && r.value>=0);
      check(r.income_millions===income && Number.isSafeInteger(r.payment_millions) && r.payment_millions>=0);
      check(Math.abs(100*r.payment_millions/income-r.value)<=.005000001);
    }
    const [all,mort,other,interest,im,io,consumer]=Object.keys(measures).map(id=>byID[id].payment_millions);
    check(all===mort+other && interest<=all && im<=mort && io<=other && consumer<=io && Math.abs(interest-im-io)<=4);
    return {period:entry.period, byID, observed:entry.observed};
  });
}

export function selection(rows,query){
  const q=new URLSearchParams(query);
  let first=rows.findIndex(r=>r.period===q.get('from')),last=rows.findIndex(r=>r.period===q.get('to'));
  // A single-point handoff from the very first quarter has no prior reading.
  // Keep that quarter in view and use its immediate successor.
  if(last===0){first=0;last=1}
  if(last<0)last=rows.length-1;
  if(first<0 || first>=last)first=Math.max(0,last-4);
  const id=Object.hasOwn(measures,q.get('id'))?q.get('id'):'v1001696813';
  return {first,last,id};
}

export function links(rows,{first,last,id}){
  const query=new URLSearchParams({id,from:rows[first].period,to:rows[last].period});
  return {page:'?'+query,archive:'../?drawer=debtservice&'+query+'#explore'};
}

export function movement(a,b){
  const cents=Math.round(b*100)-Math.round(a*100);
  if(!cents)return 'The same share';
  const change=Math.abs(cents);
  return (change<100?change+'¢':dollars(change/100))+(cents<0?' less':' more');
}
