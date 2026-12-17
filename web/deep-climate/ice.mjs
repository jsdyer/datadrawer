import { $, svg, get, download } from '../shared.mjs';
import { csv } from '../model.mjs';
import { MAX_AGE, settings, address, bounds, clamp, nearest, yearLabel, sign, cores, files, modern, maunaLink } from './model.mjs';

const gold = '#ffd285', mint = '#63e5de', pale = '#d6ebf7', grid = '#264663';
const text = (x,y,t,anchor='start',fill=pale,size=12) => svg('text', {x,y,fill,'font-size':size,'text-anchor':anchor},t);
const line = (x1,y1,x2,y2,stroke=grid,dash='') => svg('line',{x1,y1,x2,y2,stroke,'stroke-dasharray':dash});
const dot = (x,y,fill) => svg('circle',{cx:x,cy:y,r:4.7,fill,stroke:'#081f38','stroke-width':1.5});
const path = (points,color) => svg('path',{d:points,fill:'none',stroke:color,'stroke-linejoin':'round','stroke-width':1.6});
const fmtAge = x => x < 1 ? x.toFixed(2) : yearLabel(x);
const inWindow = (x,r) => x >= r.younger && x <= r.older;
const left = 44, right = 15;
const xAt = (age, w, r) => left+(r.older-age)/r.span*(w-left-right);
const axes = {
  gas:{color:gold, ticks:[160,220,280,340], title:'CO₂ · parts per million'},
  ice:{color:mint, ticks:[-12,-6,0,6], title:'Dome C · °C relative to baseline'}
};
const yAt = (value,top,height,ticks) => top + height*(ticks.at(-1)-value)/(ticks.at(-1)-ticks[0]);

function graph(record, range) {
  const node=$('plot'), w=Math.max(node.clientWidth,215), h=w<480 ? 258 : 306;
  node.setAttribute('viewBox','0 0 '+w+' '+h);
  const height=(h-104)/2;
  const frame=svg('g'), marks=svg('g');
  const ticks=w<490 ? 2 : 4;
  for(let i=0;i<=ticks;i++){
    const age=range.older-i*range.span/ticks, x=xAt(age,w,range);
    frame.append(line(x,33,x,h-38),text(x,h-12,yearLabel(age),i===ticks?'end':i===0?'start':'middle'));
  }
  const groups=[];
  for(const [key,top] of [['gas',33],['ice',83+height]]){
    const axis=axes[key];
    const y=v=>yAt(v,top,height,axis.ticks);
    frame.append(text(left,top-12,axis.title,'start',axis.color,w<365?11:13));
    for(const v of axis.ticks){
      frame.append(text(left-7,y(v)+4,v,'end'),line(left,y(v),w-right,y(v),v===0?'#91aabc':grid,v===0?'5 4':''));
    }
    const points=record[key].filter(row=>inWindow(row.x,range));
    const data=points.map((r,i)=>(i?'L':'M')+xAt(r.x,w,range).toFixed(2)+' '+y(r.value).toFixed(2)).join(' ');
    if(points.length<65)for(const r of points)frame.append(svg('circle',{cx:xAt(r.x,w,range),cy:y(r.value),r:2.2,fill:axis.color}));
    frame.append(path(data,axis.color));
    groups.push({key,y,top,axis});
  }
  node.replaceChildren(frame,marks);
  return (age,pin)=>{
    marks.replaceChildren();
    for(const a of [pin,age]){
      if(a===null || !inWindow(a,range))continue;
      const x=xAt(a,w,range);
      for(const {key,y,top,axis} of groups){
        const row=nearest(record[key],a);
        marks.append(line(x,top-2,x,top+height+2,a===age?'#fff':'#aacde3',a===age?'':'5 4'));
        if(inWindow(row.x,range))marks.append(dot(xAt(row.x,w,range),y(row.value),a===age?'white':axis.color));
      }
    }
  };
}

function selectedAddress(state){
  const url=new URL(address(state),location.href);
  const requested=new URLSearchParams(location.search).get('year');
  if(requested && /^\d{4}$/.test(requested))url.searchParams.set('year',requested);
  return url.href;
}

function iceCore(doc){
  const record=cores(doc), state=settings(location.search);
  const range=$('cursor'), plot=$('plot');
  $('ready').hidden=false;
  $('loading').hidden=true;
  let mark;
  const draw=()=>{
    const r=state.range;
    range.min=-r.older; range.max=-r.younger;
    // Keep exact years reachable using the keyboard and the jump field.
    range.step='1';
    for(const b of document.querySelectorAll('[data-span]'))b.setAttribute('aria-pressed',String(Number(b.dataset.span)===r.span));
    mark=graph(record,r);
  };
  const pair=age=>[nearest(record.gas,age),nearest(record.ice,age)];
  const render=()=>{
    const {age,pin}=state;
    const [gas,ice]=pair(age);
    $('time').textContent=yearLabel(age)+' years before 1950';
    range.value=-age;range.setAttribute('aria-valuetext',$('time').textContent);
    $('age').value=age;
    $('gas-value').textContent=gas.value.toFixed(2)+' ppm';
    $('ice-value').textContent=sign(ice.value)+' °C';
    $('gas-age').textContent='Gas age ≈ '+fmtAge(gas.x)+' BP';
    $('ice-age').textContent='Ice age ≈ '+fmtAge(ice.x)+' BP';
    $('gas-detail').textContent='At a reported gas age of '+gas.x+' years BP, CO₂ measured '+gas.value.toFixed(2)+' ± '+gas.sigma.toFixed(2)+' ppm.';
    $('ice-detail').textContent='Dome C sample '+ice.id+' starts at '+ice.depth.toFixed(2)+' m depth. Its estimated ice age is '+ice.x+' years BP. '+
      (ice.isotope===null?'The archive supplies a temperature estimate but no isotope reading here.':'Deuterium ratio (δ²H) is '+ice.isotope+'‰ relative to VSMOW, the water reference standard.');
    $('compare').hidden=pin===null;
    $('pin').textContent=pin===null?'Pin for comparison':'Remove pin';
    if(pin!==null){
      const [oldGas,oldIce]=pair(pin);
      $('pin-title').textContent='Pinned · '+yearLabel(pin)+' BP'+(inWindow(pin,state.range)?'':' · outside zoom');
      $('difference').textContent=age===pin?'Pick a different age to compare against this one.':
        'Selected minus pinned · '+sign(gas.value-oldGas.value)+' ppm CO₂ and '+sign(ice.value-oldIce.value)+' °C at Dome C.';
      $('pair').textContent='Pinned readings · '+oldGas.value.toFixed(2)+' ppm at '+fmtAge(oldGas.x)+' BP and '+sign(oldIce.value)+' °C at '+fmtAge(oldIce.x)+' BP.';
    }
    mark(age,pin);
    $('copy').textContent='';
  };
  function sync(){history.replaceState(null,'',selectedAddress(state));}
  const jump=age=>{
    state.age=age;
    if(!inWindow(age,state.range)){
      state.range=bounds(age,state.range.span);draw();
    }
    render();sync();
  };
  range.oninput=()=>{state.age=-Number(range.value);render()};
  range.onchange=sync;
  $('go').onsubmit=event=>{event.preventDefault();jump(Number($('age').value))};
  $('pin').onclick=()=>{state.pin=state.pin===null?state.age:null;render();sync()};
  $('switch').onclick=()=>{const age=state.pin;state.pin=state.age;jump(age)};
  for(const b of document.querySelectorAll('[data-age]'))b.onclick=()=>jump(Number(b.dataset.age));
  for(const b of document.querySelectorAll('[data-span]'))b.onclick=()=>{
    state.range=bounds(state.age, Number(b.dataset.span));draw();render();sync();
  };
  plot.onclick=event=>{
    const box=plot.getBoundingClientRect();
    const fraction=clamp((event.clientX-box.left-left)/(box.width-left-right),0,1);
    jump(Math.round(state.range.older-fraction*state.range.span));
  };
  $('share').onclick=async()=>{
    const url=selectedAddress(state);
    try{await navigator.clipboard.writeText(url);$('copy').textContent='Link copied.'}
    catch{$('copy').textContent=url}
  };
  for(const kind of ['gas','ice']){
    const button=$(kind+'-csv'), src=doc[kind];
    button.disabled=false;
    button.onclick=()=>{
      const labels=kind==='gas'?['gas_age_years_before_1950','co2_ppm','co2_sigma_ppm']:
        ['sample','depth_top_metres','ice_age_years_before_1950','deuterium_per_mil_vsmow','temperature_change_celsius_vs_last_1000_years'];
      const rows=[labels.concat(['dataset_doi','accessed_utc']),...src.rows.map(row=>row.concat([src.source.doi,doc.checked]))];
      download('antarctic-'+kind+'-'+src.source.study+'.csv',csv(rows),'text/csv;charset=utf-8');
    };
  }
  $('review').textContent='NOAA National Centers for Environmental Information · World Data Service for Paleoclimatology. Accessed '+
    doc.checked+'. The downloads contain '+yearLabel(doc.gas.count)+' composite gas readings and '+yearLabel(doc.ice.count)+' temperature estimates across '+yearLabel(doc.ice.rows.length)+' ice samples.';
  draw();render();
  new ResizeObserver(()=>{draw();render()}).observe(plot);
}

async function air(){
  const index=await get('../data/co2/index.json');
  const all=await Promise.all(files(index).map(f=>get('../data/co2/'+f)));
  const annual=modern(index,all);
  const slider=$('years'),plot=$('modern-plot'),first=annual[0].year,last=annual.at(-1).year;
  const low=Math.floor(Math.min(...annual.map(r=>r.value))/25)*25;
  const high=Math.ceil(Math.max(...annual.map(r=>r.value))/25)*25;
  $('recent').hidden=false;
  const year=new URLSearchParams(location.search).get('year');
  slider.min=first;slider.max=last;slider.value=annual.some(r=>String(r.year)===year)?year:last;
  $('modern-status').textContent=first+'–'+last+' · '+annual.length+' annual means · Last successful check '+index.checked.slice(0,10)+'.'+
    (index.errors?.length?' A newer check failed. Showing the previous verified readings.':'');
  function render(){
    const current=annual[Number(slider.value)-first];
    const w=Math.max(plot.clientWidth,190),h=145;
    const x=year=>32+(year-first)/(last-first)*(w-42), y=n=>12+(high-n)/(high-low)*(h-40);
    plot.setAttribute('viewBox','0 0 '+w+' '+h);plot.replaceChildren();
    for(const n of [low,(high+low)/2,high]){
      plot.append(text(28,y(n)+4,n,'end'),line(32,y(n),w-10,y(n)));
    }
    plot.append(text(x(first),h-7,first),text(x(last),h-7,last,'end'));
    plot.append(path(annual.map((r,i)=>(i?'L':'M')+x(r.year)+' '+y(r.value)).join(' '),gold));
    plot.append(line(x(current.year),12,x(current.year),h-28,pale,'4 3'),dot(x(current.year),y(current.value),gold));
    $('year').textContent=current.year+' mean';$('annual').textContent=current.value.toFixed(2)+' ppm';
    $('sigma').textContent=current.detail;
    slider.setAttribute('aria-valuetext',current.year+' · '+$('annual').textContent);
    $('mauna').href=maunaLink(first,current.year);
    $('mauna').textContent='Open CO₂ archive through '+current.year+' →';
  }
  slider.oninput=()=>{
    render();
    const url=new URL(location.href);url.searchParams.set('year',slider.value);
    history.replaceState(null,'',url);
    $('copy').textContent='';
  };
  render();new ResizeObserver(render).observe(plot);
}
get('./records.json').then(iceCore).catch(()=>{
  $('ready').hidden=true;$('loading').hidden=false;
  $('loading').textContent='The ice-core records could not be verified. Reload to try again or open the original sources below.';
});
air().catch(()=>{
  $('recent').hidden=true;
  $('modern-status').textContent='The annual archive could not be verified. Open the original series below.';
});
