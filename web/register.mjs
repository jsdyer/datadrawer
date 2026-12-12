import { $, el, link, get } from './shared.mjs';
import { filterApis, schedule } from './updates.mjs';

const charts = document.body.dataset.directory === 'chart-apis';
const scope = $('scope'), search = $('apiFilter'), facet = $('facet'), list = $('companionList');
const params = new URLSearchParams(location.search);
const chunk = 36;
let groups, visible, limit;
function initCharts(reg, refs) {
  const {apis,collections,wall_cards,wall_apis} = reg.counts;
  const prep = a => ({
    ...a, keywords:a.collections.flatMap(c => [c.id,c.name,c.region,c.url,c.terms,...c.federal_agencies||[]]).join(' ')
  });
  return {
    api:{rows:reg.active.map(prep), title:apis+' direct APIs · '+collections+' collections',
      meaning:wall_apis+' of these APIs supply '+wall_cards.toLocaleString('en-CA')+' cards on the chart wall. Short series can also be explored in the snapshot comparisons.'},
    other:{rows:refs.other_inputs.map(prep),title:'Other direct sources',meaning:'The collectors also read feeds, catalogues and HTML results. These are tracked separately from the API count.'},
    shared:{rows:refs.saved_series.map(r=>({...r,keywords:r.publisher})),title:'Charts using another tool’s saved data',meaning:'The source tool does the collecting. Data Drawer reads its saved results. Open the chart to explore them.'}
  };
}
function initTools(reg, notes, queue) {
  const groups = {};
  for(const k of ['api','feed']){
    const n = reg.counts[k];
    const rows = Object.entries(reg.tools).flatMap(([tool,t])=>t.services.filter(r=>r.kind===k).map(r=>({
      ...r,tool,view:t.url,title:t.title,keywords:t.title+' '+r.host
    }))).sort((a,b)=>a.name.localeCompare(b.name) || a.title.localeCompare(b.title));
    groups[k]={rows,title:n.uses+(k==='api'?' API uses':' feed uses')+' across '+n.tools+' tools',
      meaning:'Reviewed '+reg.reviewed_tools+' other catalogue entries on '+reg.reviewed+'. The same service can appear under several tools.'};
  }
  notes=notes.map(r=>({...r,title:reg.tools[r.tool]?.title||r.tool,keywords:reg.tools[r.tool]?.title}));
  const publicNotes=notes.filter(r=>r.no_signup===true).reverse();
  groups.open={rows:publicNotes,title:'No registration needed',meaning:'Selected endpoints and public files that work without a provider account or key. Read the matching fields and source terms before reuse. Other features in the same tool may need a key.'};
  groups.notes={rows:notes, title:'Selected reuse notes',meaning:'Examples of schedules, fields and joins. These notes include files and optional lookups and have their own search.'};
  groups.planned={rows:queue.candidates,title:'Research queue',meaning:'These are possibilities to investigate. They are excluded from the integration totals.'};
  groups.signup={rows:queue.candidates.filter(r=>r.review==='directories-2026-12'),title:'Optional registrations',meaning:'These sources could add a feature to an existing tool. Each entry describes what opening an account could unlock. They are excluded from active totals.'};
  groups.recent={rows:notes.filter(r=>r.review==='directories-2026-12').reverse(),title:'New connections · December 2026',meaning:'Try the feature or expand the matching fields to reuse the connection. These notes also include public downloads.'};
  return groups;
}
function rowLink(label, url){
  const row=el('p');row.append(link(label,url));return row;
}
function chartCard(item, node) {
  if(item.file){
    node.append(el('p',item.publisher),rowLink('Explore chart →','../'+item.chart),rowLink('Saved source',item.file));
    return;
  }
  const n=item.collections.length;
  node.append(el('span',(item.kind || item.access)+' · '+n+(n===1?' collection':' collections'),'category'));
  function details(c) {
    const part=el('div',null,'subsource');
    const primary=rowLink(c.name,'../'+(c.compare||c.archive));
    if(c.wall && c.cards) primary.append(' · ',link(c.cards+' wall '+(c.cards===1?'card':'cards'),'../'+c.wall));
    part.append(primary,el('p',c.region+' · '+schedule(c.interval_minutes)+(c.checked?' · Last check '+c.checked.slice(0,10):'')));
    if(c.incomplete)part.append(el('p','Partial collection. See the archive for coverage.'));
    const fold=el('details');
    fold.append(el('summary','Source and reuse'),el('p',c.terms));
    const refs=rowLink('Publisher',c.source);
    if(c.licence)refs.append(' · ',link('Terms',c.licence));
    if(c.request?.documentation)refs.append(' · ',link('Documentation',c.request.documentation));
    fold.append(refs);
    for(const r of [c.request||{url:c.url},...c.additional_requests||[]]){
      if(r.name)fold.append(el('p',r.name));
      fold.append(el('code',(r.method?r.method+' ':'')+r.url));
      if(r.selection)fold.append(el('p',r.selection));
    }
    if(c.compare)fold.append(rowLink('Open the original archive','../'+c.archive));
    fold.append(rowLink('Update history and collection details','../?view=archive&sourceQuery='+encodeURIComponent(c.name)+'#updates'));
    part.append(fold);return part;
  }
  const sorted = filterApis(item.collections.map(c=>({name:c.name, keywords:c.region, c})),search.value);
  const hit = sorted.at(0)?.c || item.collections[0];
  node.append(details(hit));
  if(n>1){
    const more=el('details');
    more.append(el('summary','Show '+(n-1)+' more'));
    for(const c of item.collections)if(c!==hit)more.append(details(c));
    node.append(more);
  }
}
function otherCard(r,node){
  if(r.evidence){
    node.append(rowLink(r.title+' →',r.view),el('code',r.host));
    for(const path of r.evidence){
      const file=path.split('/blob/')[1].split('/').slice(1).join('/');
      node.append(rowLink('View code · '+file,path));
    }
  } else {
    if(r.view)node.append(rowLink((r.documentation?'Current tool · ':'Open ')+(r.title||r.tool)+' →',r.view));
    if(r.review && r.documentation)node.append(rowLink('Registration and access ↗',r.documentation));
    node.append(el('p',[r.access,r.refresh].filter(Boolean).join(' · '),'category'),el('p',r.use));
    const more=el('details');more.append(el('summary','Source and matching fields'));
    if(r.join_fields) more.append(el('p',r.join_fields));
    if(r.documentation)more.append(rowLink('Documentation',r.documentation));
    for(const s of [r.endpoint||r.url,r.trip_updates].filter(s=>s && s!==r.documentation))more.append(el('p',s));
    node.append(more);
  }
}
function append(){
  const next=Math.min(limit+chunk, visible.length);
  for (const r of visible.slice(limit,next)){
    const li=el('li');li.append(el('h2',r.name));
    (charts?chartCard:otherCard)(r,li);list.append(li);
  }
  limit=next;
  $('more').hidden=limit>=visible.length;
  $('more').textContent='Show '+Math.min(chunk,visible.length-limit)+' more';
}
function render(){
  const {rows,title,meaning}=groups[scope.value];
  $('totals').textContent=title;$('meaning').textContent=meaning;
  visible=filterApis(rows,search.value.trim()).filter(r=>!facet.value||
    (charts?(r.access==='No key'?'open':'auth')===facet.value:r.tool===facet.value));
  $('apiMatches').textContent=visible.length?visible.length+' of '+rows.length+' entries':'No matching entries in this list. Try another search or reset.';
  const url=new URL(location.href);url.search='';url.hash='';
  if(scope.value!=='api')url.searchParams.set('scope',scope.value);
  if(search.value.trim())url.searchParams.set('apiQuery',search.value.trim());
  if(facet.value)url.searchParams.set('filter',facet.value);
  $('apiShare').href=url.href;$('apiShare').hidden=!url.search;
  history.replaceState(null,'',url);
  const related=$('otherLists');
  related.replaceChildren();
  if(search.value.trim()){
    for(const option of scope.options){
      if(option.value===scope.value)continue;
      const matches=filterApis(groups[option.value].rows,search.value);
      if(!matches.length)continue;
      const target=new URL(url);
      target.searchParams.set('scope',option.value);
      target.searchParams.delete('filter');
      related.append(related.childElementCount?' · ':'Search other lists · ',link(option.text+' ('+matches.length+')',target.href));
    }
  }
  related.hidden=!related.childElementCount;
  list.replaceChildren();limit=0;append();
}
function selectGroup(filter){
  const rows=groups[scope.value].rows;
  const options=charts?(scope.value==='api'?[['open','No key'],['auth','Configured access']]:[]):
    [...new Map(rows.filter(r=>r.tool).map(r=>[r.tool,r.title||r.tool])).entries()].sort((a,b)=>a[1].localeCompare(b[1]));
  facet.replaceChildren(new Option('All',''), ...options.map(([key,t])=>new Option(t,key)));
  if(options.some(([key])=>key===filter))facet.value=filter;
  $('facetLabel').hidden=!options.length;
  render();
}
try {
  const files=charts?['api-register','chart-references']:['tool-apis','companion-apis','planned-apis'];
  groups=(charts?initCharts:initTools)(...await Promise.all(files.map(s=>get('../data/'+s+'.json'))));
  for (const control of [scope,search,facet])control.disabled=false;
  if(Object.hasOwn(groups,params.get('scope')))scope.value=params.get('scope');
  search.value=(params.get('apiQuery')||'').slice(0,160);
  selectGroup(params.get('filter'));
  search.oninput=facet.onchange=render;
  scope.onchange=()=>selectGroup('');
  $('clearFilter').onclick=()=>{search.value='';selectGroup('');search.focus()};
  $('more').onclick=()=>{const first=limit;append();list.children[first]?.querySelector('a, summary')?.focus()};
} catch {
  $('apiMatches').textContent='The directory could not load. Reload the page or try the JSON download above.';
}
