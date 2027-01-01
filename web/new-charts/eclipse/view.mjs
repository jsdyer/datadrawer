import {amount, clock, compare, days, difference, readCSV, selection} from './model.mjs';

const $ = id=>document.getElementById(id);
const set = (id, text)=>{$(id).textContent=text};
const state = selection(location.search);
let data;
const svg=$('plot');
const startX=44, right=16;
function mark(tag,attrs,text='') {
  const el=document.createElementNS('http://www.w3.org/2000/svg',tag);
  for(const [name,value] of Object.entries(attrs)) el.setAttribute(name,value);
  if(text) el.textContent=text;
  svg.append(el);
}
function draw({profile,reference,min,max,key,chosen}) {
  const width=svg.clientWidth,height=svg.clientHeight;
  if (!width || !height) return;
  svg.setAttribute('viewBox','0 0 '+width+' '+height);
  svg.replaceChildren();
  const w=width-startX-right, h=height-43;
  const x=i=>startX+i*w/23;
  const y=v=>14+h*(max-v)/(max-min);
  const path=series=>series.map((value,i)=>(i?'L':'M')+x(i)+','+y(value)).join('');
  for(let tick=0;tick<=4;tick++) {
    const value=min+(max-min)*tick/4;
    mark('line',{x1:x(0),x2:x(23),y1:y(value),y2:y(value),class:'rule'});
    mark('text',{x:startX-7,y:y(value)+4,'text-anchor':'end'},amount(value));
  }
  for (const hour of (w<240?[0,8,16,23]:w<600?[0,6,12,18,23]:[0,3,6,9,12,15,18,21,23])) {
    mark('text',{x:x(hour),y:height-7,'text-anchor':hour===23?'end':'middle'},clock(hour));
  }
  const shade=state.hour===0?0:state.hour-.5;
  mark('rect',{x:x(shade),y:10,width:w/23*(state.hour===23||state.hour===0?0.5:1),height:h+4,class:'shade'});
  mark('path',{d:path(profile)+'L'+x(23)+','+y(min)+'L'+x(0)+','+y(min)+'Z',class:'area'});
  mark('path',{d:path(reference),class:'average'});
  mark('path',{d:path(profile),class:'curve'});
  mark('line',{x1:x(state.hour),x2:x(state.hour),y1:10,y2:y(min),class:'cursor'});
  mark('circle',{cx:x(state.hour),cy:y(chosen[key]),r:5.5,class:'spot'});
  svg.setAttribute('aria-label',[$('metric').textContent,'hourly mean MW from midnight to 11 pm',
    'dashed line averages the other Mondays',clock(state.hour),amount(chosen[key])+' MW'].join('. '));
}

function drawPairs({pairs,first}) {
  set('compareLabel','Grid solar · hours starting at '+clock(first)+' and '+clock(first+1)+' (MW)');
  const ceiling=Math.max(1,...pairs.flatMap(p=>[p.start,p.end]));
  if(!$('pairs').children.length) {
    for(const day of days) {
      const button=document.createElement('button');
      button.type='button';
      for(const name of ['date','values','line','change']){
        const el=document.createElement('span');
        el.className=name;
        button.append(el);
      }
      button.addEventListener('click',()=>update({day}));
      $('pairs').append(button);
    }
  }
  pairs.forEach(({day,start,end,change},i)=>{
    const button=$('pairs').children[i];
    const [label,value,line,delta]=button.children;
    button.setAttribute('aria-pressed',String(day===state.day));
    label.textContent='Apr '+day;
    value.textContent=start+' → '+end;
    line.style.setProperty('--a',start/ceiling*100+'%');
    line.style.setProperty('--b',end/ceiling*100+'%');
    delta.textContent=change===0?'0 MW':difference(change);
    button.setAttribute('aria-label','April '+day+', '+start+' to '+end+' MW, '+difference(change));
  });
}

function table() {
  const rows=data.get(state.day);
  set('caption','April '+state.day+', 2024 · Toronto time');
  const body=document.querySelector('#records tbody');
  body.replaceChildren(...rows.map(row=>{
    const tr=document.createElement('tr');
    const header=document.createElement('th');
    header.scope='row';
    header.textContent=clock(row.hour);
    tr.append(header);
    for (const v of [row.hour||24,row.solar,row.demand]) tr.insertCell().textContent=amount(v);
    if(row.hour===state.hour) tr.className='chosen';
    return tr;
  }));
}

function update(patch={},write=true) {
  Object.assign(state,patch);
  if(state.view==='mondays' && state.hour===23) state.hour=22;
  const {day,hour,view}=state;
  const model=compare(data,state);
  const pairs=view==='mondays';
  $('lab').dataset.mode=view;
  document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===view)));
  $('day').value=String(day);
  const range=clock(hour)+' – '+clock(hour+1)+' EDT';
  set('when',range);
  $('hour').max=pairs?'22':'23';
  $('hour').value=String(hour);
  $('hour').setAttribute('aria-valuetext',range);
  $('back').disabled=hour===0;
  $('next').disabled=hour===Number($('hour').max);
  for (const k of ['solar','demand']) {
    set(k,amount(model.chosen[k])+' MW');
    set(k+'Delta',difference(model[k+'Change'])+(hour?' vs '+clock(hour-1):''));
  }
  $('profile').hidden=pairs;
  $('mondays').hidden=!pairs;
  set('metric','Apr '+day+' · '+(view==='solar'?'solar':'demand'));
  if(pairs) drawPairs(model);
  else draw(model);
  const [before,during,after]=data.get(8).slice(14,17);
  if(!pairs && (day!==8 || hour!==15)) {
    const mean = model.reference[hour];
    const gap = model.chosen[model.key]-mean;
    const description = gap===0?'equal to':amount(Math.abs(gap))+' MW '+(gap<0?'below':'above');
    set('hint','At '+clock(hour)+' on April '+day+', '+(view==='solar'?'grid solar':'Ontario demand')+' was '+description+' the other four Mondays’ average of '+amount(mean)+' MW. Select Eclipse hour to return to April 8 at 3 pm.');
  } else if(view==='solar') {
    set('hint','Trace the dip on April 8. Grid solar fell from '+before.solar+' to '+during.solar+' MW, then climbed to '+after.solar+' MW in the next hour. Try another Monday at the same time.');
  } else if(view==='demand') {
    set('hint','As grid solar dipped on April 8, Ontario demand rose by '+amount(during.demand-before.demand)+' MW. The dashed line averages the other four Mondays for the selected date. Weather and activity also vary by day.');
  } else {
    const up=model.pairs.filter(p=>p.change>0);
    const label=up.length===1?'Only April '+up[0].day+' saw a rise':up.length+' of '+days.length+' Mondays saw a rise';
    set('hint',label+' in grid solar from the first hour to the next. Each pair of bars shows the two hours in order. Move the slider to test a different time.');
  }
  if($('records').open)table();
  if(write)history.replaceState(null,'','?'+new URLSearchParams(state));
  set('copy','Copy view link');
}
function init(dataset) {
  data=dataset;
  for(const day of days) $('day').add(new Option('April '+day,String(day)));
  $('day').onchange=()=>update({day:Number($('day').value)});
  for(const b of document.querySelectorAll('[data-view]')) b.onclick=()=>update({view:b.dataset.view});
  $('back').onclick=()=>update({hour:state.hour-1});
  $('next').onclick=()=>update({hour:state.hour+1});
  $('hour').oninput=()=>update({hour:$('hour').valueAsNumber});
  $('reset').onclick=()=>update({hour:15,day:8});
  $('records').ontoggle=()=>{if($('records').open)table()};
  $('copy').onclick=async()=>{
    try {await navigator.clipboard.writeText(location.href);set('copy','Copied')}
    catch {set('copy','Copy address bar link')}
  };
  svg.addEventListener('click',e=>{
    const left=svg.getBoundingClientRect().left+startX;
    const i=Math.round((e.clientX-left)*23/(svg.clientWidth-startX-right));
    update({hour:Math.max(0,Math.min(i,23))});
  });
  $('lab').hidden=$('records').hidden=false;
  update({},false);
  $('loading').hidden=true;
  new ResizeObserver(()=>draw(compare(data,state))).observe(svg);
}
try {
  const response=await fetch('./april.csv',{credentials:'omit'});
  if(!response.ok)throw Error();
  init(readCSV(await response.text()));
} catch {
  set('loading','The saved readings could not load. Open the CSV or the Field Note below.');
}
