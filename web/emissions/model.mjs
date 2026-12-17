import {latest,csv} from '../model.mjs';

const keys=['canada','agriculture','buildings','electricity','industry','oil','transport','waste'];
function check(condition){
  if(!condition)throw Error('Inconsistent greenhouse gas inventory');
}
export function inventory(about,index,buckets){
  check(about.id==='caemissions'&&about.unit==='Mt CO₂e'&&index.checked);
  const entries=buckets.flat(), chosen=latest(entries,index.latest);
  check(chosen.length===Object.keys(index.latest).length&&chosen.length>=about.minimum_periods);
  const report=chosen.at(-1).revision, years=[], labels=new Map(), byYear=new Map(), editions=new Map();
  check(/^\d{4}$/.test(report)&&chosen.length===Number(report)-1991);
  for(const {period,revision} of entries){
    if(!editions.has(period))editions.set(period,new Set());
    editions.get(period).add(revision);
  }
  for(const [i,entry] of chosen.entries()){
    const {period,rows,revision}=entry, year=1990+i;
    const ref=index.latest[period];
    check(period===year+'-01'&&ref.count===keys.length&&rows.length===keys.length&&revision===report&&ref.revision===report);
    const values=new Map();
    for(const {id,name,value} of rows){
      check(keys.includes(id)&&!values.has(id)&&name&&(!labels.has(id)||labels.get(id)===name));
      check(Number.isSafeInteger(value*10)&&value>=0&&(id!=='canada'||Number.isInteger(value)));
      values.set(id,value*10);
      labels.set(id,name);
    }
    // All aggregation uses tenths of a megatonne. The overall figure is rounded to whole Mt.
    const sum=keys.slice(1).reduce((n,k)=>n+values.get(k),0);
    check(Math.abs(sum-values.get('canada'))<=8);
    byYear.set(year,values); years.push(year);
  }
  const source=chosen.at(-1).source;
  check(source==='https://www.canada.ca/content/dam/eccc/documents/csv/cesindicators/ghg-emissions/'+report+'/ghg-emissions-sector-en.csv');
  const national=source.replace('-sector-en.csv','-national-en.csv');
  check(chosen.at(-1).rows.find(r=>r.id==='canada').detail.endsWith(national));
  const reports=year=>editions.get(year+'-01')?.size||0;
  const series=(year,id)=>byYear.get(year)?.get(id);
  return {years,report,reports,series,labels,source,national};
}

export function compare(db,from,to,id){
  check(db.years.includes(from)&&db.years.includes(to)&&from<to&&db.labels.has(id));
  const item=k=>{
    const first=db.series(from,k), last=db.series(to,k);
    return {id:k,name:k==='canada'?'Canada':db.labels.get(k),first,last,change:last-first,
      percent:first?100*(last-first)/first:null};
  };
  const items=keys.slice(1).map(item).sort((a,b)=>a.change-b.change||a.name.localeCompare(b.name,'en-CA'));
  const points=db.years.filter(y=>y>=from&&y<=to).map(year=>({year,value:db.series(year,id)}));
  const peak=points.reduce((a,b)=>b.value>a.value?b:a);
  const low=points.reduce((a,b)=>b.value<a.value?b:a);
  const total=item('canada'), sectorChange=items.reduce((n,r)=>n+r.change,0);
  return {focus:item(id),total,items,points,peak,low,sectorChange};
}

export function revision(db,year,id){
  if(db.reports(year)<2||!db.labels.has(id))return;
  return '../revisions/?'+new URLSearchParams({drawer:'caemissions',period:year+'-01',id});
}
export function download(db,from,to){
  return csv([['emissions_year','inventory_report','series_id','series','Mt_CO2e','source_csv'],
    ...db.years.filter(y=>y>=from&&y<=to).flatMap(y=>keys.map(k=>[
      y,db.report,k,db.labels.get(k),db.series(y,k)/10,k==='canada'?db.national:db.source
    ]))]);
}
