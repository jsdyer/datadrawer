import { $, el, fold, get, link, download, select } from "../../shared.mjs";
import { allFlags, find, comparison, bucket, exportFlags } from "./model.mjs";

const count = n => n.toLocaleString("en-CA");
const time = s => s ? s.slice(0,16).replace("T"," ") + " UTC" : "First edition";
const modes = ["flags","files","errors"];
const codes = {date:"Invalid date or time",duplicate:"Duplicate ID",missing:"Missing data",
  definition:"Definition changed",download:"Download failed",format:"Unexpected format",validation:"Validation failed"};
const params = new URLSearchParams(location.search);
const view = modes.includes(params.get("view")) ? params.get("view") : "flags";
let firstPair = view==="flags" && params.get("reason")==="permit_date" && params.get("pair")==="1";
const pin = el("p","Showing the first two City downloads on January 1, 2027. Reset to see all checks.");
let month = !firstPair && view==="flags" && /^\d{4}-(?:0[1-9]|1[0-2])$/.test(params.get("month")) ? params.get("month") : "";
const batch = 12;
let report, ledger, rows, results, start = 0;
const title = k => report.drawers[k]?.name || k;

function setup() {
  const t = report.totals;
  $("asof").textContent = "Archive through " + time(report.checked);
  for (const [n,label] of [[t.drawers,"collections scanned"],[t.pairs,"edition pairs"],[t.focus,"priority flags"]]) {
    const box = el("div");
    box.append(el("strong",count(n)),label);
    $("counts").append(box);
  }
  document.querySelector('[data-mode="'+view+'"]').setAttribute("aria-current","page");
  const help = $("help");
  if (view === "flags") {
    help.append("Start with changes beyond age alone. Choose All reasons to include every historical flag. ",
      link("How the checks work","#method"));
    const nav = el("div",null,"choices");
    for (const [text,query] of [["Permit dates","reason=permit_date"],["Targets","reason=standard_target"],
        ["Honey value","drawer=honey"],["Sign changes","reason=sign"],["Older revisions","reason=old"]]) {
      nav.append(link(text,"?"+query));
    }
    const previous = new Date(report.checked);
    if (Number.isFinite(+previous)) {
      previous.setUTCDate(1);
      previous.setUTCMonth(previous.getUTCMonth()-1);
      nav.append(link(previous.toLocaleString("en-CA",{month:"long", year:"numeric", timeZone:"UTC"}),
        "?month="+previous.toISOString().slice(0,7)));
    }
    if (month) pin.textContent="Showing changes saved in "+month+" UTC. Reset to see all months.";
    help.append(nav,pin);
    rows = allFlags(report);
    const reasons = [["focus","Priority flags ("+count(t.focus)+")"],["","All reasons ("+count(t.flagged)+")"],
      ...Object.entries(report.labels).filter(([k]) => report.counts[k]).map(([k,label]) =>
        [k,label+" ("+count(report.counts[k])+")"])];
    const r = params.get("reason") ?? (params.has("drawer") ? "" : "focus");
    select("reason",reasons,reasons.some(([k]) => k===r) ? r : "focus");
  } else {
    $("typeLabel").hidden = true;
    $("export").textContent = "Download results (JSON)";
    if (view === "files") {
      rows = ledger.files.slice().sort((a,b)=>b.observed.localeCompare(a.observed));
      help.append(count(new Set(rows.map(r=>r.drawer)).size)+" of "+count(t.drawers)+" collections have saved downloads. Original response bytes from selected public downloads, wrapped in gzip. Unpack once to recover the file. The SHA-256 is for the unpacked bytes. The date is when we checked the source. Earlier chart copies may predate file capture. ",
        link("Download the full manifest","evidence.json"));
      $("find").placeholder="File, checksum or date";
    } else {
      rows = ledger.failures.slice().sort((a,b)=>b.last.localeCompare(a.last));
      help.append("Repeated failures of the same kind are grouped. A failed fetch or a format change can interrupt a check. Neither proves a publisher made a mistake. Earlier accepted editions stay available. ",
        link("See marine date checks","https://coolcode.ca/buoybench/#month-end"));
      $("find").placeholder="Date, issue or collection";
    }
  }
  const keys = [...new Set(rows.map(r => r.drawer))].sort((a,b)=>title(a).localeCompare(title(b)));
  select("collection",[["","All collections"],...keys.map(k=>[k,title(k)])],keys.includes(params.get("drawer"))?params.get("drawer"):"");
  rows = rows.map(r=>({...r,haystack:fold([title(r.drawer),r.drawer,r.group?.period,r.hit?.id,r.hit?.name,
    r.hit?.x,r.hit?.y,r.hit?.area,r.hit?.old_area,r.saved,r.group?.observed,r.kind,r.sha256,r.observed,
    codes[r.code],r.first,r.last].join(" "))}));
  $("loading").hidden=true;
  $("review").hidden=false;
  $("find").oninput=()=>render(0);
  $("collection").onchange=$("reason").onchange=()=>{firstPair=false; render(0);};
  $("prev").onclick=()=>turn(-batch);
  $("next").onclick=()=>turn(batch);
  $("clear").onclick=()=>{
    firstPair=false; month="";
    $("find").value=$("collection").value="";
    if (view==="flags") $("reason").value="focus";
    render(0);
  };
  $("export").onclick=()=>{
    if (view==="flags") download("data-drawer-flags.csv",exportFlags(results,location.href),"text/csv;charset=utf-8");
    else download("data-drawer-"+view+".json",JSON.stringify(results.map(({haystack,...r})=>r),null,2),"application/json");
  };
  render(0);
}

function turn(by) {
  render(start+by);
  $("range").scrollIntoView({block:"start"});
}

function render(offset) {
  start=offset;
  pin.hidden=!firstPair && !month;
  results=find(firstPair ? rows.filter(r=>r.group.period==="permits" && r.group.later===1) : month ? rows.filter(r=>r.saved.startsWith(month)) : rows,{drawer:$("collection").value, reason:$("reason").value, search:$("find").value});
  const slice=results.slice(start,start+batch);
  $("range").textContent=slice.length ? count(start+1)+"–"+count(start+slice.length)+" of "+count(results.length) : "No matches";
  $("export").disabled=$("prev").disabled=!results.length;
  $("prev").disabled=!start;
  $("next").disabled=start+batch>=results.length;
  $("page").textContent=results.length ? "Page "+count(start/batch+1)+" of "+count(Math.ceil(results.length/batch)) : "";
  $("list").replaceChildren(...slice.map(view==="flags"?flag:view==="files"?file:failure));
  if (!slice.length) $("list").append(el("p",rows.length ? "Try a different search or filter." :
       view==="errors" ? "No failures have been recorded since monitoring began." : "No records in this archive yet."));
}

function reading(value, unit, missing) {
  if (value == null) return missing ? "Absent" : "Blank";
  const number = typeof value==="number" ? value.toLocaleString("en-CA",{maximumSignificantDigits:15}) : value;
  return number + (unit==="%" ? "%" : unit ? " "+unit : "");
}
function flag(row) {
  const {group:g,hit:h}=row;
  const card=el("article"), notes=el("div",null,"meta"), values=el("div",null,"entries");
  const permit=g.period==="permits", target=g.period==="targets";
  const label=permit ? h.id : target ? "Standard 766" : g.period;
  for (const f of h.flags) notes.append(el("b",report.labels[f]));
  notes.append(title(g.drawer)+" · "+label);
  card.append(notes,el("h2",h.name));
  for (const old of [true,false]) {
    const cell=el("div"), v=old ? h.x : h.y;
    const absent = permit || h.flags.includes("missing") || (old && g.earlier == null)
      || (target && h.flags.some(f=>["standard_back","standard_missing"].includes(f)));
    cell.append(el("span",time(old ? g.observed : g.saved)),
      el("strong",reading(v,old ? h.old_unit ?? h.unit : h.unit,absent)));
    if (permit && v) cell.append(el("span",(old ? h.old_area : h.area) || "Area unspecified"));
    if (target && v!=null) {
      const met=old?h.old_met:h.met, n=old?h.old_count:h.count, d=old?h.old_total:h.total;
      cell.append(el("span",[n!=null&&d!=null ? count(n)+" of "+count(d) : "",
        met==="Y"?"Met":met==="N"?"Missed":""].filter(Boolean).join(" · ")));
    }
    values.append(cell);
  }
  card.append(values);
  if (h.old_name && h.old_name!==h.name) card.append(el("p","Previously labelled "+h.old_name));
  if (g.open_period || h.provisional) card.append(el("p",g.open_period ?
    "The earlier copy was saved before the reporting period closed." : "One or both readings have a provisional or partial-data note."));
  const details=el("details");
  details.append(el("summary","Record and evidence"),el("code","ID "+h.id));
  if (g.before) details.append(el("p","Earlier hash "),el("code",g.before));
  details.append(el("p","Later hash "),el("code",g.after));
  if (g.prior_source && g.prior_source!==g.source) details.append(link(" Earlier source",g.prior_source));
  const links=el("footer"), compare=comparison(row);
  if (compare) links.append(link(target?"Read investigation":"Compare editions",compare));
  if (permit) links.append(link("Read investigation","../#vancouver"));
  links.append(link("Saved records",bucket(g)),link("Source",g.source));
  card.append(details,links);
  return card;
}
function file(r) {
  const card=el("article"), a=link("Download "+r.kind+".gz","../../data/"+r.path);
  a.download=r.kind+".gz";
  const footer=el("footer");
  footer.append(a,link("Source",r.source));
  card.append(el("div",time(r.observed)+" · "+(r.accepted?"Accepted":"Rejected input"),"meta"),
    el("h2",title(r.drawer)+" · "+r.kind),el("p",count(r.bytes)+" bytes before wrapping"),
    el("code",r.sha256),footer);
  return card;
}
function failure(r) {
  const card=el("article");
  card.append(el("div",title(r.drawer)+" · "+count(r.count)+" failed checks","meta"),el("h2",codes[r.code]||r.code),
    el("p","First seen "+time(r.first)+" · Last seen "+time(r.last)),
    el("p",r.resolved?"Last episode ended "+time(r.resolved):"Still open"));
  if (report.drawers[r.drawer]) card.append(link("Publisher",report.drawers[r.drawer].url));
  return card;
}

Promise.all([get("report.json"),get("evidence.json")]).then(([data,log])=>{
  report=data;ledger=log;
  if (report.version!==1 || ledger.version!==1 || ledger.files.length!==data.originals) throw Error("Mismatched files");
  setup();
}).catch(()=>{
  $("loading").hidden=false;
  $("loading").textContent="Couldn’t load matching archive files. Reload the page or download the JSON below.";
});
