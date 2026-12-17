import {$,el,link,select,fold,download} from "../shared.mjs";
import {recentRows,recentCSV,differenceUnit,precisionNote} from "./model.mjs";

export function showRecent(data,feed,args,{num,signed,date}){
  const all=recentRows(data,feed);
  const example=all.find(r=>r.drawer==="honey" && r.period==="2025-01" && r.id==="v47879");
  if(example) {
    const honey=link("",example.href);
    honey.append(el("strong","Canada’s 2025 honey harvest")," · "+num(example.x)+" → "+num(example.y)+
      " "+example.unit+" ("+signed(example.delta)+" "+example.unit+")");
    $("intro").replaceChildren(honey);
  }
  const collections=Array.from(new Set(all.map(r=>r.drawer))).map(k=>[k,data.drawers[k].name]);
  collections.sort((a,b)=>a[1].localeCompare(b[1],"en-CA"));
  select("collection",[["","All collections"],...collections],args.get("collection")||"");
  $("find").value=args.get("find")||"";
  $("one").checked=args.has("sample")?args.get("sample")==="1":!$("collection").value;
  $("closed").checked=args.get("closed")==="1";
  let filtered,limit,back;
  function render(){
    const fragment=document.createDocumentFragment();
    for(const r of filtered.slice(0,limit)){
      const a=link("",r.href+"&"+back);
      a.className="change";
      const item=el("div");
      const label=r.collection===r.name?"Measured "+date(r.rate,r.period):r.collection+" · "+date(r.rate,r.period);
      item.append(el("small",label),
        el("strong",r.name),el("small","Saved "+r.saved.slice(0,10)+" · "+r.saved.slice(11,16)+" UTC"));
      const diff=el("div",null,"delta");
      diff.append(el("strong",signed(r.delta)+" "+differenceUnit(r.unit)),
        el("span",num(r.x)+" → "+num(r.y)+(r.unit===differenceUnit(r.unit)?"":" "+r.unit)));
      if(precisionNote(r.delta,r.unit))item.append(el("span","May reflect rounding","flag"));
      if(r.underway)item.append(el("span","Period underway","flag"));
      if(r.earlier || r.later){
        const label=/provisional/i.test((r.earlier||"")+" "+(r.later||""))?"Provisional figure":"Check source note";
        item.append(el("span",label,"flag"));
      }
      a.append(item,diff);
      fragment.append(a);
    }
    $("recent-list").replaceChildren(fragment);
    $("recent-more").hidden=filtered.length<=limit;
  }
  function filter(){
    const collection=$("collection").value, text=$("find").value.trim();
    const closed=$("closed").checked, sample=$("one").checked;
    const params=new URLSearchParams();
    if(collection)params.set("collection",collection);
    const fragment=text?"#"+new URLSearchParams({find:text}):"";
    if(closed)params.set("closed","1");
    params.set("sample",Number(sample));
    back=params.toString()+fragment;
    const href="?view=recent&"+back;
    history.replaceState(null,"",href);
    $("open-recent").href=href;
    const terms=fold(text).split(/\s+/);
    const matches=all.filter(r=>{
      if(collection && collection!==r.drawer || closed && r.underway)return false;
      const haystack=fold([r.drawer,r.collection,r.period,r.name,r.id,r.unit].join(" "));
      return terms.every(word=>haystack.includes(word));
    });
    const seen=new Set();
    filtered=sample?matches.filter(r=>!seen.has(r.drawer) && seen.add(r.drawer)):matches;
    const total=num(matches.length)+(matches.length===1?" numeric change":" numeric changes");
    $("recent-count").textContent=!matches.length?"No numeric changes match. Try another collection or search.":
      (sample?num(filtered.length)+(filtered.length===1?" example from ":" examples from "):"")+total;
    $("recent-download").disabled=!filtered.length;
    $("recent-download").textContent=sample?"Download examples · CSV":"Download results · CSV";
    limit=20;
    render();
  }
  $("recent-download").onclick=()=>download("latest-changes.csv",recentCSV(filtered),"text/csv;charset=utf-8");
  $("recent-more").onclick=()=>{limit+=20;render()};
  $("collection").onchange=()=>{
    $("one").checked=!$("collection").value;
    filter();
  };
  $("find").oninput=()=>{
    $("one").checked=!$("find").value.trim() && !$("collection").value;
    filter();
  };
  $("one").onchange=$("closed").onchange=filter;
  filter();
}
