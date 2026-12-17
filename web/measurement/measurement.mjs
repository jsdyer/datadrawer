import {compare,count,csv,loadArchive,ranked} from './model.mjs';

const $=id=>document.getElementById(id);
const el=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
const read=async name=>{
  const r=await fetch('../data/measures/'+name);
  if(!r.ok)throw new Error('Unable to load inspections');
  return r.json();
};

function start({years,checked,stale}){
  const params=new URLSearchParams(location.search),choices=[...years.keys()].reverse();
  let year=years.has(Number(params.get('year')))?Number(params.get('year')):choices[0];
  let sector=years.get(year).has(params.get('sector'))?params.get('sector'):'retail-petroleum';
  let mode=params.get('sort')==='devices'?'devices':'value';
  for(const y of choices)$('year').add(new Option(y,y));
  $('year').value=year;
  $('checked').textContent='Last successful check · '+checked+' UTC';
  $('message').hidden=!stale;
  if(stale)$('message').textContent='The latest check failed. Showing the last verified figures from '+checked+'.';

  function select(id){
    sector=id;
    const r=years.get(year).get(id),prior=years.get(year-1)?.get(id);
    $('period').textContent='Canada · '+year+(r.mandatory?'':' · combined group');
    $('sector').textContent=r.mandatory?r.name:'Sectors without a required inspection schedule';
    $('primary').textContent=mode==='value'?r.value+'%':count(r.devices);
    $('quantity').textContent=mode==='value'?'compliance across '+count(r.devices)+' inspected devices.':
      'devices inspected with a reported compliance rate of '+r.value+'%.';
    const duplicate=((year===2024&&mode==='devices')||((year===2024||year===2025)&&['retail-food','fishing'].includes(id)))&&
      years.get(2024).get('fishing').devices===25868&&years.get(2024).get('retail-food').devices===25868;
    $('duplicate').hidden=!duplicate;
    $('duplicate').textContent=duplicate?'Both language editions list 25,868 devices for both fishing and retail food in 2024. Treat those counts with caution.':'';
    $('delta').textContent=mode==='devices'&&prior?'In '+(year-1)+', inspectors checked '+count(prior.devices)+' devices in this group.':
      compare(r,prior,year);
    $('trend').href='../?'+new URLSearchParams({drawer:'measures',id,from:'2024-01',to:choices[0]+'-01'})+'#explore';
    $('trend').textContent='View compliance history →';
    for(const button of document.querySelectorAll('.bar')){
      button.setAttribute('aria-pressed',String(button.dataset.id===id));
    }
    const link='?'+new URLSearchParams({sector:id,year,sort:mode});
    history.replaceState(null,'',link);
    $('share').href=link;
  }
  function render(){
    const rates=mode==='value',data=years.get(year),list=ranked(data,mode);
    const max=rates?100:Math.max(...[...data.values()].map(r=>r.devices));
    $('rate').setAttribute('aria-pressed',String(rates));
    $('volume').setAttribute('aria-pressed',String(!rates));
    $('hint').textContent='Select a row for details. Bars run from zero to '+(rates?'100%.':count(max)+' devices.');
    const bar=r=>{
      const button=el('button','');
      button.dataset.id=r.id;
      button.className='bar';
      const amount=rates?r.value+'%':count(r.devices);
      const name=r.mandatory?r.name:'All such sectors';
      button.setAttribute('aria-label',(r.mandatory?name:r.name)+', '+amount+(rates?' compliance':' devices inspected'));
      const track=el('span',''),fill=el('span','');
      fill.style.width=(r[mode]*100/max)+'%';
      track.append(fill);track.className='track';
      button.append(el('span',name),track,el('strong',amount));
      button.onclick=()=>{
        select(r.id);
        if(matchMedia('(max-width: 800px)').matches)$('app').scrollIntoView({block:'start'});
      };
      return button;
    };
    $('list').replaceChildren(...list.map(bar));
    $('other').replaceChildren(bar(data.get('other')));
    select(sector);
  }
  $('year').onchange=()=>{year=Number($('year').value);render()};
  $('rate').onclick=()=>{mode='value';render()};
  $('volume').onclick=()=>{mode='devices';render()};
  $('export').onclick=()=>{
    const url=URL.createObjectURL(new Blob([csv(years)],{type:'text/csv;charset=utf-8'}));
    const link=el('a','');
    link.href=url;link.download='measurement-canada-inspections.csv';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
  render();
  $('app').hidden=false;
}

loadArchive(read).then(start).catch(()=>{
  $('message').hidden=false;
  $('message').textContent='The inspection figures could not be verified. Reload or open Measurement Canada’s publication below.';
});
