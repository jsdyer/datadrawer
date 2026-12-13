import {spring, camping, melt, votes, waves, beach, wells, number, dateLabel} from './pair-model.mjs';

const charts={
  spring:[spring,'../data/paired/springdates.json','/springclock/'],
  camps:[camping,'../data/paired/campdays.json','/campcalendar/weekends/'],
  peaks:[melt,'../data/paired/fraserpeaks.json','/snowcourses/'],
  voting:[votes,'/ballothistory/data/boundaries.json','/ballothistory/boundaries/'],
  height:[waves,'/buoybench/data/waves.json','/buoybench/#waves'],
  samples:[beach,'/beachsheet/data/rain.json','/beachsheet/rain/'],
  layers:[wells,'/welllayers/data/logs.json','/welllayers/']
};
const cache=new Map();
const box=document.querySelector('#pair-display');
const tabs=[...document.querySelectorAll('#pair-tabs a')];
const el=(tag,text,cls)=>{
  const x=document.createElement(tag);
  if(text!==undefined) x.textContent=text;
  if(cls) x.className=cls;
  return x;
};
function link(text,path) {
  const a=el('a',text);
  a.href=path;
  return a;
}
function csv(model,rows) {
  const unit=model.format===dateLabel?'Calendar day (Jan 1 = 1, Feb 29 = 60)':model.unit;
  const fields=[['Comparison','Selection','Record',model.a,model.b,'Units','Record notes','Source'],
    ...rows.map(r=>[model.title,model.place,r.label,r.a,r.b,unit,r.note,model.credit])];
  const quote=v=>{
    const val=typeof v==='string' && /^\s*[=+@-]/.test(v)?"'"+v:String(v);
    return '"'+val.replaceAll('"','""')+'"';
  };
  return fields.map(line=>line.map(quote).join(',')).join('\r\n');
}
function read() {
  return Object.fromEntries(new URL(location.href).searchParams);
}
let ticket=0;
async function show(key,state=read(),moveFocus='') {
  if(!Object.hasOwn(charts,key)) return;
  const current=++ticket;
  const [model,source,tool]=charts[key];
  for(const a of tabs) {
    if(a.hash==='#'+key) a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  }
  if (!cache.has(key)) {
    box.replaceChildren(el('p','Opening the saved comparison…'));
    try {
      const response=await fetch(source,{credentials:'omit'});
      if (!response.ok) throw Error('No published snapshot');
      cache.set(key,await response.json());
    } catch {
      if(current===ticket) box.replaceChildren(el('p','The saved data did not load. Choose another comparison or open the source tool.'),link('Open the source tool',tool));
      return;
    }
  }
  if(current!==ticket) return;
  try {
    const spec=model(cache.get(key),state);
    const {rows,fields,format}=spec;
    if(!rows.length) throw Error('Empty selection');
    const params=Object.fromEntries(fields.map(f=>[f.key,f.value]));
    const header=el('div',undefined,'pair-header');
    header.append(el('div',spec.place,'pair-place'),el('h2',spec.title));
    const controls=el('div',undefined,'pair-controls');
    const sort=state.sort==='gap';
    const change=(name,v)=>{
      const query={...params,[name]:v};
      if(sort && name!=='sort') query.sort='gap';
      history.replaceState(null,'','?'+new URLSearchParams(query)+'#'+key);
      show(key,query,name);
    };
    for (const f of [...fields,{key:'sort',title:'Order',options:[['normal','In order'],['gap','Widest gaps first']],value:sort?'gap':'normal'}]) {
      const label=el('label',f.title);
      const picker=el('select');
      picker.name=f.key;
      for (const [v,name] of f.options) picker.add(new Option(name,v));
      picker.value=f.value;
      picker.onchange=()=>change(f.key,picker.value);
      label.append(picker);
      controls.append(label);
    }
    const points=rows.flatMap(r=>[r.a,r.b]);
    let lo=Math.min(...points), hi=Math.max(...points);
    if(lo===hi) {lo-=1;hi+=1;}
    if(sort) rows.sort((x,y)=>Math.abs(y.a-y.b)-Math.abs(x.a-x.b));
    const graph=el('div',undefined,'pair-graph'+(spec.wide?' wide':''));
    const keyline=el('div',undefined,'pair-key');
    keyline.append(el('span','● '+spec.a),el('span','◆ '+spec.b));
    const inspector=el('output',undefined,'pair-reader');
    inspector.setAttribute('aria-live','polite');
    const axis=el('div',undefined,'pair-row pair-axis');
    const span=el('span');
    span.append(el('span',format(lo)),el('span',format(hi)));
    axis.append(el('span','Select a row'),span,el('span','Gap'));
    const lines=el('div',undefined,'pair-lines');
    let active;
    function select(r,button,write=true) {
      if (active) active.setAttribute('aria-pressed','false');
      active=button;
      active.setAttribute('aria-pressed','true');
      inspector.replaceChildren(el('strong',r.label+' · ● '+format(r.a)+'   ◆ '+format(r.b)),
        el('span',r.note));
      if (write) {
        const q={...params,row:r.label};
        if (sort) q.sort='gap';
        history.replaceState(null,'','?'+new URLSearchParams(q)+'#'+key);
      }
    }
    const pct=n=>100*(n-lo)/(hi-lo)+'%';
    const selected=rows.find(r=>r.label===state.row)||rows[0];
    for (const r of rows) {
      const button=el('button',undefined,'pair-row');
      const track=el('span',undefined,'pair-track');
      track.setAttribute('aria-hidden','true');
      track.style.setProperty('--start',pct(r.a));
      track.style.setProperty('--end',pct(r.b));
      if (r.a===r.b) track.classList.add('same');
      if (spec.reference!==undefined) {
        const guide=el('i',undefined,'guide');
        guide.style.left=pct(spec.reference);
        track.append(guide);
      }
      track.append(el('i',undefined,'bridge'));
      button.type='button';
      button.setAttribute('aria-label',r.label+' · '+spec.a+' '+format(r.a)+' · '+spec.b+' '+format(r.b)+' · '+r.note);
      button.setAttribute('aria-pressed','false');
      button.append(el('span',r.label),track,el('span',number(Math.abs(r.b-r.a))+' '+(spec.unit==='days'?'d':spec.unit)));
      button.onclick=()=>select(r,button);
      lines.append(button);
      if(r===selected) select(r,button,false);
    }
    graph.append(keyline,inspector,axis,lines);
    const about=el('div',undefined,'pair-about');
    const links=el('div',undefined,'pair-links');
    for(const p of spec.links) links.append(link(...p));
    if(spec.archive) links.append(link('All records','../?drawer='+spec.archive+'#explore'));
    const download=el('button','Download CSV');
    download.onclick=()=>{
      const blob=URL.createObjectURL(new Blob(['\ufeff'+csv(spec,rows)],{type:'text/csv;charset=utf-8'}));
      const a=link('CSV',blob);
      a.download='coolcode-'+key+'.csv';
      a.click();
      setTimeout(()=>URL.revokeObjectURL(blob),2000);
    };
    links.append(download);
    about.append(el('p',spec.summary,'pair-fact'),el('p',spec.method),links,el('small',spec.credit));
    const panel=el('div',undefined,'pair-split');
    panel.append(graph,about);
    box.replaceChildren(header,controls,panel);
    if (state.row) lines.scrollTop=active.offsetTop;
    if (moveFocus) controls.querySelector('[name="'+moveFocus+'"]')?.focus({preventScroll:true});
  } catch {
    box.replaceChildren(el('p','There are no verified pairs for this view. Open the original records for coverage.'),link('Open the source tool',tool));
  }
}
function render() {
  const key=location.hash.slice(1);
  if(Object.hasOwn(charts,key)) show(key);
  else if(!box.querySelector('.pair-header')) show('spring',{});
}
for(const a of tabs) a.onclick=e=>{
  if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey||e.button!==0) return;
  e.preventDefault();
  history.pushState(null,'',location.pathname+a.hash);
  render();
};
window.addEventListener('hashchange',render);
render();
