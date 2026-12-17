const ids=['retail-petroleum','retail-food','fishing','forestry','grain','mining','wholesale-petroleum','dairy','other'];
export const source='https://ised-isde.canada.ca/site/measurement-canada/en/consumers/compliance-data';
export const count=n=>n.toLocaleString('en-CA');

export async function loadArchive(read){
  const index=await read('index.json');
  const periods=Object.keys(index.latest).sort();
  const fail=()=>{throw new Error('Incomplete or inconsistent inspection data')};
  if(!index.checked||periods.length<2)fail();
  const years=new Map(), files=new Map();
  for(const [i,p] of periods.entries()){
    const ref=index.latest[p],year=Number(p.slice(0,4));
    if(p!==(2024+i)+'-01'||ref.file!==p.slice(0,3)+'0s.json'||ref.count!==9)fail();
    if(!files.has(ref.file))files.set(ref.file,await read(ref.file));
    const ed=files.get(ref.file).findLast(e=>e.period===p);
    if(!ed||ed.source!==source||ed.hash!==ref.hash||ed.rows.length!==9)fail();
    if(globalThis.crypto?.subtle){
      const payload=new TextEncoder().encode(JSON.stringify([ed.rows,ed.source]));
      const bytes=await crypto.subtle.digest('SHA-256',payload);
      const hash=Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,'0')).join('');
      if(hash!==ref.hash)fail();
    }
    const rows=new Map(ed.rows.map(r=>[r.id,r]));
    for(const id of ids){
      const r=rows.get(id);
      if(!r?.name||!Number.isSafeInteger(r.devices)||r.devices<=0||!Number.isInteger(r.value)||
         r.value<0||r.value>100||r.mandatory!==(id!=='other'))fail();
      if(i&&r.name!==years.get(year-1).get(id).name)fail();
    }
    years.set(year,rows);
  }
  return {years,checked:index.checked.slice(0,10),stale:Boolean(index.errors?.length)};
}

export function ranked(rows,mode){
  return [...rows.values()].filter(r=>r.mandatory).sort((a,b)=>b[mode]-a[mode]||a.name.localeCompare(b.name,'en'));
}

export function compare(current,previous,year){
  if(!previous)return 'This is the first year in the archive.';
  const diff=current.value-previous.value;
  return diff===0?'The reported rate was the same in '+(year-1)+'.':
    Math.abs(diff)+' percentage point'+(Math.abs(diff)===1?'':'s')+(diff>0?' higher':' lower')+' than in '+(year-1)+' ('+previous.value+'%).';
}

export function csv(years){
  const lines=['Calendar year,Group,Mandatory inspection frequency,Devices inspected,Compliance (%),Source'];
  for(const [year,rows] of years){
    for(const row of rows.values()){
      const label='"'+row.name.replaceAll('"','""')+'"';
      lines.push([year,label,row.mandatory?'Yes':'No (combined)',row.devices,row.value,
        'Copy of Measurement Canada – Compliance data at '+source].join(','));
    }
  }
  return lines.join('\r\n')+'\r\n';
}
