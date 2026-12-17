import {$,el,get,link} from '../shared.mjs';
import {inventory,compare,download,revision} from './model.mjs';

const value=(n,places=1)=>(n/10).toFixed(places);
const signed=n=>(n>0?'+':n<0?'−':'')+value(Math.abs(n));
const label=id=>id==='canada'?'Canada · all sectors':data.labels.get(id);
const phrase=(n,d)=>n>0?'up '+value(n,d):n<0?'down '+value(-n,d):'unchanged';
let data;

function svgNode(parent,tag,attributes,text){
  const node=document.createElementNS('http://www.w3.org/2000/svg',tag);
  for(const [k,v] of Object.entries(attributes))node.setAttribute(k,v);
  if(text!=null)node.textContent=text;
  parent.append(node);
  return node;
}

let current;
function graph(){
  if(!current)return;
  const {focus,points,peak,low}=current;
  const container=$('graph'), w=Math.max(230,container.clientWidth), h=w>520?228:182;
  const start=points[0].year,end=points.at(-1).year;
  const margin=51, width=w-margin-19, top=14,bottom=h-32;
  const step=(peak.value-low.value)/3||1;
  const base=10**Math.floor(Math.log10(step));
  const tick=Math.max(1,Math.ceil(step/base)*base);
  const min=Math.max(0,Math.floor(low.value/tick)*tick);
  const max=Math.max(min+tick,Math.ceil(peak.value/tick)*tick);
  const x=y=>margin+(y-start)/(end-start)*width;
  const y=v=>bottom-(v-min)/(max-min)*(bottom-top);
  container.replaceChildren();
  const svg=svgNode(container,'svg',{viewBox:'0 0 '+w+' '+h,role:'img',
    'aria-label':focus.name+' · '+start+' to '+end+' trend in megatonnes of CO₂ equivalent. Yearly figures follow in the table.'});
  for(let i=min;i<=max;i+=tick){
    svgNode(svg,'line',{x1:margin,x2:w-19,y1:y(i),y2:y(i),class:'grid'});
    svgNode(svg,'text',{x:margin-9,y:y(i)+4,'text-anchor':'end'},value(i,i%10?1:0));
  }
  const paths=points.map(p=>x(p.year)+','+y(p.value));
  svgNode(svg,'polyline',{points:paths.join(' '),class:'line'});
  let prior=0;
  for(const p of points){
    const edge=p.year===start||p.year===end;
    const dot=svgNode(svg,'circle',{cx:x(p.year),cy:y(p.value),r:edge?4.3:2.5,class:edge?'edge':'point'});
    svgNode(dot,'title',{},p.year+' · '+value(p.value,focus.id==='canada'?0:1)+' Mt CO₂e');
    if(edge||(p.year%5===0&&x(p.year)-prior>46&&x(end)-x(p.year)>46)){
      svgNode(svg,'text',{x:x(p.year),y:h-7,'text-anchor':'middle'},p.year);
      prior=x(p.year);
    }
  }
}

function comparison(result,from,to){
  const {items,total,sectorChange}=result;
  const size=Math.max(1,...items.map(r=>Math.abs(r.change)));
  $('drivers').textContent='Canada · '+from+' to '+to;
  const declines=items.filter(r=>r.change<0), increases=items.filter(r=>r.change>0);
  const explanation=['National emissions '+(total.change===0?'were unchanged.':
    (total.change>0?'rose by ':'fell by ')+value(Math.abs(total.change),0)+' Mt.')];
  if(declines.length)explanation.push('Largest decrease in '+declines[0].name.toLowerCase()+' ('+signed(declines[0].change)+' Mt).');
  if(increases.length)explanation.push('Largest increase in '+increases.at(-1).name.toLowerCase()+' ('+signed(increases.at(-1).change)+' Mt).');
  $('explanation').textContent=explanation.join(' ');
  $('sectors').replaceChildren(...items.map(r=>{
    const line=el('div',null,'row'),btn=el('button',r.name);
    btn.setAttribute('aria-pressed',String(result.focus.id===r.id));
    btn.onclick=()=>{$('series').value=r.id;render();$('series').focus()};
    const bar=el('div',null,'bar'),fill=el('i',null,r.change<0?'cut':'gain');
    bar.setAttribute('aria-hidden','true');
    fill.style.width=(Math.abs(r.change)*50/size)+'%';bar.append(fill);
    const pair=el('span',value(r.first)+' → '+value(r.last),'pair');
    pair.setAttribute('aria-label',from+' '+value(r.first)+' to '+to+' '+value(r.last));
    line.append(btn,pair,bar,el('strong',signed(r.change)));
    return line;
  }));
  $('rounding').textContent='Combined sector change of '+signed(sectorChange)+' Mt. The national total is rounded independently to the nearest whole megatonne, so its change can differ slightly.';
}

function revisions(result,from,to,id){
  const years=result.points.filter(r=>data.reports(r.year)>1);
  const target=years.at(-1)?.year;
  $('review').hidden=!target;
  $('report-note').textContent=target?
    (target===to?'':'Only one report covers '+to+'. ')+
    'You can compare '+data.reports(target)+' saved reports for '+target+' to check whether the estimate changed.':
    'Only one report is saved for each year in this range.';
  if(target){
    $('review').href=revision(data,target,id);
    $('review').textContent='Compare '+target+' estimates for '+result.focus.name+' →';
  }
  $('caption').textContent=result.focus.name+' · '+data.report+' inventory';
  $('values').replaceChildren(...result.points.map(({year,value:n})=>{
    const tr=el('tr'),th=el('th',year),td=el('td'),href=revision(data,year,id);
    th.scope='row';
    if(href){
      const a=link(data.reports(year)+' editions',href);
      a.setAttribute('aria-label','Compare '+year+' estimates in '+data.reports(year)+' reports');td.append(a);
    }else td.textContent='One report';
    tr.append(th,el('td',value(n,id==='canada'?0:1)),td);
    return tr;
  }));
  $('archive').href='../?'+new URLSearchParams({drawer:'caemissions',id,from:from+'-01',to:to+'-01'})+'#explore';
}

function render(notice=''){
  const from=Number($('from').value),to=Number($('to').value),id=$('series').value;
  current=compare(data,from,to,id);
  const {focus,peak,low}=current;
  history.replaceState(null,'','?'+new URLSearchParams({from,to,id})+location.hash);
  $('notice').textContent=notice;
  for(const b of $('presets').children)b.setAttribute('aria-pressed',String(b.value===from+'-'+to));
  $('report').textContent=data.report+' report · '+from+' to '+to+' · Mt CO₂e';
  $('title').textContent=label(id);
  const d=id==='canada'?0:1;
  const pct=Math.abs(focus.percent);
  const percent=focus.percent==null||!focus.change?'':' ('+(pct<.05?'<0.1':pct.toFixed(1))+'%)';
  $('change').replaceChildren(el('strong',value(focus.first,d)+' → '+value(focus.last,d)),
      el('span',focus.change?phrase(focus.change,d)+' Mt'+percent:'unchanged'));
  $('range').textContent=peak.value===low.value?'Same estimate in each selected year.':
    'High of '+value(peak.value,d)+' Mt in '+peak.year+' · Low of '+value(low.value,d)+' Mt in '+low.year;
  graph();comparison(current,from,to);revisions(current,from,to,id);
}

function setup(about,index){
  const years=data.years,first=years[0],last=years.at(-1),query=new URLSearchParams(location.search);
  const from=$('from'),to=$('to'),series=$('series');
  years.slice(0,-1).forEach(y=>from.add(new Option(y,y)));
  years.slice(1).forEach(y=>to.add(new Option(y,y)));
  for(const k of ['canada',...Array.from(data.labels.keys()).filter(k=>k!=='canada')])
    series.add(new Option(label(k),k));
  series.value=data.labels.has(query.get('id'))?query.get('id'):'canada';
  const end=Number(query.get('to')),begin=Number(query.get('from'));
  to.value=years.includes(end)&&end>first?end:last;
  from.value=years.includes(begin)&&begin<to.value?begin:to.value>2005?2005:first;
  const adjusted=['from','to','id'].some(k=>query.has(k)&&query.get(k)!==(k==='id'?series:$(k)).value);
  for(const [year,name] of [[first,'All years'],[2005,'Since 2005'],[2019,'Since 2019'],[last-1,'Last two years']]){
    const b=el('button',name);b.value=year+'-'+last;
    b.onclick=()=>{from.value=year;to.value=last;render()};
    $('presets').append(b);
  }
  from.onchange=()=>{
    if(Number(from.value)>=Number(to.value)){to.value=Number(from.value)+1;render('The end moved to the next emissions year.')}
    else render();
  };
  to.onchange=()=>{
    if(Number(to.value)<=Number(from.value)){from.value=Number(to.value)-1;render('The start moved to the previous emissions year.')}
    else render();
  };
  series.onchange=()=>render();
  $('copy').onclick=async()=>{
    try{await navigator.clipboard.writeText(location.href);$('notice').textContent='Comparison link copied.'}
    catch{$('notice').textContent='Copy the address from your browser to share this comparison.'}
  };
  $('download').onclick=()=>{
    const a=el('a'),body=download(data,Number(from.value),Number(to.value));
    a.download='canada-ghg-'+from.value+'-'+to.value+'-report-'+data.report+'.csv';
    a.href=URL.createObjectURL(new Blob([body],{type:'text/csv;charset=utf-8'}));
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
  };
  $('checked').textContent='Checked '+index.checked.slice(0,10)+' · '+first+'–'+last+' emissions · '+data.report+' report.'+
      (index.errors?.length?' Latest check failed. Using the previous successful download.':'');
  $('credit').textContent=about.attribution;
  for(const [id,url] of [['national',data.national],['sector-data',data.source]]){
    $(id).href=url;$(id).hidden=false;
  }
  $('viewer').hidden=false;
  render(adjusted?'This link included an unavailable selection. Check the years and sector.':'');
  $('loading').hidden=true;
  new ResizeObserver(graph).observe($('graph'));
}

async function start(){
  const base='../data/caemissions/';
  const [about,index]=await Promise.all(['about.json','index.json'].map(k=>get(base+k)));
  const files=[...new Set(Object.values(index.latest).map(e=>e.file))];
  if(files.some(f=>!/^\d{4}s\.json$/.test(f)))throw Error('Unrecognized archive');
  data=inventory(about,index,await Promise.all(files.map(f=>get(base+f))));
  setup(about,index);
}
start().catch(()=>{
  $('viewer').hidden=true;$('loading').hidden=false;
  $('loading').textContent='The inventory files could not be verified. Reload or open the federal tables below.';
});
