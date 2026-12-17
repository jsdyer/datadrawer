import {branchLink,checkedEditions,coverage,csv,groups,properties} from './model.mjs';

const $=id=>document.getElementById(id);
const fmt=n=>n.toLocaleString('en-CA',{maximumFractionDigits:3});
const text=(id,value)=>{$(id).textContent=value;};
const pressed=(node,on)=>node.setAttribute('aria-pressed',String(on));
const norm=s=>s.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().replace(/[^a-z0-9]/g,'');
const read=async file=>{
  const response=await fetch('../data/'+file);
  if(!response.ok) throw Error('Unavailable file');
  return response.json();
};
async function load(drawer){
  const [index,archive]=await Promise.all(['index','2020s'].map(file=>read(drawer+'/'+file+'.json')));
  return {index,data:checkedEditions(index,archive)};
}

function init(energy,ghg){
  const sites=properties(energy.data,ghg.data);
  for(const [year,...values] of coverage(energy.data)){
    const row=$('counts').insertRow();
    const title=document.createElement('th');
    title.scope='row';
    title.textContent=year;
    row.append(title);
    for(const n of values) row.insertCell().textContent=fmt(n);
  }
  $('audit').hidden=false;
  const list=[...sites.values()].sort((a,b)=>a.name.localeCompare(b.name,'en'));
  const labels=new Set(),duplicate=new Set();
  for(const s of list){
    s.label=s.name+' · '+s.city;
    if(labels.has(s.label)) duplicate.add(s.label);
    labels.add(s.label);
    const alias=s.key.startsWith('tpl-')?' Toronto TPL '+s.key.slice(4):'';
    s.find=norm([s.name,s.city,alias,...s.points.map(p=>p.pid)].join(' '));
  }
  const params=new URLSearchParams(location.search);
  let site=sites.get(params.get('site'));
  const type=$('type'),query=$('query'),menu=$('site');
  type.add(new Option('All property types','all'));
  for(const [key,label] of Object.entries(groups)) type.add(new Option(label,key));
  type.value=site?.type || (Object.hasOwn(groups,params.get('type'))?params.get('type'):'library');
  if(!site && type.value==='library') site=sites.get('tpl-AB');
  let year=params.get('year')||'2025';
  let emissions=params.get('metric')==='ghg';
  const index=[energy.index,ghg.index];
  text('checks',index.some(i=>i.errors.length)?'A source check failed. Showing the last matched editions.':
    'Energy checked '+energy.index.checked.slice(0,10)+' UTC · Emissions checked '+ghg.index.checked.slice(0,10)+' UTC. Revised files require review.');
  function showYear(p){
    year=p.year;
    const value=emissions?p.rate:p.eui;
    const median=emissions?p.ghgMedian:p.energyMedian;
    const unit=emissions?'kg CO₂e/m²':'GJ/m²';
    const description=emissions?'emissions':'energy use';
    const change=100*(value-median)/median;
    const relative=change===0?'equal to':(Math.abs(change)<1?'less than 1':fmt(Math.round(Math.abs(change))))+'% '+(change<0?'below':'above');
    const label=value===null?'No '+description+' reported in '+year:
      year+' · '+fmt(value)+' '+unit+' — '+relative+' the median';
    text('comparison',label);
    text('explain','The median for '+fmt(p.count)+' matched '+groups[site.type].toLowerCase().replace('k–12','K–12')+' was '+fmt(median)+' '+unit+'.');
    for(const button of $('chart').children) pressed(button,button.value===year);
    text('period','Year ending '+(site.type==='school'?'August':'December')+' '+year);
    text('area',fmt(p.area)+' m²');
    text('used',p.used===null?'Unavailable':fmt(p.used)+' GJ');
    text('emitted',p.tonnes===null?'Unavailable':fmt(p.tonnes)+' t CO₂e');
    text('pid',p.pid);
    $('source').href=p.source;
    const release=Number(year)-(site.type==='school'?1:0);
    text('file','Look up property '+p.pid+' in the '+release+' workbook.'+(site.type==='school'?' School years end in August of the following year.':''));
    const branch=branchLink(site.key,year);
    $('library').hidden=!branch;
    if(branch){
      $('branch').href=branch;
      text('branch','See visits and loans for this branch in '+year+' → Library Workbench');
    }
    const drawer=emissions?'onbuildingghg':'onbuildingenergy';
    $('timeline').href='../?'+new URLSearchParams({drawer,id:site.type})+'#explore';
    const args=new URLSearchParams({type:site.type,site:site.key,metric:emissions?'ghg':'energy',year});
    const href='?'+args;
    $('share').href=href;
    history.replaceState(null,'',href+location.hash);
  }
  function paint(){
    const selected=site.points.find(p=>p.year===year)||site.points.at(-1);
    text('place',site.city+' · '+groups[site.type]);
    text('title',site.name);
    $('caution').hidden=site.inGroup;
    pressed($('energy'),!emissions);
    pressed($('ghg'),emissions);
    const values=p=>emissions?[p.rate,p.ghgMedian]:[p.eui,p.energyMedian];
    const max=Math.max(...site.points.flatMap(values).filter(Number.isFinite));
    const unit=emissions?'kg CO₂e/m²':'GJ/m²';
    text('units',unit);
    text('scale','Select a year to see totals and the original report. Bars run from 0 to '+fmt(max)+' '+unit+'.');
    $('chart').replaceChildren();
    for(const p of site.points){
      const button=document.createElement('button');
      button.className='year';
      button.value=p.year;
      const yearTag=document.createElement('b');
      yearTag.textContent=p.year;
      button.append(yearTag);
      const labels=[p.year];
      values(p).forEach((v,i)=>{
        const bar=document.createElement('span');
        bar.className=i?'bar peer':'bar';
        bar.style.width=(v===null?0:100*v/max)+'%';
        const label=document.createElement('span');
        label.textContent=v===null?'No data':fmt(v);
        labels.push((i?'Median ':'Property ')+(v===null?'unavailable':fmt(v)+' '+unit));
        button.append(bar,label);
      });
      button.setAttribute('aria-label',labels.join(', '));
      button.onclick=()=>showYear(p);
      $('chart').append(button);
    }
    showYear(selected);
  }
  function filter(){
    const q=norm(query.value);
    const any=type.value==='all';
    $('all').hidden=any;
    query.placeholder=type.value==='library'?'Try Albion or Ottawa':'Try Ottawa';
    const hits=list.filter(s=>(any || s.type===type.value) && s.find.includes(q));
    const options=hits.map(s=>new Option(s.label+(duplicate.has(s.label)?' · '+s.key:''),s.key));
    menu.replaceChildren(...options);
    menu.disabled=!hits.length;
    $('empty').hidden=!!hits.length;
    $('result').hidden=!hits.length;
    text('total','Property ('+fmt(hits.length)+')');
    if(!hits.length) return;
    if(!hits.includes(site)) site=hits[0];
    menu.value=site.key;
    paint();
  }
  type.onchange=()=>{query.value='';filter();};
  query.oninput=filter;
  $('all').onclick=()=>{type.value='all';filter();query.focus();};
  $('clear').onclick=()=>{query.value='';filter();query.focus();};
  menu.onchange=()=>{site=sites.get(menu.value);paint();};
  $('energy').onclick=()=>{emissions=false;paint();};
  $('ghg').onclick=()=>{emissions=true;paint();};
  $('export').onclick=()=>{
    const link=document.createElement('a');
    link.href=URL.createObjectURL(new Blob([csv(site)],{type:'text/csv;charset=utf-8'}));
    link.download='ontario-'+site.key+'-energy-and-emissions.csv';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),5000);
  };
  filter();
  $('app').hidden=false;
  $('loading').hidden=true;
}

Promise.all([load('onbuildingenergy'),load('onbuildingghg')])
  .then(([energy,ghg])=>init(energy,ghg))
  .catch(()=>text('loading','We could not verify both histories. Reload the page or open the Ontario workbooks below.'));
