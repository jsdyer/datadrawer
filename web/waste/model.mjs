import {latest, csv} from '../model.mjs';

export const drawers=['wastedisposal','wastediversion','wasteearlier','wastesectors'];
export const all='All materials diverted';
export const sectors=['All sources','Residential','Non-residential'];
const lamps={'x':'Suppressed','..':'Unavailable','p':'Preliminary','r':'Revised'};
export const flags=r=>r?[lamps[r.status],lamps[r.symbol],r.ended?'Series ended':''].filter(Boolean).join(' · '):'No record';
const key=(drawer,year,area,material,sector)=>[drawer,year,area,material,sector].join('|');

export function edition(about,index,buckets){
  const entries=latest(buckets.flat(),index.latest);
  if(index.errors?.length && !index.checked)throw Error('No verified editions');
  if(entries.length!==Object.keys(index.latest).length || entries.length<about.minimum_periods) throw Error('Missing edition');
  return entries.flatMap(({rows,period,source})=>{
    if(!/^\d{4}-01$/.test(period)||rows.length!==index.latest[period].count||!rows.length)throw Error('Unexpected edition');
    return rows.map(r=>({...r,year:Number(period.slice(0,4)),drawer:about.id,source}));
  });
}
export function prepare(rows){
  const places=new Map(), periods=new Set(), lookup=new Map(), choices=new Map();
  for(const r of rows){
    const {year,area,place,drawer,material,sector}=r;
    const k=key(drawer,year,area,material,sector);
    if(lookup.has(k)||!drawers.includes(drawer)||!sectors[sector]||!/^v\d+$/.test(r.id)||
       (places.has(area)&&places.get(area)!==place)||
       (r.status?(!['x','..'].includes(r.status)||r.value!==null):!(Number.isSafeInteger(r.value)&&r.value>=0)))
      throw Error('Unexpected measurement');
    places.set(area,place);
    periods.add(year); lookup.set(k,r);
    if(material){
      if(!choices.has(year))choices.set(year,new Set());
      choices.get(year).add(material);
    }
  }
  const years=Array.from(periods).sort((a,b)=>b-a);
  const disposal=(y,area,sector=0)=>lookup.get(key('wastedisposal',y,area,'',sector));
  function diversion(y,area,material=all,sector=0){
    if(y>=2018)return lookup.get(key('wastediversion',y,area,material,sector));
    if(!sector)return lookup.get(key('wasteearlier',y,area,material,0));
    if(material===all)return lookup.get(key('wastesectors',y,area,'',sector));
  }
  return {rows,places,years,choices,disposal,diversion};
}
export function regionsFor(db,year,material){
  return Array.from(db.places)
    .filter(([area])=>area!=='11124')
    .map(([area,place])=>({area,place,row:db.diversion(year,area,material)}))
    .sort((a,b)=>(b.row?.value??-1)-(a.row?.value??-1)||a.place.localeCompare(b.place,'en-CA'));
}
export function shift(db,y,get){
  const row=get(y);
  if(row?.value==null)return;
  const prior=db.years.find(t=>t<y && get(t));
  if(!prior)return;
  const previous=get(prior);
  if(row.id!==previous.id||row.drawer!==previous.drawer||previous.value==null)return;
  return {difference:row.value-previous.value,prior};
}
export function comparison(rows){
  if(rows.some(r=>r?.value==null))return;
  return rows[1].value + rows[2].value - rows[0].value;
}
export function tableCSV(db,area){
  return csv([['year','place','area_code','measure','material','origin','tonnes','flags','vector','table','source_url'],
    ...db.rows.filter(r=>r.area===area).map(r=>[r.year,r.place,r.area,r.drawer==='wastedisposal'?'Disposal':'Diversion',
      r.material||'All materials',sectors[r.sector],r.value,flags(r),r.id,r.drawer,r.source])]);
}
const examples={
  '59':['lower-mainland-electronics','Lower Mainland electronics'],
  '24':['montreal-electronics','Montréal electronics'],
  '10':['newfoundland-labrador-electronics','Newfoundland and Labrador electronics'],
  '12':['nova-scotia-electronics','Nova Scotia electronics'],
  '47':['saskatchewan-electronics-and-paint','Saskatchewan electronics and paint'],
  '35':['toronto-electronics','Toronto electronics'],
  '46':['winnipeg-batteries-and-electronics','Winnipeg batteries and electronics'],
  '48':['calgary-cardboard-recycling','Calgary cardboard'],
  '13':['new-brunswick-packaging','New Brunswick packaging'],
  '11':['pei-cardboard','PEI cardboard'],
};
export function depot(area,material){
  let pair=examples[area];
  if(area==='24'&&material==='White goods')pair=['quebec-city-appliances','Québec City appliances'];
  if(['Glass','Gable top and aseptic containers','Plastics','Copper and aluminum'].includes(material)){
    if(area==='12')pair=['nova-scotia-beverage-container-depots','Nova Scotia beverage containers'];
    if(area==='10')pair=['newfoundland-labrador-beverage-containers','Newfoundland and Labrador beverage containers'];
  }
  return pair?['https://coolcode.ca/depotfinder/?example='+pair[0],pair[1]]:['https://coolcode.ca/depotfinder/','Browse local recycling options'];
}
