import { $, el, link, get, select, fold, download } from "../shared.mjs";
import { showPermitHistory } from "./permit-view.mjs";
import { showRecent } from "./recent.mjs";
import { compare, toCSV, checkArchive, partial, warning, differenceUnit, verifyRecent, precisionNote } from "./model.mjs";

const args = new URLSearchParams(location.search);
// Only the fragment carries a free-text search between views.
const fragment=new URLSearchParams(location.hash.slice(1));
if(fragment.has("find"))args.set("find",fragment.get("find"));
const queryHash=args.get("find")?"#"+new URLSearchParams({find:args.get("find")}):"";
const recent=args.get("view")==="recent";
let landingTarget = ["#permit-trail","#focus"].includes(location.hash) ? location.hash : "";
$("comparison").hidden=recent;
$("recent").hidden=!recent;
$(recent?"open-recent":"open-compare").setAttribute("aria-current","page");
if(!recent && args.has("sample")){
  const back=new URLSearchParams({view:"recent"});
  for(const k of ["sample","collection","closed"]) if(args.has(k))back.set(k,args.get(k));
  $("open-recent").href="?"+back+queryHash;
}
const names = { changed:"Revised", same:"Unchanged", definition:"Name or unit changed",
  added:"Added", removed:"Removed", availability:"Availability changed" };
const num = n => n.toLocaleString("en-CA",{maximumSignificantDigits:15});
const signed = n => (n>0?"+":"") + num(n);
const category = r => ["changed","same"].includes(r.kind) ? r.kind : "coverage";
const date = (rate,t) => rate==="decade" ? t.slice(0,4)+"s" : rate==="year" ? t.slice(0,4) : rate==="quarter" ?
  t.slice(0,4)+" Q"+Math.ceil(+t.slice(5,7)/3) : t;
const value = (row,unit) => !row ? "Absent" : row.value == null ? "No value" : num(row.value)+" "+(row.unit ?? unit);
const diff = row => row.delta == null ? names[row.kind] : signed(row.delta) + " " +
  differenceUnit(row.unit);
const label = (v, i) => (key === "caemissions" ? v.revision+" inventory" : "Saved " +
  v.observed.slice(0,10) + " · " + v.observed.slice(11,19) + " UTC") + " ("+(i+1)+")";
let data, key, meta, time, copies, before, after, rows, filtered, active, serial=0, limit;
function fail(message) {
  $("result").hidden=$("rows").hidden=$("presets").hidden=true;
  $("first").disabled=$("last").disabled=true;
  $("loading").textContent=message;
}
function choose(k, p, id) {
  key=k;
  meta=data.drawers[key];
  showPermitHistory(k==="vanpermits");
  const periods=Object.entries(meta.periods).sort(([a],[b])=>b.localeCompare(a));
  const best=periods.find(([,r])=>r.changed) ?? periods.find(([,r])=>r.coverage) ?? periods[0];
  if (p && !Object.hasOwn(meta.periods,p)) {
    $("period").replaceChildren(new Option("No matching editions",""));
    for(const [t] of periods) $("period").add(new Option(date(meta.rate,t),t));
    ++serial;
    return fail("There are no two saved editions for this period. Choose another date.");
  }
  select("period", periods.map(([t,r])=>[t,date(meta.rate,t)+" · "+
    (r.changed ? num(r.changed)+" revised" : r.coverage ? "Coverage changed" : "Same values")]), p || best[0]);
  load(id);
}
async function load(id) {
  const request=++serial;
  time=$("period").value;
  const ref=meta.periods[time];
  fail("Loading both copies…");
  $("first").replaceChildren();
  $("last").replaceChildren();
  try {
    const bucket=await get("../data/"+key+"/"+ref.file);
    if(request!==serial) return;
    copies=checkArchive(bucket,time,ref);
    const params=new URLSearchParams(location.search);
    const restore=params.get("drawer")===key && params.get("period")===time;
    const first=restore?Number(params.get("earlier")):0;
    const last=restore&&params.has("later")?Number(params.get("later")):copies.length-1;
    if(!Number.isInteger(first) || !Number.isInteger(last) || first<0 || last>=copies.length || last<=first)
      return fail("This saved pair is unavailable. Choose another period or reopen Recent revisions.");
    const opts=copies.map((v,i)=>[i,label(v,i)]);
    select("first",opts.slice(0,-1),first);
    select("last",opts.slice(1),last);
    if(+$("last").value<=+$("first").value) $("last").value=copies.length-1;
    render(id);
  } catch(e) {
    if(request===serial) fail("Couldn’t match these editions to the archive. Reload the page or try another period.");
  }
}
function render(id) {
  const i=+$("first").value, j=+$("last").value;
  for(const opt of $("last").options) opt.disabled=+opt.value<=i;
  for(const opt of $("first").options) opt.disabled=+opt.value>=j;
  before=copies[i];
  after=copies[j];
  rows=compare(before,after,meta.unit);
  const groups={changed:0,coverage:0,same:0};
  for (const r of rows) groups[category(r)]++;
  const ref=meta.periods[time];
  if(!i && j===copies.length-1 && Object.keys(groups).some(k=>groups[k]!==ref[k]))
    return fail("The comparison index is out of sync. Please reload.");
  if(i===copies.length-2 && j===copies.length-1 && ref.adjacent && Object.keys(groups).some(k=>groups[k]!==ref.adjacent[k]))
    return fail("The latest saved pair differs from the revision index. Please reload.");
  $("first").disabled=$("last").disabled=false;
  $("presets").hidden=copies.length<3;
  $("range").setAttribute("aria-pressed",String(!i && j===copies.length-1));
  $("adjacent").setAttribute("aria-pressed",String(i===copies.length-2 && j===copies.length-1));
  const requested=rows.find(r=>r.id===id);
  const best=rows.find(r=>r.id===meta.default && r.kind==="changed") ||
    rows.find(r=>r.kind==="changed") || rows.find(r=>r.kind!=="same") || rows[0];
  active=requested || best;
  $("filter").replaceChildren();
  select("filter", [["changed","Revised values"],["coverage","Coverage, names or units"],
    ["same","Same values"],["all","All records"]].map(([k,s])=>[k,s+" ("+num(groups[k]??rows.length)+")"]),
    category(active));
  $("summary").textContent=num(groups.changed)+" revised · "+num(groups.coverage)+" other changes · "+num(groups.same)+" unchanged";
  $("loading").textContent=requested || !id ? "" : "That record isn’t in this pair. Showing an available record.";
  $("rows").hidden=$("result").hidden=false;
  $("q").value="";
  focusRow();
  search();
}
function copiesForSources() {
  if(key==="nzdecades"){
    $("sources").append(link("Current DigitalNZ query",active.y.source));
    return;
  }
  for(const [v,name] of [[before,"Earlier"],[after,"Later"]]){
    if(name==="Later" && before.source===after.source) continue;
    const source=key==="caemissions"&&active.id==="canada" ? v.source.replace("-sector-en.","-national-en.") : v.source;
    $("sources").append(link(before.source===after.source?"Current publisher file":name+" source", source));
  }
  $("sources").append(link("Saved records (JSON)", "../data/"+key+"/"+meta.periods[time].file));
}
function focusRow(){
  const r=active, box=$("focus");
  const notes=[];
  if(key==="nzdecades") notes.push("These are catalogue counts. Tags can overlap. Digitisation, indexing and collection coverage affect the totals.");
  const underway=partial(meta.rate,time,before.observed);
  if(precisionNote(r.delta,r.unit))notes.push(precisionNote(r.delta,r.unit));
  if(underway)notes.push("This period was still underway when the earlier copy was saved. Changes can include new activity.");
  for(const [label,cell] of [["Earlier",r.x],["Later",r.y]]){
    const detail=warning(cell);
    if(detail)notes.push(label+" source note · "+detail);
  }
  $("caution").hidden=!notes.length;
  $("caution").replaceChildren(...notes.map(n=>el("p",n)));
  box.replaceChildren(el("h2",r.name+" · "+date(meta.rate,time)));
  const grid=el("div",null,"metric");
  const bars = r.delta != null && Math.min(r.x.value,r.y.value)>=0;
  const max = bars ? Math.max(r.x.value,r.y.value) : 0;
  for (const [s,row] of [["Earlier",r.x],["Later",r.y],["Difference",null]]){
    const div=el("div",s);
    div.append(el("strong",s==="Difference"?diff(r):value(row,meta.unit)));
    if(row && max>0){
      const track=el("div",null,"track"), bar=el("i");
      bar.style.width=(100*row.value/max)+"%";
      track.append(bar); div.append(track);
    }
    grid.append(div);
  }
  box.append(grid);
  const note=r.kind==="definition" ? "Earlier label: "+r.x.name+". A change of name or unit can make these values incomparable." :
    r.kind==="availability" ? "Only one edition has a number. Blank entries are never treated as zero." :
    r.kind==="removed"||r.kind==="added" ? "Only one edition lists this record. A missing row gives us no value to subtract." :
    r.kind==="same" ? "The saved values agree. Source links or notes may still have changed." :
    underway ? "The difference compares two snapshots of a period still in progress at the earlier save." :
    "Both figures describe "+date(meta.rate,time)+". The difference shows how the saved figure changed.";
  box.append(el("p",note));
  const params=new URLSearchParams({drawer:key,period:time,id:r.id,earlier:$("first").value,later:$("last").value});
  const page=new URLSearchParams(params);
  if(args.has("sample"))for(const k of ["sample","collection","closed"])if(args.has(k))page.set(k,args.get(k));
  const target = key==="vanpermits" && landingTarget ? landingTarget : queryHash;
  history.replaceState(null,"","?"+page+target);
  if (target && target === landingTarget) $(target.slice(1)).scrollIntoView();
  landingTarget = "";
  $("open-compare").href="?"+page+queryHash;
  $("links").replaceChildren(link("See this series over time","../?"+new URLSearchParams({drawer:key,id:r.id,to:time})+"#explore"),link("Link to this comparison","?"+params));
  if(key==="caemissions") $("links").append(link("Explore the sectors","../emissions/?"+new URLSearchParams({id:r.id,to:time.slice(0,4)})));
  $("sources").replaceChildren(link(meta.publisher||"Publisher",meta.url));
  copiesForSources();
}
function search() {
  const q=fold($("q").value.trim()), f=$("filter").value;
  filtered=rows.filter(r=>(f==="all" || category(r)===f) && fold([r.id,r.x?.name,r.y?.name].join(" ")).includes(q));
  limit=40;
  list();
}
function list(){
  $("list").replaceChildren();
  $("found").textContent=filtered.length?num(filtered.length)+" matching records":"No matches. Try another name or filter.";
  $("more").hidden=limit>=filtered.length;
  $("download").textContent=key==="nzdecades" ? "Download " + active.name + " counts · CSV" : "Download both editions · CSV";
  $("download").disabled=key==="nzdecades" ? !filtered.includes(active) : !filtered.length;
  for (const r of filtered.slice(0,limit)){
    const b=el("button",null,"record");
    b.setAttribute("aria-pressed",String(active===r));
    b.append(el("b",r.name));
    if(key!=="nzdecades") for(const [label,text] of [["Earlier",value(r.x,meta.unit)],["Later",value(r.y,meta.unit)],["Difference",diff(r)]]){
      const cell=el("span");
      cell.append(el("small",label),document.createTextNode(text));
      b.append(cell);
    }
    b.onclick=()=>{
      active=r;
      focusRow(); list();
      $("focus").tabIndex=-1; $("focus").focus({preventScroll:true});
      $("focus").scrollIntoView({block:"center"});
    };
    $("list").append(b);
  }
}
function pairPreset(first) {
  for(const el of [$("first"),$("last")]) for(const o of el.options)o.disabled=false;
  $("first").value=first;
  $("last").value=copies.length-1;
  render(active.id);
}
$("adjacent").onclick=()=>pairPreset(copies.length-2);
$("range").onclick=()=>pairPreset(0);
$("first").onchange=$("last").onchange=()=>render(active.id);
$("drawer").onchange=()=>choose($("drawer").value);
$("period").onchange=()=>load();
$("filter").onchange=$("q").oninput=search;
$("more").onclick=()=>{limit+=40;list()};
$("download").onclick=()=>download(key+"-"+time+"-editions.csv",toCSV(key,key==="nzdecades"?[active]:filtered,before,after,meta.unit),"text/csv;charset=utf-8");
try {
  data=await get("./index.json");
  $("scope").textContent=num(data.numeric)+" of "+num(data.count)+" periods with more than one saved edition have a numeric revision between the earliest and latest copies.";
  if(recent) {
    const response=await fetch("./recent.json");
    if(!response.ok)throw Error("Recent changes unavailable");
    const feed=await verifyRecent(await response.arrayBuffer(),data.latest_hash);
    showRecent(data,feed,args,{num,signed,date});
  }else{
    const entries=Object.entries(data.drawers).sort((a,b)=>a[1].name.localeCompare(b[1].name));
    const k=select("drawer",entries.map(([k,d])=>[k,d.name]), args.get("drawer")||"honey");
    if(args.get("drawer") && args.get("drawer")!==k) fail("No saved comparisons for that collection. Choose another.");
    else choose(k,args.get("period"),args.get("id"));
  }
} catch {
  if(recent)$("recent-count").textContent="Couldn’t verify the newest pairs. Reload or open Compare editions.";
  else fail("Couldn’t load the revision index. Please reload.");
}
