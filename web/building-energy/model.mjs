// Pair annual editions by period, type and property ID. Never use row order.
export const groups = {
  library:'Libraries', school:'K–12 schools', fire:'Fire stations', arena:'Indoor arenas',
  ice:'Ice and curling rinks', museum:'Museums', arts:'Performing arts venues',
  hospital:'General hospitals', college:'Colleges and universities', police:'Police stations',
  office:'Offices', fitness:'Fitness centres'
};

function check(ok){
  if(!ok) throw Error('The property history and comparison group do not agree.');
}
function middle(values){
  values.sort((a,b)=>a-b);
  const n=values.length;
  return (values[Math.floor((n-1)/2)]+values[Math.floor(n/2)])/2;
}

export function checkedEditions(index, editions){
  const years = Object.keys(index.latest).sort();
  check(years.join() === '2021-01,2022-01,2023-01,2024-01,2025-01');
  return years.map(period=>{
    const ref=index.latest[period];
    const matches=editions.filter(e=>e.period===period && e.hash===ref.hash);
    check(matches.length===1 && ref.file==='2020s.json');
    const {rows}=matches[0];
    check(rows.length===ref.count && rows.length===(period==='2021-01'?11:12));
    const records=new Map(rows.map(row=>[row.id,row]));
    check(records.size===rows.length && rows.every(row=>Object.hasOwn(groups,row.id)));
    return {year:period.slice(0,4),records};
  });
}

export function properties(energy,ghg){
  const sites=new Map();
  for(const {year,records} of energy){
    const emissions=ghg.find(entry=>entry.year===year).records;
    for(const [type,row] of records){
      const other=emissions.get(type);
      const month=type==='school'?'08':'12';
      check(other && row.end===year+'-'+month && row.end===other.end && row.memberHash===other.memberHash);
      check(row.source===other.source && row.source.startsWith('https://data.ontario.ca/dataset/'));
      const eligible=row.members.filter(item=>item[9]);
      check(row.count===other.count && row.count===eligible.length && row.count>=10);
      for(const [field,median] of [[6,row.value],[8,other.value]]){
        check(Number.isFinite(median) && Math.abs(middle(eligible.map(item=>item[field]))-median)<1e-8);
      }
      for(const [key,name,city,pid,area,used,eui,tonnes,rate,inGroup] of row.members){
        const site=sites.get(key) || {key,name,city,type,inGroup,points:[]};
        check(site.type===type && site.name===name && site.city===city && site.inGroup===inGroup);
        check(!site.points.some(p=>p.year===year) && Number.isInteger(pid) && area>=100);
        const readings=[used,eui,tonnes,rate];
        check(readings.every(Number.isFinite) || (!inGroup && readings.every(x=>x===null)));
        site.points.push({year,end:row.end+'-31',pid,area,used,eui,tonnes,rate,count:row.count,
                          energyMedian:row.value,ghgMedian:other.value,source:row.source});
        sites.set(key,site);
      }
    }
  }
  for(const site of sites.values()){
    check(site.points.length===(site.type==='school'?4:5));
    check(site.inGroup===site.points.every(p=>p.eui!==null));
  }
  return sites;
}

// The denominator belongs to the original workbook. The following August's
// school reports are stored in the next calendar-year edition.
export function coverage(energy){
  const totals=energy.map(({year,records})=>{
    const {rawCount,exclusions}=records.get('library');
    const out=['outOfScope','differentCalendar','multi','small'];
    const held=['identity','ambiguous','range','energyDiscrepancy','ghgDiscrepancy','unavailable'];
    check(Object.keys(exclusions).every(key=>out.includes(key)||held.includes(key)));
    const sum=keys=>keys.reduce((n,key)=>n+(exclusions[key]||0),0);
    const scope=sum(out),review=sum(held);
    let matched=energy.find(e=>Number(e.year)===Number(year)+1)?.records.get('school').count||0;
    for(const [type,row] of records) if(type!=='school') matched+=row.count;
    const unmatched=rawCount-scope-review-matched;
    check([scope,review,unmatched,matched].every(n=>Number.isInteger(n)&&n>=0));
    return [year,rawCount,scope,review,unmatched,matched];
  });
  check(totals.reduce((n,row)=>n+row[1],0)===72169);
  return totals;
}

export function branchLink(key,year){
  if(!/^tpl-[A-Z]{2}$/.test(key)) return '';
  return 'https://coolcode.ca/libraryworkbench/toronto-branches/?'+new URLSearchParams({branch:key.slice(4),year});
}

function cell(value){
  if(value===null) return '';
  if(typeof value!=='string') return String(value);
  const text=/^\s*[=+@-]/.test(value)?"'"+value:value;
  return '"'+text.replaceAll('"','""')+'"';
}
export function csv(site){
  const header='property_name,city,group,year_ending,portfolio_manager_id,area_m2,energy_gj,energy_gj_per_m2,group_median_gj_per_m2,emissions_tonnes_co2e,emissions_kg_co2e_per_m2,group_median_kg_co2e_per_m2,group_size,in_group,source';
  const rows=site.points.map(p=>[site.name,site.city,groups[site.type],p.end,p.pid,p.area,p.used,p.eui,
    p.energyMedian,p.tonnes,p.rate,p.ghgMedian,p.count,site.inGroup,p.source].map(cell).join(','));
  return [header,...rows,''].join('\r\n');
}
