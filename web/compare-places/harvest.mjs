// Read public Harvest Compare files only. Keep the publishers' codes separate.
import {overlap} from './model.mjs';

export const measures = {
  yield: ['Yield', 'tonnes per hectare'],
  production: ['Production', 'metric tonnes'],
  area: ['Harvested area', 'hectares']
};

export function harvestPlaces(catalogue, records, metric, aliases={}) {
  const list=[];
  for(const [id,rows] of Object.entries(records)) {
    const [original,group]=catalogue.places[id] || [];
    if(!original || !rows.length) continue;
    const start=rows[0][0], length=rows.at(-1)[0]-start+1;
    const values=Array(length).fill(null), notes=Array(length).fill('');
    for(const [year,t,ha,tFlag,haFlag] of rows) {
      const v=metric==='production'?t:metric==='area'?ha:
        Number.isFinite(t)&&ha>0?t/ha:null;
      if(!Number.isFinite(v)) continue;
      values[year-start]=v;
      const flags=metric==='production'?[tFlag]:metric==='area'?[haFlag]:[tFlag,haFlag];
      notes[year-start]=[...new Set(flags.filter(Boolean).map(f=>catalogue.flags[f]||f))].join(', ');
    }
    if(values.filter(Number.isFinite).length<2) continue;
    list.push({id,name:aliases[id]||original,alias:original,group,start,values,notes});
  }
  return list.sort((a,b)=>Number(a.group)-Number(b.group)||a.name.localeCompare(b.name,'en'));
}

// A crop may be grown in only one place. Keep its record reachable in the
// full archive even when comparing a change over time isn't possible.
export function harvestPair(list, preferred) {
  const rank=p=>preferred.indexOf(p.id)<0?preferred.length:preferred.indexOf(p.id);
  const recent=p=>p.start+p.values.length-1;
  const ranked=list.slice().sort((a,b)=>rank(a)-rank(b)||Number(a.group)-Number(b.group)||
    recent(b)-recent(a)||b.values.filter(Number.isFinite).length-a.values.filter(Number.isFinite).length);
  for(const [i,a] of ranked.entries()) {
    const b=ranked.slice(i+1).find(p=>overlap([a,p]).starts.length);
    if(b) return [a.id,b.id];
  }
  return [];
}

export async function loadHarvest(params) {
  const read=async name=>{
    const r=await fetch('/harvestcompare/'+name+'.json',{credentials:'omit',referrerPolicy:'no-referrer'});
    if(!r.ok) throw new Error('Missing harvest file');
    return r.json();
  };
  const [index,status,config]=await Promise.all(['data/index','data/status','config'].map(read));
  const source=params.get('source')==='ca'?'ca':'fao';
  const catalogue=index[source];
  const example=config.examples.find(x=>x.source===source);
  const metric=Object.hasOwn(measures,params.get('metric'))?params.get('metric'):example.metric;
  const crop=catalogue.crops.find(c=>c.id===params.get('crop'))||
    catalogue.crops.find(c=>c.id===example.crop)||catalogue.crops[0];
  if(!/^\d+$/.test(crop.id)) throw new Error('Bad crop code');
  const records=await read('data/'+source+'-'+crop.id);
  const all=harvestPlaces(catalogue,records,metric,config.shortNames?.[source]);
  const preferred=[params.get('a'),params.get('b'),example.a,example.b];
  return {all,defaults:harvestPair(all,preferred),catalogue,metric,source,crop,checked:status.checked_at.slice(0,10)};
}
