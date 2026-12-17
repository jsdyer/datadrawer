import { $, el, link, get } from '../shared.mjs';
import { all, sectors, drawers, flags, edition, prepare, shift, comparison, regionsFor, tableCSV, depot } from './model.mjs';

const number=v=>v.toLocaleString('en-CA');
const delta=v=>v>0?'up '+number(v):v<0?'down '+number(-v):'unchanged';
function numberLink(r){
  if(r?.value==null)return el('span',flags(r),'missing');
  const a=link(number(r.value),'../?'+new URLSearchParams({drawer:r.drawer,id:r.id,to:r.year+'-01'})+'#explore');
  a.setAttribute('aria-label',number(r.value)+' tonnes · '+r.name+', '+r.year+' · open series');
  const span=el('span'); span.append(a);
  if(flags(r))span.append(el('small',flags(r),'flag'));
  return span;
}
function bar(row,max){
  const track=el('div',null,'track'),fill=el('i');
  track.setAttribute('aria-hidden','true');
  if(row?.value!=null&&max>0){
    fill.style.width=(100*row.value/max)+'%';
    track.append(fill);
  }else if(row?.value==null)track.style.visibility='hidden';
  return track;
}
function line(label,item,max){
  const block=el('div',null,'stat');
  block.append(label,bar(item,max),numberLink(item));
  return block;
}
const peak=rows=>Math.max(...rows.map(r=>r?.value??0));
function breakdown(container,rows,showSplit=true){
  const max=peak(rows);
  container.replaceChildren(...(showSplit?rows:rows.slice(0,1)).map((r,i)=>line(el('strong',sectors[i]),r,max)));
  const gap=comparison(rows);
  if(gap)container.append(el('p','The published total differs from the sum of the sectors by '+number(Math.abs(gap))+
    (Math.abs(gap)===1?' tonne.':' tonnes.')+' Each number is shown as published.','caution'));
}
function summary(db,year,getRow,name){
  const box=el('article'),r=getRow(year);
  const count=el('div',null,'value');
  count.append(numberLink(r));
  const annotation=shift(db,year,getRow);
  const desc=annotation?'Tonnes · '+delta(annotation.difference)+' since '+annotation.prior:
    r?.value!=null?'Tonnes · no comparable prior figure':r?'This figure was withheld or unavailable.':'No survey record for '+year+'.';
  box.append(el('h2',name),count,el('p',desc));
  return box;
}
async function load(drawer){
  const base='../data/'+drawer+'/';
  const [meta,index]=await Promise.all(['about.json','index.json'].map(s=>get(base+s)));
  const files=[...new Set(Object.values(index.latest).map(v=>v.file))];
  if(meta.id!==drawer||!index.checked||files.some(f=>!/^\d{4}s\.json$/.test(f)))throw Error('Wrong archive');
  const buckets=await Promise.all(files.map(f=>get(base+f)));
  return {meta,index,rows:edition(meta,index,buckets)};
}
function renderSources(sources){
  const rows=sources.map(({meta,index,rows})=>{
    const years=rows.map(r=>r.year);
    const item=el('li');
    item.append(link(meta.table_title,meta.url),' · ',meta.publisher.split(' · ')[1]+' · '+Math.min(...years)+'–'+Math.max(...years),
      ' · ',link('Original ZIP',meta.feed),' · ',link('Archive','../?drawer='+meta.id+'#explore'),
      ' · Checked '+index.checked.slice(0,10)+(index.errors?.length?' · Later check unsuccessful, earlier data retained':''));
    return item;
  });
  $('citations').replaceChildren(...rows);
}
function setup(db){
  const initial=new URLSearchParams(location.search),place=$('area'),date=$('year'),choice=$('material');
  const source=db.rows.find(r=>r.id===initial.get('id')&&r.year===Number(initial.get('year')));
  if(source){
    initial.set('area',source.area);
    if(source.material)initial.set('material',source.material);
  }
  const recent=db.years.find(y=>db.disposal(y,'11124')&&db.diversion(y,'11124'));
  const regions=Array.from(db.places).sort((a,b)=>a[1].localeCompare(b[1],'en-CA'));
  for(const [id,name] of regions)place.add(new Option(name,id));
  for(const y of db.years)date.add(new Option(y,y));
  place.value=db.places.has(initial.get('area'))?initial.get('area'):'11124';
  date.value=db.years.includes(Number(initial.get('year')))?initial.get('year'):recent;
  const buttons=[];
  for(const [title,material] of [['All',all],['Plastics','Plastics'],['Organics','All organic materials'],['Paper','All paper fibres']]){
    const b=el('button',title);
    b.onclick=()=>{choice.value=b.value;render()};
    buttons.push([b,material]); $('jump').append(b);
  }
  function materialChoices(wanted){
    const available=db.choices.get(Number(date.value))||new Set();
    const options=[all,...Array.from(available).filter(m=>m!==all).sort()];
    choice.replaceChildren(...options.map(m=>new Option(m,m)));
    choice.value=available.has(wanted)?wanted:all;
    for(const [b,m] of buttons){
      b.value=m==='All organic materials'&&!available.has(m)?'Organics':m;
      b.hidden=!available.has(b.value);
    }
    return wanted&&wanted!==choice.value;
  }
  function render(note=''){
    const area=place.value,year=Number(date.value),name=db.places.get(area),material=choice.value;
    const disposed=y=>db.disposal(y,area), diverted=y=>db.diversion(y,area);
    for(const [b] of buttons)b.setAttribute('aria-pressed',String(b.value===material));
    const params=new URLSearchParams({area,year});
    if(material!==all)params.set('material',material);
    history.replaceState(null,'','?'+params+location.hash);
    $('message').textContent=note;
    $('headline').textContent=name+' · '+year+' · all sources, all materials';
    const max=peak([disposed(year),diverted(year)]);
    const a=summary(db,year,disposed,'Sent for disposal');
    const b=summary(db,year,diverted,'Sent for sorting or processing');
    a.append(bar(disposed(year),max)); b.append(bar(diverted(year),max)); $('totals').replaceChildren(a,b);
    const entries=sectors.map((_,i)=>db.diversion(year,area,material,i));
    const lackSplit=(year<2018&&material!==all)||(year>=2018&&[all,'Electronics','Tires'].includes(material));
    breakdown($('detail'),entries,!lackSplit||entries.slice(1).some(r=>r?.value!=null));
    const comparisons=regionsFor(db,year,material);
    const largest=peak(comparisons.map(c=>c.row));
    $('compare-title').textContent=material+' · '+year;
    $('comparison').replaceChildren(...comparisons.map(({area:id,place:label,row})=>{
      const b=el('button',label);
      b.setAttribute('aria-pressed',String(area===id));
      b.onclick=()=>{place.value=id;render();place.focus()};
      return line(b,row,largest);
    }));
    $('detail').prepend(el('h3',name+' · '+year+' · '+material+' (tonnes)'));
    const pre=year<2018;
    $('source-note').textContent=pre?
      'The earlier survey reports residential and non-residential amounts for all materials combined. It does not split individual materials by source.':
      material===all||['Electronics','Tires'].includes(material)?
      'The source lacks a complete sector split for electronics and tires, so residential and non-residential totals across all materials are unavailable.':
      'These are published weights entering processing. Non-residential includes businesses and institutions.';
    const [url,label]=depot(area,material);
    $('depot').textContent=label+' →';$('depot').href=url;
    $('topic').textContent=material+' · '+name;
    $('explain').textContent='Tonnes sent for processing, all sources. Choose a year to update the comparison. Definitions and sources changed in 2018.';
    // Keep the series on its own side of the 2018 change. Never map material codes across it.
    const years=db.years.filter(y=>(y<2018)===pre);
    const selection=years.map(y=>db.diversion(y,area,material)),high=peak(selection);
    const timeline=$('history'); timeline.replaceChildren();
    for(const [i,y] of years.entries()){
      const btn=el('button',String(y));
      btn.setAttribute('aria-pressed',String(y===year));
      btn.onclick=()=>{date.value=String(y);changeYear();date.focus()};
      timeline.append(line(btn,selection[i],high));
    }
    const toggle=el('button',pre?'View the newer survey from 2018':'View the earlier survey through 2016');
    toggle.onclick=()=>{date.value=String(pre?Math.min(...db.years.filter(y=>y>=2018)):Math.max(...db.years.filter(y=>y<2018)));
      materialChoices(all);render('Switched surveys. Showing all materials.');date.focus()};
    timeline.append(toggle);
    const origins=sectors.map((_,i)=>db.disposal(year,area,i));
    breakdown($('split'),origins,Boolean(origins[0]));
    $('split').prepend(el('h3',name+' · '+year+' · all materials (tonnes)'));
    if(!origins[0])$('split').append(el('p','This year has no disposal survey. Try another year.'));
  }
  function changeYear(){
    const changed=materialChoices(choice.value);
    render(changed?'This survey year lacks the selected material. Showing all materials.':'');
  }
  place.onchange=()=>render(); date.onchange=changeYear; choice.onchange=()=>render();
  $('copy').onclick=async()=>{
    try{await navigator.clipboard.writeText(location.href);$('message').textContent='Link copied.'}
    catch{$('message').textContent='Copy this page’s address to share these choices.'}
  };
  $('download').onclick=()=>{
    const a=el('a'),blob=new Blob([tableCSV(db,place.value)],{type:'text/csv;charset=utf-8'});
    a.download='waste-'+place.value+'-all-years.csv'; a.href=URL.createObjectURL(blob);
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
  };
  const changed=materialChoices(initial.get('material'));
  const missing=changed||(initial.has('year')&&initial.get('year')!==date.value)||(initial.has('area')&&initial.get('area')!==place.value);
  render(missing?'Part of this link was unavailable. Check the selected place, year and material.':'');
  $('loading').hidden=true; $('viewer').hidden=false;
}
Promise.all(drawers.map(load)).then(data=>{
  const db=prepare(data.flatMap(s=>s.rows));
  renderSources(data);setup(db);
}).catch(()=>{$('loading').textContent='The survey files could not be checked. Reload to try again or use the original tables below.'});
