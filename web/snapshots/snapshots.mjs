const $ = id => document.getElementById(id);
const node = (tag,text,attrs={}) => Object.assign(document.createElement(tag),{textContent:text},attrs);
const text = (id,s) => { $(id).textContent=s; };
const qs = new URLSearchParams(location.search);
const questions = new Map([
  ['dropday','Which registrars picked up the most .ca names?'],
  ['gazetteerplaces','How many populated places does GeoNames list?'],
  ['provincialland','Where does the BC government own or lease property?'],
  ['dolfields','Which energy worker compensation table documents more fields?']
]);
const k = questions.has(qs.get('drawer')) ? qs.get('drawer') : 'dropday';
const drop = k==='dropday', land = k==='provincialland', geo = k==='gazetteerplaces';
const base = '../data/'+k+'/';
const fmt = new Intl.NumberFormat('en-CA');
const number = n => n==null ? 'Unlisted' : fmt.format(n);
const date = d => new Date(d.slice(0,7)+(d.length===7?'-01':d.slice(7))+'T00:00:00Z')
  .toLocaleDateString('en-GB',{year:'numeric',month:'short',day:d.length===7?undefined:'numeric',timeZone:'UTC'});
const total = s => s.rows.find(r=>r.id==='all').value;
const difference = (a,b) => a===b?'no change':number(Math.abs(a-b))+(a>b?' more':' fewer');
const unit = drop?'successful registrations':land?'property identifiers':geo?'indexed entries':'documented fields';
let about, index, periods, current, previous, rows, visible;
let focus=qs.get('item'), other=qs.get('against'), request=0;
const cache = new Map();
async function read(file) {
  if (!cache.has(file)) cache.set(file,fetch(base+file).then(r=>{
    if (!r.ok) throw Error('No saved data');
    return r.json();
  }));
  return cache.get(file);
}
async function record(d) {
  if (!d) return null;
  const data=await read(index[d].file);
  const rec=data.find(r=>r.period===d && r.hash===index[d].hash);
  if (!rec) throw Error('Missing capture');
  return rec;
}
function options(id,values,selected) {
  $(id).replaceChildren(...values.map(([id,name])=>new Option(name,id,false,id===selected)));
}
function setLinks() {
  const params = new URLSearchParams({drawer:k,at:current.period});
  if (previous) params.set('past',previous.period);
  if (land && $('type').value) params.set('tenure',$('type').value);
  if (focus) params.set('item',focus);
  if (geo && other) params.set('against',other);
  if ($('sort').value!=='value') params.set('sort',$('sort').value);
  $('share').href='?'+params;
  history.replaceState(null,'','?'+params);
  const a=new URLSearchParams({drawer:k,view:'archive',from:previous?.period||current.period,to:current.period});
  if (!land && current.rows.some(r=>r.id===focus)) a.set('id',focus);
  $('archive').href='../?'+a;
}

// Keep original field counts, never add dimensionally different land areas.
// In CIRA data the total is a summary row and is excluded from the rankings.
function entries() {
  if (land) {
    const map=new Map();
    for (const r of current.rows) {
      if ($('type').value && r.tenure!==$('type').value) continue;
      const name=r.name.split(' · ').at(-1);
      if (!map.has(name)) map.set(name,{id:name,name,value:0,records:[]});
      const item=map.get(name);
      item.value++;
      item.records.push(r);
    }
    return [...map.values()];
  }
  if (!previous) return current.rows.filter(r=>!drop || r.id!=='all');
  const both=new Map();
  for (const [period,field] of [[current,'value'],[previous,'old']]) {
    for (const r of period.rows) {
      if (r.id==='all') continue;
      if (!both.has(r.id)) both.set(r.id,{id:r.id,name:r.name,value:null,old:null});
      both.get(r.id)[field]=r.value;
    }
  }
  return [...both.values()];
}
function headline() {
  if (drop) return number(total(current))+' successful registrations on '+date(current.period)+
    (previous ? (total(current)===total(previous)?', the same as on ':', '+difference(total(current),total(previous))+' than on ')+date(previous.period)+' ('+number(total(previous))+').' : '.');
  if (land) return number(rows.reduce((n,r)=>n+r.value,0))+' identifiers across '+number(rows.length)+
    ' places in this selection. Each bar counts property records. A single address can have several identifiers.';
  if (geo) return 'Choose a country and a second one to compare. The bars count entries in the catalogue, including historical places.';
  const [first,last]=[rows[0],rows.at(-1)];
  return first.value===last.value?'Both tables document '+number(first.value)+' fields. The count alone cannot show whether those fields match.':
    first.name+' documents '+difference(first.value,last.value)+' fields than the '+last.name.toLowerCase()+'.';
}

function detail(r) {
  const card=$('detail');
  card.replaceChildren(node('h3',r.name),node('strong',number(r.value)));
  const p=s=>card.append(node('p',s));
  p((r.value===null?'No listing':unit)+' · '+date(current.period));
  if (drop) {
    if (r.value!==null && total(current)>0) p((100*r.value/total(current)).toFixed(1)+'% of this session’s successful registrations.');
    if (previous) {
      p(date(previous.period)+' · '+number(r.old));
      p(r.value!==null && r.old!==null ? 'Change in registrations · '+difference(r.value,r.old)+'.' :
        'This name appears in only one session. A missing listing has no bar.');
    }
  } else if (geo) {
    const options=rows.filter(x=>x.id!==r.id);
    if (options.length) {
      if (!options.some(x=>x.id===other)) other=options.find(x=>x.id==='CA')?.id || options[0].id;
      const b=options.find(x=>x.id===other);
      const label=node('label','Compare with');
      const select=node('select','',{id:'against'});
      select.replaceChildren(...options.map(x=>new Option(x.name,x.id,false,x.id===other)));
      label.append(select);
      card.append(label);
      p(b.name+' · '+number(b.value)+' entries.');
      p(r.value===b.value?'These two countries have equal counts.':r.name+' has '+difference(r.value,b.value)+' entries than '+b.name+'.');
      select.onchange=()=>{other=select.value;detail(r);setLinks();$('against').focus({preventScroll:true});};
    }
  } else if (land) {
    const counts=new Map();
    for (const x of r.records) counts.set(x.tenure,(counts.get(x.tenure)||0)+1);
    p([...counts].map(([name,count])=>name+' '+count).join(' · '));
    const list=node('ul','',{tabIndex:0});
    list.setAttribute('aria-label','Addresses and property identifiers');
    for (const x of r.records) list.append(node('li',x.name.split(' · ')[0]+' · '+x.tenure+' · '+x.id+
      (x.value==null?'':' · '+number(x.value)+' '+x.unit)));
    card.append(list);
  } else {
    p('US Department of Labor · Office of Workers’ Compensation Programs');
    p('Source table identifier');
    card.append(node('code',r.detail.split(' · ').at(-1)));
    p('A field describes a column in the published dictionary. This figure cannot tell you how many workers received compensation.');
  }
}
function choose(r) {
  focus=r.id;
  for (const btn of $('bars').children) btn.setAttribute('aria-pressed',String(btn.dataset.key===focus));
  detail(r);
  setLinks();
}
function draw() {
  rows=entries().sort((a,b)=>(b.value??-1)-(a.value??-1)||a.name.localeCompare(b.name));
  const filter=$('search').value.trim().toLowerCase();
  visible=rows.filter(r=>r.name.toLowerCase().includes(filter));
  text('headline',headline()+(filter?' Showing '+number(visible.length)+' matching places.':''));
  if ($('sort').value==='name') visible.sort((a,b)=>a.name.localeCompare(b.name));
  const max=Math.max(1,...visible.flatMap(r=>[r.value,r.old??0]));
  $('bars').replaceChildren(...visible.map(r=>{
    const button=node('button',r.name);
    button.dataset.key=r.id;
    for (const [v,d] of previous ? [[r.value,current.period],[r.old,previous.period]] : [[r.value,current.period]]) {
      const bar=node('i','');
      bar.style.width=100*(v??0)/max+'%';
      const line=node('span','');
      line.append(bar,number(v));
      line.setAttribute('aria-label',date(d)+' '+number(v));
      button.append(line);
    }
    button.onclick=()=>choose(r);
    return button;
  }));
  $('download').disabled=!visible.length;
  if (!visible.length) {
    $('bars').scrollTop=0;
    text('detail','No matching places. Try a shorter name or include all tenures.');
    return;
  }
  choose(visible.find(r=>r.id===focus)||visible[0]);
  const selected=$('bars').querySelector('[aria-pressed=true]');
  $('bars').scrollTop=selected.getBoundingClientRect().top-$('bars').getBoundingClientRect().top+$('bars').scrollTop-8;
}

async function load(past,tenure) {
  const token=++request;
  const period=$('date').value;
  const older=periods.filter(d=>drop && d<period);
  $('previous').hidden=!older.length;
  options('past',older.map(d=>[d,date(d)]),past);
  const [a,b]=await Promise.all([record(period),record($('past').value)]);
  if (token!==request) return;
  current=a; previous=b;
  if (land) {
    const types=[...new Set(a.rows.map(x=>x.tenure))];
    options('type',[['','All tenures'],...types.map(v=>[v,v])],tenure);
    $('tenure').hidden=$('find').hidden=false;
  }
  text('stamp',(drop?'CIRA session':land?'Inventory':'Captured')+' · '+date(a.period));
  $('snap-legend').replaceChildren(node('b',date(a.period)));
  if (b) $('snap-legend').append(node('b',date(b.period)));
  $('snap-legend').append(node('span',unit));
  text('notes',about.notes);
  text('credit',about.publisher+' · '+about.terms+' · Saved '+date(a.observed.slice(0,10))+'.');
  const link=(href,title)=>node('a',title,{href});
  $('sources').replaceChildren(link(about.url,'Original source'),link(base+index[a.period].file,'Saved records (JSON)'));
  if (b && index[b.period].file!==index[a.period].file) $('sources').append(link(base+index[b.period].file,'Earlier records (JSON)'));
  if (about.licence!==about.url) $('sources').append(link(about.licence,'Reuse terms'));
  if (geo) $('sources').append(link('https://creativecommons.org/licenses/by/4.0/','CC BY 4.0'));
  $('loading').hidden=true;
  $('snapshot').hidden=false;
  draw();
}

function download() {
  const rows=[['Category',unit+' '+current.period,...(previous?[unit+' '+previous.period]:[])],
    ...visible.map(r=>[r.name,r.value,...(previous?[r.old]:[])])];
  const quote=v=>'"'+String(v??'').replace(/^([=+@-])/,"'$1").replaceAll('"','""')+'"';
  const csv=rows.map(row=>row.map(quote).join(',')).join('\r\n');
  const href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
  node('a','',{href,download:k+'-'+current.period+'.csv'}).click();
  setTimeout(()=>URL.revokeObjectURL(href),1200);
}
function fail() {
  $('snapshot').hidden=true;
  $('loading').hidden=false;
  $('loading').replaceChildren('Couldn’t read this collection. ',node('a','Retry',{href:location.href}),' or ',node('a','browse the archive',{href:'../?view=archive&drawer='+k}));
}
async function init() {
  $(k).setAttribute('aria-current','page');
  text('question',questions.get(k));
  const [info,manifest]=await Promise.all([read('about.json'),read('index.json')]);
  about=info; index=manifest.latest;
  periods=Object.keys(index).sort().reverse();
  options('date',periods.map(d=>[d,date(d)]),qs.get('at'));
  $('pick').hidden=periods.length<=1;
  if (qs.get('sort')==='name') $('sort').value='name';
  $('date').onchange=()=>load(null,$('type').value).catch(fail);
  $('past').onchange=()=>load($('past').value).catch(fail);
  $('sort').onchange=$('type').onchange=$('search').oninput=draw;
  $('download').onclick=download;
  await load(qs.get('past'),qs.get('tenure'));
}
init().catch(fail);
