import {key as monthKey, month as parseMonth, label as monthLabel, places, overlap, windowFor, matchName, rows, csv} from './model.mjs';
import {plot} from './chart.mjs';

const $ = id => document.getElementById(id);
const put = (id,str) => { $(id).textContent = str; };
const node = (tag, text, attrs={}) => Object.assign(document.createElement(tag),{textContent:text},attrs);
const link = (url, label) => node('a', label, {href:url});
const params = new URLSearchParams(location.search);
const homes = params.get('topic') === 'homes';
const world = params.get('topic')==='world';
const crops = params.get('topic')==='crops';
const annual = world || crops;
let harvest;
const key=annual?String:monthKey, label=annual?String:monthLabel, month=annual?(v=>/^\d{4}$/.test(v)?Number(v):NaN):parseMonth;
const step=annual?1:12;
let metric='lifecsv';
let points=false;
const comparisons = [
  ['under15','TZA','Children · Tanzania'], ['older65','JPN','Age 65+ · Japan'],
  ['manufacturing','VNM','Manufacturing · Vietnam'], ['annualcpi','TUR','Inflation · Türkiye'],
  ['remittances','PHL','Remittances · Philippines'], ['density','BGD','Density · Bangladesh'],
  ['poweraccess','ETH','Electricity · Ethiopia'], ['urban','OMN','Urban share · Oman'],
  ['annualcpi','IRN','Inflation · Iran'], ['manufacturing','THA','Manufacturing · Thailand'],
  ['density','PAK','Density · Pakistan'], ['under15','NGA','Children · Nigeria'],
  ['manufacturing','CHN','Manufacturing · China'], ['remittances','IDN','Remittances · Indonesia']
];
const topic = crops?'crops':world?'world':homes ? 'homes' : 'airports';
let defaults = world?['CAN','GBR']:homes ? ['E12000007','E08000003'] : ['5100','169'];
const root = crops?'/harvestcompare/':world?'../international/':homes ? '/housing-pulse/uk/' : '/planehere/airport-traffic/';
let source = homes ? '/housing-pulse/data/uk/AveragePrice.json' : root + 'data/traffic.json';
const selectors = [$('first'), $('second')];
let unit = homes ? 'average price' : 'movements';
const format = new Intl.NumberFormat('en-GB');
const pctFormat = new Intl.NumberFormat('en-GB',{maximumFractionDigits:1,signDisplay:'exceptZero'});
const amount = v => v===null ? 'No figure' : (homes?'£':'') + format.format(v);
const pct = v => v===null ? 'No figure' : pctFormat.format(v)+(points?' pp':'%');
const short = p => homes || annual ? p.name : p.name.split(',')[0];
let topicName = homes ? 'UK home prices' : 'Canadian airports';
const badge = i => node('b',i?'B':'A',{className:i?'cp-b':'cp-a'});
const userMonth = name => month(params.get(name));

let all, pair, dates, from, to, series, index;
let percent = params.get('view') !== 'amount';
let challenge = params.get('challenge') === '1';
$(topic).setAttribute('aria-current','page');
if (challenge) document.querySelector('.cp-grid').classList.add('shared-quiz');

function harvestControls(measures) {
  const {source,catalogue,crop,checked}=harvest;
  const ca=source==='ca';
  topicName=crop.name+' · '+measures[metric][0].toLowerCase();
  unit=measures[metric][1];
  $('harvest').hidden=false;
  $('region').value=source;
  for(const c of catalogue.crops) $('crop').add(new Option(c.name,c.id,false,c.id===crop.id));
  for(const [id,[name]] of Object.entries(measures)) $('harvestMetric').add(new Option(name,id,false,id===metric));
  $('region').onchange=()=>{location.search=new URLSearchParams({topic,source:$('region').value});};
  $('crop').onchange=$('harvestMetric').onchange=()=>{
    const next=new URLSearchParams(location.search);
    next.set('crop',$('crop').value);
    next.set('metric',$('harvestMetric').value);
    next.set('source',source);
    next.delete('challenge');
    location.search=next;
  };
  const shortcuts=$('shortcuts');
  shortcuts.append(link('?topic=crops&source=fao&crop=656&a=21&b=238&metric=production&from=2000&to=2024&challenge=1','Guess coffee growth · Brazil or Ethiopia?'),
    document.createElement('br'),link('?topic=crops&source=ca&crop=16&a=10&b=11&metric=yield','Canola yields · Saskatchewan and Alberta'));
  put('amount',measures[metric][0]);
  $('cursor').setAttribute('aria-label','Inspect a harvest year');
  put('coverage',all.length+' places with at least two figures. Pick two with years in common.');
  put('more','Compare harvests and rankings');
  put('meaning','Production counts tonnes harvested. Yield divides tonnes by harvested hectares. More land can mean a larger crop even when each hectare produces less. The challenge compares percentage changes between years with figures for both places.');
  put('dates','Source edition '+catalogue.edition+' · Checked '+checked+'. '+(ca?'Estimates can be revised. Canada includes the provinces.':'Coverage varies by crop. Some records are regional totals, estimates or historical territories.'));
  put('credit',ca?
    'Adapted from Statistics Canada, table 32-10-0359-01, Estimated areas, yield, production, average farm price and total farm value of principal field crops, '+catalogue.first+'–'+catalogue.last+'. This does not constitute an endorsement by Statistics Canada of this product.':
    'FAO. '+catalogue.edition.slice(0,4)+'. FAOSTAT, Crops and livestock products. Accessed '+checked+'. Adapted by CoolCode under CC BY 4.0.');
  $('sources').append(...(ca?
    [link('https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3210035901','Statistics Canada table'),link('https://www.statcan.gc.ca/en/terms-conditions/open-licence','Statistics Canada Open Licence')]:
    [link('https://www.fao.org/faostat/en/#data/QCL','FAOSTAT QCL'),link('https://creativecommons.org/licenses/by/4.0/','CC BY 4.0')]),
    link(root,'Harvest Compare'),link('../tool-apis/?scope=notes&apiQuery=harvestcompare','Source details'));
}

function explain(data) {
  if(world){
    unit=data.unit;
    topicName=data.name;
    if(points) {
      put('percent','Change (pp)');
      document.querySelector('#game p').textContent='Choose the larger increase in percentage points. If both fell, choose the smaller drop.';
    }
    put('coverage', all.length+' economies and regional groups · '+unit+'. Choose two with dates in common.');
    put('amount','Values');
    $('cursor').setAttribute('aria-label','Inspect a year');
    put('more','Indicator details ↗');
    put('meaning',data.notes);
    put('dates','Source checked '+data.checked.slice(0,10)+(points?'. A rise from 50% to 60% is 10 percentage points (pp). Select Values to see the original percentages.':'. Relative change divides the difference by the starting value. For example, a rise from 50% to 60% is a 20% increase, or 10 percentage points. Both starting values must be positive.'));
    put('credit','World Bank · '+data.indicator+' · '+data.terms);
    $('sources').append(link(data.url,'Indicator and definitions'),link('../?view=archive&drawer='+metric,'Open the archive'),link('../chart-apis/?apiQuery=World%20Bank','See the API'));
    $('more').href=data.url;
    const picker=node('select','',{id:'idea'});
    picker.add(new Option('Choose a Canadian comparison…',''));
    for(const [id,code,text] of comparisons)
      picker.add(new Option(text,'?topic=world&metric='+id+'&a=CAN&b='+code+'&view=amount'));
    picker.onchange=()=>{if(picker.value)location.search=picker.value;};
    const heading=node('label','Try a question');
    heading.append(picker);
    $('shortcuts').append(heading,link('?topic=world&metric=internet&a=KEN&b=IND','Kenya and India · internet use'));
    return;
  }
  if(homes){
    $('shortcuts').append(link('?topic=homes&a=S12000049&b=S12000036','Glasgow and Edinburgh'),document.createElement('br'),link('/housing-pulse/international/','Vancouver and Glasgow · new builds ↗'));
    $('search').placeholder='Try Scotland or Edinburgh';
  }
  put('coverage',all.length+' '+(homes?'UK areas':'Canadian airports')+' · Choose months both report.');
  put('amount',homes?'Prices (£)':'Movements');
  put('more',homes?'Open Housing Pulse':'Open Plane Here');
  const refs = $('sources');
  if (homes) {
    put('meaning','The UK House Price Index estimates an average home price in pounds. Prices are in the money of the time, without adjustments for inflation or seasonality. Recent figures are provisional. Northern Ireland repeats a price within each quarter.');
    put('dates','UK HPI edition for '+label(month(data.edition))+'. Earlier estimates use historical series before 1995 in England and Wales, 2004 in Scotland and 2005 in Northern Ireland.');
    put('credit',data.credit);
    refs.append(link(data.source,'UK HPI source CSV'), link('https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/','Open Government Licence v3.0'));
  } else {
    put('meaning','An airport movement can be a takeoff, a landing or a local training manoeuvre such as a touch-and-go. The figures count activity, so the same aircraft can appear many times. Compare the same month across years to reduce seasonal effects.');
    put('dates','Monthly coverage from '+label(month(data.months[0]))+' to '+label(month(data.months.at(-1)))+'. Checked '+data.checked_at.slice(0,10)+'. Reporting varies by airport.');
    put('credit','Adapted from Statistics Canada, Table 23-10-0296-01. This does not constitute an endorsement by Statistics Canada of this product.');
    refs.append(link(data.source,'Statistics Canada table'), link(data.download,'Source CSV (ZIP)'), link('https://www.statcan.gc.ca/en/terms-conditions/open-licence','Statistics Canada Open Licence'));
  }
  refs.append(link(source,'Monthly data (JSON)'));
}

function address(quiz) {
  const q = new URLSearchParams({topic,a:pair[0].id,b:pair[1].id,from:key(from),to:key(to)});
  if (annual) q.set('metric',metric);
  if (crops) { q.set('source',harvest.source); q.set('crop',harvest.crop.id); }
  if (quiz) q.set('challenge','1');
  if (!percent || points) q.set('view',percent?'change':'amount');
  if (!quiz && series[index].n!==to) q.set('at',key(series[index].n));
  return '?'+q;
}
function links() {
  $('challenge').href = address(true);
  $('share').href = address(false);
  history.replaceState(null,'',address(challenge));
  if(crops){
    $('more').href=root+'#'+new URLSearchParams({source:harvest.source,crop:harvest.crop.id,metric,a:pair[0].id,b:pair[1].id,year:series[index].n});
    return;
  }
  if(world)return;
  const current = key(series[index].n);
  const extra = homes ? {metric:'AveragePrice',mode:'level',span:'all',end:key(to)} : {metric:'total'};
  $('more').href = root+'?'+new URLSearchParams({a:pair[0].id,b:pair[1].id,...extra,month:current});
}

function draw() {
  if (!challenge && series) plot($('lines'),series,index,percent,homes,label,points);
}
function inspect() {
  const {n,amounts,changes} = series[index];
  put('cursor-date',label(n));
  const cards = pair.map((p,i)=>{
    const card = node('article','');
    card.append(node('b',(i?'B · ':'A · ')+short(p)),node('strong',percent?pct(changes[i]):amount(amounts[i])+(points&&amounts[i]!==null?'%':'')+(crops&&amounts[i]!==null?' '+({yield:'t/ha',production:'t',area:'ha'})[metric]:'')),
      node('small',(i?'Dashed':'Solid')+' · '+amount(series[0].amounts[i])+' → '+amount(amounts[i])+
        (percent || changes[i]===null?'':' ('+pct(changes[i])+')')));
    if(crops && p.notes[n-p.start]) card.append(node('small',p.notes[n-p.start]));
    return card;
  });
  $('cards').replaceChildren(...cards);
  const description = label(n)+'. '+pair.map((p,i) => short(p)+' '+amount(amounts[i])+', '+pct(changes[i])).join('. ');
  $('cursor').setAttribute('aria-valuetext',description);
  $('lines').setAttribute('aria-label',(percent?'Change since '+label(from):unit)+'. '+description);
  $('amount').setAttribute('aria-pressed',String(!percent));
  $('percent').setAttribute('aria-pressed',String(percent));
  links();
  draw();
}

function render(guess=null) {
  $('game').hidden = !challenge;
  $('result').hidden = challenge;
  $('verdict').hidden = guess===null;
  document.querySelector('.cp-jump a').textContent=challenge?'Go to the question':'Skip to results';
  put('guess',challenge?'Show chart':'Let me guess');
  put('range',topicName+(annual?' · '+unit:'')+' · '+label(from)+' – '+label(to));
  const quantity=crops?({yield:'yield',production:'production',area:'harvested area'})[metric]:
    homes?'home prices':world?'':'aircraft movements';
  put('question',points?'Which place had the larger change in percentage points?':'Which place had the higher percentage change'+(quantity?' in '+quantity:'')+'?');
  if (challenge) {
    $('cards').replaceChildren();
    $('lines').replaceChildren();
    put('headline','');
    $('answers').replaceChildren(...pair.map((p,i)=>{
      const btn = node('button','');
      btn.append(badge(i),p.name);
      btn.onclick = () => { challenge=false; render(i); $('question').focus({preventScroll:true}); };
      return btn;
    }));
    links();
    return;
  }
  const [a,b] = series.at(-1).changes;
  const tie = Math.abs(a-b)<1e-9;
  const winner = a>b ? 0:1;
  const showPct = n => !tie && pct(a)===pct(b) ? n.toFixed(3)+(points?' pp':'%') : pct(n);
  put('headline', tie ? 'Both changed by '+pct(a)+'.' :
    short(pair[winner])+(Math.max(a,b)<0?' had the smaller percentage drop':' had the higher percentage change')+' over this period. '+
    short(pair[0])+' '+showPct(a)+' vs '+short(pair[1])+' '+showPct(b)+'.');
  if(points) {
    const change = n => pctFormat.format(n)+' pp';
    put('headline',pair.map((p,i)=>short(p)+' '+change(i?b:a)).join(' · ')+
      (tie?' · Same change.':' · '+short(pair[winner])+(Math.max(a,b)<0?' fell less.':Math.max(a,b)===0?' held steady.':' rose more.')));
  }
  put('verdict',guess===null?'':tie?'It’s a tie. Both choices count.':guess===winner?'You got it!':points?'The other place had the larger change in points.':'The other place had the higher percentage change.');
  inspect();
}

function feedback(str='') {
  $('feedback').hidden = !str;
  put('feedback',str);
}
function setDates(start,end,at) {
  from=start; to=end;
  const available = (id,months,current) => {
    $(id).replaceChildren(...months.map(m=>new Option(label(m),key(m),false,m===current)));
  };
  available('from',dates.starts.filter(n=>n<to),from);
  available('to',dates.ends.filter(n=>n>from),to);
  $('one').disabled = !dates.starts.includes(to-step);
  $('five').disabled = !dates.starts.includes(to-step*5);
  series = rows(pair,from,to,points);
  index = at>=from && at<=to ? at-from : to-from;
  $('cursor').max = String(to-from);
  $('cursor').value = String(index);
  render();
}
function select(next, start, end, at) {
  const shared = overlap(next,points);
  const window = windowFor(shared,start,end,step);
  if (!window) return false;
  pair=next; dates=shared;
  selectors.forEach((select,i) => {
    select.value = pair[i].id;
    for (const option of select.options) option.disabled = option.value===pair[1-i].id;
  });
  const moved = Number.isFinite(end) && end!==window[1] || Number.isFinite(start) && start!==window[0];
  feedback(moved?'Dates adjusted to periods available for both places.':'');
  if (moved) challenge=false;
  setDates(...window,at);
  return true;
}
function pick(p,i) {
  const next = pair.slice();
  if (p===pair[1-i]) next.reverse();
  else next[i]=p;
  if (!select(next,from,to)) {
    selectors[i].value = pair[i].id;
    feedback('This pair has too little overlap. Try a different place.');
  }
}
function find() {
  const term = $('search').value;
  const results = all.filter(p=>matchName(p,term)).map(p=>{
    const row = node('div','');
    row.append(node('span',p.name));
    for (const i of [0,1]) {
      const btn = node('button',i?'B':'A');
      btn.setAttribute('aria-label','Set '+(i?'B':'A')+' to '+p.name);
      btn.onclick = () => {
        pick(p,i);
        $('finder').open=false;
        selectors[i].focus({preventScroll:true});
      };
      row.append(btn);
    }
    return row;
  });
  $('matches').replaceChildren(...(results.length ? results : [node('p','No matches. Try a shorter name.')]));
}
function download() {
  const text = csv(series,pair,homes,crops?topicName+' ('+unit+')':world?unit:'',points,world?$('credit').textContent+' '+$('more').href:'');
  const output = crops ? text.split('\r\n').map((line,i)=>{
    const quote=v=>'"'+v.replaceAll('"','""')+'"';
    const fields=i?[...pair.map(p=>p.notes[series[i-1].n-p.start]),$('credit').textContent+' '+$('sources').querySelector('a').href]:['A source notes','B source notes','Source'];
    return line+','+fields.map(quote).join(',');
  }).join('\r\n'):text;
  const url = URL.createObjectURL(new Blob([output],{type:'text/csv;charset=utf-8'}));
  const a = link(url,'');
  a.download='data-drawer-'+topic+'-'+key(from)+'-'+key(to)+'.csv';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(url),1500);
}
function bind() {
  $('question').tabIndex=-1;
  selectors.forEach((s,i)=>{
    s.replaceChildren(...all.map(p=>new Option(p.name,p.id)));
    s.onchange=()=>pick(all.find(p=>p.id===s.value),i);
  });
  $('finder').ontoggle=()=>{ if ($('finder').open) { find(); $('search').focus(); } };
  $('search').oninput=find;
  for (const id of ['from','to']) $(id).onchange=()=>{
    feedback(); setDates(month($('from').value),month($('to').value));
  };
  for (const [id,duration] of [['one',step],['five',step*5],['all',0]]) $(id).onclick=()=>{
    feedback(); setDates(duration?to-duration:dates.starts[0],duration?to:dates.ends.at(-1));
  };
  $('shuffle').onclick=()=>{
    const a=all[Math.floor(Math.random()*all.length)];
    const pool=all.filter(p=>a!==p && overlap([a,p],points).starts.length);
    if (pool.length) select([a,pool[Math.floor(Math.random()*pool.length)]]);
    else feedback('No matching pair. Try another draw.');
  };
  $('show').onclick=$('guess').onclick=()=>{
    challenge=!challenge; index=to-from; $('cursor').value=String(index);
    render();
    $('question').focus();
  };
  for (const id of ['percent','amount']) $(id).onclick=()=>{ percent=id==='percent'; inspect(); };
  $('cursor').oninput=()=>{ index=Number($('cursor').value); inspect(); };
  $('csv').onclick=download;
  new ResizeObserver(draw).observe($('plot'));
}

async function init() {
  if(world){
    const menu=await (await fetch('../data/pairs/index.json')).json();
    if(Object.hasOwn(menu,params.get('metric')))metric=params.get('metric');
    points=['annualcpi','under15','older65','manufacturing','remittances'].includes(metric);
    if (points && !params.has('view')) percent=false;
    source='../data/pairs/'+encodeURIComponent(metric)+'.json';
    $('measureLabel').hidden=false;
    for(const [id,name] of Object.entries(menu).sort((a,b)=>a[1].localeCompare(b[1]))){
      $('measure').add(new Option(name,id,false,id===metric));
    }
    $('measure').onchange=()=>{
      const next=new URLSearchParams(location.search);
      next.set('metric',$('measure').value);
      for(const field of ['from','to','at','challenge'])next.delete(field);
      location.search=next;
    };
  }
  let data;
  if(crops) {
    const {loadHarvest,measures}=await import('./harvest.mjs');
    harvest=await loadHarvest(params);
    ({all,metric,defaults}=harvest);
    harvestControls(measures);
    if(!defaults.length) {
      $('progress').hidden=true;
      $('experience').hidden=false;
      for(const child of document.querySelector('.cp-picks').children) {
        if(!['choose','shortcuts','harvest','coverage'].includes(child.id))child.hidden=true;
      }
      document.querySelector('.cp-results').replaceChildren(
        node('h2','Too few shared years for a challenge'),
        node('p','Try another crop or measure. You can still explore individual records.'),
        link(root+'#'+new URLSearchParams({source:harvest.source,crop:harvest.crop.id,metric}),'See available harvests ↗'));
      return;
    }
  } else {
    const response=await fetch(source,{credentials:'omit',referrerPolicy:'no-referrer'});
    if (!response.ok) throw Error('Missing data');
    data=await response.json();
    all=places(data,homes,world);
  }
  if(world){
    const byCode=id=>all.find(p=>p.id===id);
    const a=byCode('CAN')||all[0];
    const b=byCode(comparisons.find(c=>c[0]===metric)?.[1])||byCode('GBR')||all.find(p=>p!==a&&overlap([a,p],points).starts.length);
    defaults=[a.id,b.id];
  }
  if(!crops) explain(data);
  bind();
  const chosen=['a','b'].map((k,i)=>all.find(p=>p.id===(params.get(k)||defaults[i])));
  $('experience').hidden=false;
  if (!chosen.every(Boolean) || chosen[0]===chosen[1] ||
      !select(chosen,userMonth('from'),userMonth('to'),userMonth('at'))) {
    challenge=false;
    if (!select(defaults.map(id=>all.find(p=>p.id===id)))) throw Error('No common dates');
    feedback('That comparison is unavailable. Showing an example instead.');
  }
  $('progress').hidden=true;
}
init().catch(()=>{
  $('experience').hidden=true;
  $('progress').replaceChildren('Couldn’t open this series. ',link(location.href,'Try again'),' or ',link(root,'visit the full tool'),'.');
});
