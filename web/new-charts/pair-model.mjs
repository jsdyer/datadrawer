// Values within each pair always use the same unit. Rows for different places
// and years never share an observation simply because they are adjacent.
const one = new Intl.NumberFormat('en-CA', { maximumFractionDigits:2 });
export const number = n => one.format(n);
export function median(a) {
  const s = [...a].sort((a,b)=>a-b);
  return (s[Math.floor((s.length-1)/2)] + s[Math.floor(s.length/2)])/2;
}
function uniques(a) { return [...new Set(a)].sort((a,b)=>a.localeCompare(b,'en-CA')); }
const md = v => new Date(Date.UTC(2000,0,v)).toLocaleDateString('en-CA',{day:'numeric',month:'short',timeZone:'UTC'});
export function dateLabel(v) { return v % 1 ? md(Math.floor(v))+'–'+md(Math.ceil(v)) : md(v); }
function seasonalDay(stamp) {
  const date = new Date('2000-'+stamp.slice(5)+'T00:00Z');
  return (date.getTime()-Date.UTC(2000,0,1))/86400000+1;
}
function pair(label,a,b,note) {
  if (!Number.isFinite(a) || !Number.isFinite(b)) throw Error('Missing pair');
  return {label:String(label),a,b,note};
}
function shared(a,b) { return a.some(x=>b.some(y=>y[0]===x[0])); }
function choose(state) {
  const fields=[];
  return {fields, pick(key,title,options,initial) {
    const opts=options.map(x=>Array.isArray(x)?x:[x,x]);
    if (!opts.length) throw Error('No compatible records');
    const value=[state[key],initial,opts[0][0]].find(x=>opts.some(([v])=>v===x));
    fields.push({key,title,options:opts,value});
    return value;
  }};
}
function chronological(rows,first,second) {
  const aEarlier=rows.filter(r=>r.a<r.b).length;
  const bEarlier=rows.filter(r=>r.a>r.b).length;
  return 'Earlier median date in '+rows.length+' shared years. '+first+' came first in '+aEarlier+', '+second+' in '+bEarlier+'. Ties '+(rows.length-aEarlier-bEarlier)+'. Median separation '+number(median(rows.map(r=>Math.abs(r.a-r.b))))+' days.';
}

export function spring(data, state={}) {
  const {fields,pick}=choose(state);
  const groups=new Map(), names=new Map();
  for (const r of data) {
    const [,id,region,name]=r;
    if (!groups.has(region)) groups.set(region,new Map());
    names.set(region,name);
    const group=groups.get(region);
    if (!group.has(id)) group.set(id,[]);
    group.get(id).push(r);
  }
  const choices=new Map();
  for (const [code,group] of groups) {
    const selectable=[...group.keys()].filter(k=>[...group.keys()].some(j=>j!==k && shared(group.get(k),group.get(j))));
    if (selectable.length) choices.set(code,selectable);
  }
  const region=pick('region','Province or territory',[...choices.keys()].map(k=>[k,names.get(k)]).sort((a,b)=>a[1].localeCompare(b[1])),'NS');
  const group=groups.get(region);
  function options(ids) {return ids.map(id=>[id,group.get(id)[0][4]]).sort((a,b)=>a[1].localeCompare(b[1]));}
  const ranked=choices.get(region).sort((a,b)=>group.get(b).length-group.get(a).length);
  const left=pick('a','● First signal',options(ranked),region==='NS'?'NS-bloom-dandelion':ranked[0]);
  const A=group.get(left), years=new Set(A.map(x=>x[0]));
  const peers=ranked.filter(id=>id!==left && shared(A,group.get(id)));
  const count=id=>group.get(id).filter(y=>years.has(y[0])).length;
  peers.sort((i,j)=>count(j)-count(i));
  const right=pick('b','◆ Compare with',options(peers).map(([id,s])=>[id,s+' ('+count(id)+' yr)']),
                   region==='NS' && left!=='NS-frog-spring-peeper'?'NS-frog-spring-peeper':peers[0]);
  const B=group.get(right), matches=new Map(B.map(r=>[r[0],r]));
  const rows=A.filter(r=>matches.has(r[0])).map(([y,,,,,d,n])=>{
    const b=matches.get(y);
    return pair(y,d,b[5],'Distinct site-days · ● '+number(n)+' and ◆ '+number(b[6])+'.');
  });
  return {fields,rows,a:A[0][4],b:B[0][4],format:dateLabel,unit:'days',summary:chronological(rows,A[0][4],B[0][4]),
    title:'Which sign of spring came first?',place:names.get(region),origin:0,archive:'springdates',
    method:'Compare median dates on a shared leap-year calendar. Only choices with shared years and at least five site-days per signal appear. January 2 through August 31 only. A frog date summarizes reports of calls, not the first call. Ice reports can come from different lakes, and volunteer coverage changes.',
    credit:'NatureWatch Canada, University of Ottawa, Canada. PlantWatch 1979–2026, FrogWatch 1999–2026 and IceWatch 1900–2026. Downloaded 13 December 2026. Aggregated for non-profit education.',
    links:[['Compare provinces in Spring Clock','/springclock/'],['NatureWatch data','https://www.naturewatch.ca/download/'],['Data policy','https://www.naturewatch.ca/data-policy/']]};
}
export function camping(data,state={}) {
  const {fields,pick}=choose(state);
  const park=pick('park','Provincial park',uniques(data.map(r=>r[2])),'All parks');
  const site=data.filter(r=>r[2]===park);
  const event=pick('weekend','Weekend',uniques(site.map(r=>r[4])),'Labour Day');
  const dates=site.filter(r=>r[4]===event);
  const group=pick('gear','Equipment',uniques(dates.map(r=>r[3])),'Tents and RVs');
  const rows=dates.filter(r=>r[3]===group).map(([y,,,,,a,b,n,m])=>pair(y,a,b,'Successful bookings · ● '+number(n)+' and ◆ '+number(m)+'.'));
  const link=new URLSearchParams({park,equipment:{'Tents and RVs':'all',Tents:'Tent',RVs:'RV'}[group],name:event});
  return {fields,rows,a:event,b:'Adjacent weekends',format:v=>number(v)+' d',unit:'days',archive:'campdays',
    title:'Do people book long weekends earlier?',place:'Nova Scotia · '+park,
    summary:'Campers booked further ahead for '+event+' in '+rows.filter(r=>r.a>r.b).length+' of '+rows.length+' shared years. Median difference '+signed(median(rows.map(r=>r.a-r.b)))+' days.',
    method:'Days from booking to arrival. The dots show median lead times for Friday and Saturday arrivals. Both neighbouring weekends are pooled. Each of the three weekends needs five successful bookings. This measures booking habits. Unfilled sites and unsuccessful searches are unknown.',
    credit:'Government of Nova Scotia, provincial park reservations. Contains information licensed under the Open Government Licence – Nova Scotia.',
    links:[['Inspect the distributions in Camp Calendar','/campcalendar/weekends/?'+link],['Reservation records','https://data.novascotia.ca/datasets/4zt7-x443'],['Licence','https://support.novascotia.ca/services/open-data-portal-licence']]};
}
export function melt(data,state={}) {
  const {fields,pick}=choose(state);
  const stations=new Map(data.map(r=>[r[1],r[2]]));
  const station=pick('station','Snow station',[...stations],'1A03P');
  const rows=data.filter(r=>r[1]===station).map(([year,,,a,b,sw,flow,flag])=>pair(year,seasonalDay(a),seasonalDay(b),
    number(sw)+' mm of snow water · '+number(flow)+' m³/s at Hope'+(flag?' · discharge qualifier '+flag:'')+'.'));
  return {fields,rows,a:'Snow water peak',b:'River flow peak',format:dateLabel,unit:'days',archive:'fraserpeaks',
    title:'How far apart were the two peaks?',place:stations.get(station)+' and the Fraser at Hope',
    summary:'The river peaked later in '+rows.filter(r=>r.b>r.a).length+' of '+rows.length+' shared years. Median separation '+number(median(rows.map(r=>Math.abs(r.b-r.a))))+' days.',
    method:'First date of the highest snow water equivalent and the highest daily mean discharge, March through July. All 153 days must be present at both stations. A gap is calendar time between peaks. One station cannot represent all the snow in a watershed or measure water travel time.',
    credit:'BC Snow Survey and Environment and Climate Change Canada, Water Survey of Canada 08MF005. Contains information licensed under the Open Government Licences – British Columbia and Canada.',
    links:[['Explore the seasons in Snow Courses','/snowcourses/?view=river&station='+encodeURIComponent(station)],['BC snow records','https://github.com/bcgov/bcsnowdata'],['Daily discharge','https://api.weather.gc.ca/collections/hydrometric-daily-mean'],['Canada licence','https://open.canada.ca/en/open-government-licence-canada']]};
}
export function signed(x) {return (x>0?'+':'')+number(x);}
export function votes(doc,state={}) {
  const {fields,pick}=choose(state), seats=doc.rows;
  if (!seats.length || new Set(seats.map(r=>r.id)).size!==seats.length || !seats.every(r=>r.province && r.first && r.winner))
    throw Error('Check district coverage');
  const party=pick('party','Party',uniques(seats.flatMap(r=>[r.first,r.winner])),'Liberal');
  const rows=uniques(seats.map(r=>r.province)).map(place=>{
    const local=seats.filter(r=>r.province===place);
    const lost=local.filter(r=>r.first===party && r.winner!==party).length;
    const gained=local.filter(r=>r.first!==party && r.winner===party).length;
    return pair(place,local.filter(r=>r.first===party).length,local.filter(r=>r.winner===party).length,
      local.length+' ridings · '+gained+' new leads and '+lost+' former leads.');
  });
  const a=rows.reduce((s,r)=>s+r.a,0), b=rows.reduce((s,r)=>s+r.b,0);
  return {fields,rows,a:'2021 estimate',b:'2025 result',format:number,unit:'ridings',wide:true,
    title:'How did the leading party change on the same map?',place:party+' · '+seats.length+' federal ridings',
    summary:'In '+a+' ridings this party led the 2021 estimate. It won '+b+' in 2025 ('+signed(b-a)+'). Select a region to separate gains from losses.',
    method:'Elections Canada estimated how 2021 votes would fall in the districts used in 2025. Each mark counts ridings where the party came first, not vote share. The 2021 estimates differ from the seats actually awarded under the earlier map.',
    credit:'Source · Elections Canada. CoolCode grouped estimates and results from Ballot History by province and territory.',
    links:[['Inspect individual ridings in Ballot History','/ballothistory/boundaries/'],['Elections Canada transposition tables','https://elections.ca/content.aspx?dir=rep/tra/2023rep&document=p5&lang=e&section=res']]};
}
export function waves(doc,state={}) {
  const {fields,pick}=choose(state);
  if(doc.model!=='ECMWF WAM') throw Error('Unexpected model');
  const valid=doc.runs.flatMap(r=>Object.entries(r.stations).flatMap(([id,s])=>Object.entries(s.leads)
    .filter(([,p])=>Number.isFinite(p.prediction) && Number.isFinite(p.measured))
    .map(([lead,p])=>({id,lead,p,run:r.run}))));
  const station=pick('buoy','Buoy',uniques(valid.map(r=>r.id)).map(k=>[k,doc.stations[k]]),'4400258');
  const sub=valid.filter(r=>r.id===station);
  const hours=pick('hours','Hours ahead',uniques(sub.map(r=>r.lead)).sort((a,b)=>a-b),'24');
  const rows=sub.filter(r=>r.lead===hours).sort((a,b)=>a.run.localeCompare(b.run)).map(({p,run})=>{
    if(!Number.isFinite(Date.parse(p.observed)) || Math.abs(Date.parse(p.observed)-Date.parse(p.valid))>600000 || Date.parse(p.valid)-Date.parse(run)!==3600000*Number(hours)) throw Error('Misaligned forecast');
    return pair(p.valid.slice(0,10)+' '+p.valid.slice(11,13)+'h',p.prediction,p.measured,'Run '+run.slice(0,16).replace('T',' ')+' UTC · observed '+p.observed.slice(0,16).replace('T',' ')+' UTC.');
  });
  const mae=rows.reduce((s,r)=>s+Math.abs(r.b-r.a),0)/rows.length;
  return {fields,rows,a:'Model',b:'Buoy',format:v=>number(v)+' m',unit:'m',wide:true,
    title:'How close was the wave forecast?',place:doc.stations[station]+' · '+hours+' hours ahead',
    summary:'Mean absolute difference '+number(mae)+' m over '+rows.length+' matched readings. Times are UTC.',
    method:'Significant wave height at a model sea grid point and the nearby buoy. The lead is measured from model initialization. Only matches within ten minutes count. Grids and observations cover different areas. These archived comparisons are unsuitable for navigation.',
    credit:'ECMWF WAM © ECMWF via Open-Meteo (CC BY 4.0). ECCC MSC buoy observations. CoolCode calculated the differences.',
    links:[['Inspect matched runs in Buoy Bench','/buoybench/#waves'],['Open-Meteo','https://open-meteo.com/en/docs/single-runs-api'],['CC BY 4.0','https://creativecommons.org/licenses/by/4.0/'],['MSC licence','https://eccc-msc.github.io/open-data/licence/readme_en/']]};
}

export function beach(doc,state={}) {
  if(doc.columns.join()!=='date,medianCFU,numericSamples,omittedSamples,mm1DayBefore,mm2DaysBefore,mm3DaysBefore')
    throw Error('Check beach data format');
  const {fields,pick}=choose(state);
  const days=Number(pick('days','Days before sampling',['1','2','3'],'2'));
  const mm=Number(pick('mm','Wet period starts at',['1','5','10','20'].map(x=>[x,x+' mm']),'5'));
  const menu=new Map();
  for (const [id,site] of Object.entries(doc.beaches)) {
    for (const [indicator,samples] of Object.entries(site.series)) {
      const buckets=new Map();
      for (const [day,value,,, ...weather] of samples) {
        if (!Number.isFinite(value) || weather.length<days || !weather.slice(0,days).every(Number.isFinite)) continue;
        const rain=weather.slice(0,days).reduce((a,b)=>a+b,0);
        if (rain>0 && rain<mm-1e-7) continue;
        const year=day.slice(0,4);
        if (!buckets.has(year)) buckets.set(year,[[],[]]);
        buckets.get(year)[rain===0?0:1].push(value);
      }
      const rows=[...buckets].filter(([, [a,b]])=>a.length&&b.length).map(([year,[a,b]])=>
        pair(year,median(a),median(b),'Sample dates · ● '+a.length+' and ◆ '+b.length+'.'));
      if (rows.length) menu.set(id+'-'+indicator,{site,indicator,rows});
    }
  }
  const selection=pick('site','Beach and indicator',[...menu].map(([id,{site,indicator}])=>
      [id,site.city+' · '+site.name+' · '+indicator]).sort((a,b)=>a[1].localeCompare(b[1])),
    'toronto-sunnyside-beach-E. coli');
  const {site,indicator,rows}=menu.get(selection);
  const toronto=site.city==='Toronto';
  return {fields,rows,a:'0 mm',b:'At least '+mm+' mm',unit:'CFU/100 mL',format:number,
    title:'How did sample results differ after precipitation?',place:site.name+' · '+indicator+' · CFU per 100 mL',
    summary:'The median reading was higher after wet periods in '+rows.filter(r=>r.b>r.a).length+' of '+rows.length+' shared years. Select a year to check how many dates support it.',
    method:'Each date counts once using the median of numeric samples. Non-numeric and censored measurements are excluded. Compare yearly medians after zero precipitation and after the chosen total over the preceding '+days+' complete calendar '+(days===1?'day':'days')+' at '+doc.stations[site.city].name+'. Small samples, sampling schedules and local conditions matter. This cannot establish cause or swimming safety.',
    credit:'Sources · '+(toronto?'City of Toronto':'Halifax Regional Municipality')+' and Environment and Climate Change Canada. Contains information licensed under the Open Government Licence – Canada.',
    links:[['Explore samples in Beach Sheet','/beachsheet/rain/'],['Beach data',toronto?'https://open.toronto.ca/dataset/toronto-beaches-water-quality/':'https://www.arcgis.com/home/item.html?id=68567ac8da7f49eea4af051d23ce18d7'],['City licence',toronto?'https://open.toronto.ca/open-data-licence/':'https://data-hrm.hub.arcgis.com/pages/open-data-licence'],['Weather data','https://api.weather.gc.ca/collections/climate-daily']]};
}
export function wells(logs,state={}) {
  const {fields,pick}=choose(state);
  const places=uniques(logs.map(r=>r.place+', '+r.province));
  const place=pick('place','Selected logs',places,'Langley, BC');
  const local=logs.filter(r=>r.place+', '+r.province===place);
  const depths=new Map();
  for (const log of local) {
    for (let m=0; m<=Math.ceil(Math.max(...log.layers.map(x=>x[1]))*.3048);m++) {
      const ft=Number((m/.3048).toPrecision(14));
      const layers=log.layers.filter(([top,end])=>top<=ft&&ft<end);
      if (layers.length!==1) continue;
      const [[top,end,material]]=layers;
      if (!depths.has(m)) depths.set(m,[]);
      depths.get(m).push(pair(log.id,top*.3048,end*.3048,(material||'Material unrecorded')+' · well '+log.id+'.'));
    }
  }
  const level=pick('depth','Depth in metres',[...depths.keys()].sort((a,b)=>a-b).map(String),'20');
  const rows=depths.get(Number(level));
  return {fields,rows,a:'Layer starts',b:'Layer ends',format:v=>number(v)+' m',unit:'m',wide:true,reference:Number(level),
    title:'Which logged layers cross this depth?',place:place+' · '+level+' m below the surface',
    summary:rows.length+' of '+local.length+' selected logs show a single interval at '+level+' m. Select a well for the driller’s description.',
    method:'Depth increases to the right. A dashed line marks the chosen depth. Each interval includes its top and excludes its lower boundary. Logs with gaps, overlapping intervals or no record at that depth are left out. These samples describe individual wells only.',
    credit:'BC GWELLS, Nova Scotia and Ontario water-well records via Well Layers. Converted from feet to metres.',
    links:[['Read original intervals and source credits in Well Layers','/welllayers/']]};
}
