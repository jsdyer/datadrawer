import {key, month, label, places, overlap, windowFor, fold, rows, csv} from './model.mjs';
import {plot} from './chart.mjs';

const $ = id => document.getElementById(id);
const put = (id,str) => { $(id).textContent = str; };
const node = (tag, text, attrs={}) => Object.assign(document.createElement(tag),{textContent:text},attrs);
const link = (url, label) => node('a', label, {href:url});
const params = new URLSearchParams(location.search);
const homes = params.get('topic') === 'homes';
const topic = homes ? 'homes' : 'airports';
const defaults = homes ? ['E12000007','E08000003'] : ['5100','169'];
const root = homes ? '/housing-pulse/uk/' : '/planehere/airport-traffic/';
const source = homes ? '/housing-pulse/data/uk/AveragePrice.json' : root + 'data/traffic.json';
const selectors = [$('first'), $('second')];
const unit = homes ? 'average price' : 'movements';
const format = new Intl.NumberFormat('en-GB');
const pctFormat = new Intl.NumberFormat('en-GB',{maximumFractionDigits:1,signDisplay:'exceptZero'});
const amount = v => v===null ? 'No figure' : (homes?'£':'') + format.format(v);
const pct = v => v===null ? 'No figure' : pctFormat.format(v)+'%';
const short = p => homes ? p.name : p.name.split(',')[0];
const topicName = homes ? 'UK home prices' : 'Canadian airports';
const badge = i => node('b',i?'B':'A',{className:i?'cp-b':'cp-a'});
const userMonth = name => month(params.get(name));

let all, pair, dates, from, to, series, index;
let percent = params.get('view') !== 'amount';
let challenge = params.get('challenge') === '1';
$(topic).setAttribute('aria-current','page');

function explain(data) {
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
  if (quiz) q.set('challenge','1');
  if (!percent) q.set('view','amount');
  if (!quiz && series[index].n!==to) q.set('at',key(series[index].n));
  return '?'+q;
}
function links() {
  $('challenge').href = address(true);
  $('share').href = address(false);
  history.replaceState(null,'',address(challenge));
  const current = key(series[index].n);
  const extra = homes ? {metric:'AveragePrice',mode:'level',span:'all',end:key(to)} : {metric:'total'};
  $('more').href = root+'?'+new URLSearchParams({a:pair[0].id,b:pair[1].id,...extra,month:current});
}

function draw() {
  if (!challenge && series) plot($('lines'),series,index,percent,homes);
}
function inspect() {
  const {n,amounts,changes} = series[index];
  put('cursor-date',label(n));
  const cards = pair.map((p,i)=>{
    const card = node('article','');
    card.append(node('b',(i?'B · ':'A · ')+short(p)),node('strong',percent?pct(changes[i]):amount(amounts[i])),
      node('small',(i?'Dashed':'Solid')+' · '+amount(series[0].amounts[i])+' → '+amount(amounts[i])+
        (percent || changes[i]===null?'':' ('+pct(changes[i])+')')));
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
  put('guess',challenge?'Show chart':'Let me guess');
  put('range',topicName+' · '+label(from)+' – '+label(to));
  put('question',homes?'Where did home prices grow faster?':'Which airport saw more growth in movements?');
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
  const showPct = n => !tie && pct(a)===pct(b) ? n.toFixed(3)+'%' : pct(n);
  put('headline', tie ? 'Both changed by '+pct(a)+'.' :
    short(pair[winner])+(Math.max(a,b)<0?' fell less':' came out ahead')+' over this period. '+
    short(pair[0])+' '+showPct(a)+' vs '+short(pair[1])+' '+showPct(b)+'.');
  put('verdict',guess===null?'':tie?'It’s a tie. Both choices count.':guess===winner?'You got it!':'The other place had the higher percentage change.');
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
  $('one').disabled = !dates.starts.includes(to-12);
  $('five').disabled = !dates.starts.includes(to-60);
  series = rows(pair,from,to);
  index = at>=from && at<=to ? at-from : to-from;
  $('cursor').max = String(to-from);
  $('cursor').value = String(index);
  render();
}
function select(next, start, end, at) {
  const shared = overlap(next);
  const window = windowFor(shared,start,end);
  if (!window) return false;
  pair=next; dates=shared;
  selectors.forEach((select,i) => {
    select.value = pair[i].id;
    for (const option of select.options) option.disabled = option.value===pair[1-i].id;
  });
  const moved = Number.isFinite(end) && end!==window[1] || Number.isFinite(start) && start!==window[0];
  feedback(moved?'Dates adjusted to months available for both places.':'');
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
  const term = fold($('search').value);
  const results = all.filter(p=>fold(p.name+' '+p.id).includes(term)).map(p=>{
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
  const url = URL.createObjectURL(new Blob([csv(series,pair,homes)],{type:'text/csv;charset=utf-8'}));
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
  for (const [id,duration] of [['one',12],['five',60],['all',0]]) $(id).onclick=()=>{
    feedback(); setDates(duration?to-duration:dates.starts[0],duration?to:dates.ends.at(-1));
  };
  $('shuffle').onclick=()=>{
    const a=all[Math.floor(Math.random()*all.length)];
    const pool=all.filter(p=>a!==p && overlap([a,p]).starts.length);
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
  const response=await fetch(source,{credentials:'omit',referrerPolicy:'no-referrer'});
  if (!response.ok) throw Error('Missing data');
  const data=await response.json();
  all=places(data,homes);
  explain(data);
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
