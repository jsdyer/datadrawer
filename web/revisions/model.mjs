import { csv } from "../model.mjs";

export function compare(before, after, unit = "") {
  const a = new Map(before.rows.map(r => [r.id, r]));
  const b = new Map(after.rows.map(r => [r.id, r]));
  if(a.size!==before.rows.length || b.size!==after.rows.length) throw Error("Duplicate revision identifier");
  return [...new Set([...a.keys(), ...b.keys()])].map(id => {
    const x = a.get(id), y = b.get(id);
    const kind = !x ? "added" : !y ? "removed"
      : x.name !== y.name || (x.unit ?? unit) !== (y.unit ?? unit) ? "definition"
      : x.value === y.value ? "same"
      : !Number.isFinite(x.value) || !Number.isFinite(y.value) ? "availability" : "changed";
    const delta = ["changed", "same"].includes(kind) && Number.isFinite(x.value) ?
      difference(x.value, y.value) : null;
    return {id, x, y, kind, delta, name: (y ?? x).name, unit: (y ?? x).unit ?? unit};
  });
}

// Decimal subtraction at the precision of the saved readings, including exponents.
function difference(a, b) {
  const parts = [a,b].map(n => {
    const [s,e] = String(n).split("e");
    return [BigInt(s.replace(".", "")), Number(e || 0) - (s.split(".")[1]?.length || 0)];
  });
  const power = Math.min(...parts.map(p => p[1]));
  const [x,y] = parts.map(([n,e]) => n * (10n ** BigInt(e-power)));
  return Number(String(y-x) + "e" + power);
}

export function toCSV(key, rows, before, after, unit) {
  if (key === "nzdecades") {
    const [r] = rows;
    if (rows.length !== 1 || !["images","newspapers"].includes(r.id)) throw Error("Choose one DigitalNZ category");
    const year = +before.period.slice(0,4);
    return csv([["decade_start","decade_end","checked_utc",r.id+"_records"],
      [year,year+9,before.observed,r.x.value],[year,year+9,after.observed,r.y.value]]);
  }
  const cells = (edition, row) => [edition.observed, edition.revision, row?.name,
    row?.value, row ? row.unit ?? unit : "", row?.detail, edition.source, edition.hash];
  const fields = ["saved_utc","edition","name","value","unit","detail","source","hash"];
  return csv([["drawer","period","id","status","difference", ...fields.map(k => "earlier_"+k),
    ...fields.map(k => "later_"+k)], ...rows.map(r => [key,before.period,r.id,r.kind,r.delta,
       ...cells(before,r.x),...cells(after,r.y)])]);
}

export function checkArchive(bucket, t, info) {
  const versions = bucket.filter(v => v.period === t);
  if (versions.length !== info.editions || versions[0]?.hash !== info.first ||
      versions.at(-1)?.hash !== info.last || (info.previous && versions.at(-2)?.hash!==info.previous)) throw Error("Archive updated. Reload to get a matching pair of editions.");
  return versions;
}

export function partial(rate,t,saved) {
  const start = new Date(t.length === 7 ? t + "-01T00:00:00Z" : t);
  if (rate === "year" || rate === "decade") start.setUTCFullYear(start.getUTCFullYear()+(rate === "decade" ? 10 : 1));
  else if (rate === "month" || rate === "quarter") start.setUTCMonth(start.getUTCMonth()+(rate === "quarter" ? 3 : 1));
  else if (rate === "day") start.setUTCDate(start.getUTCDate()+1);
  else return false;
  return start > new Date(saved);
}

export const differenceUnit = unit => unit==="%" || unit?.startsWith("% of ") ? "percentage points" : unit;

// Very small movements in a published share can come from rounding. Keep
// both original values even when the displayed difference merits a caution.
export function precisionNote(delta, unit) {
  return differenceUnit(unit)==="percentage points" && Math.abs(delta)>0 && Math.abs(delta)<0.000001
    ? "This difference is below one millionth of a percentage point and may reflect rounding." : "";
}

export function warning(row) {
  return /\b(provisional|preliminary|partial|incomplete)\b/i.test(row?.detail || "") ? row.detail : "";
}

// Match every compact latest pair to its enclosing period and saved hashes.
// Deliberately keep measurements from unrelated units in chronological order.
export function recentRows(index, feed) {
  const groups=new Set(), entries=[];
  let expected=0;
  for (const d of Object.values(index.drawers))
    for (const r of Object.values(d.periods)) expected+=(r.adjacent??r).changed;
  if (index.checked!==feed.checked || expected!==index.latest_changes) throw Error("Revision index changed");
  for(const pair of feed.pairs){
    const {drawer,period,observed,saved,records}=pair;
    const meta=index.drawers[drawer], ref=meta?.periods?.[period], group=drawer+"/"+period;
    if(!ref || groups.has(group) || pair.first!==(ref.previous??ref.first) || pair.last!==ref.last ||
       !records.length || records.length!==(ref.adjacent??ref).changed || !(Date.parse(saved)>=Date.parse(observed)))
      throw Error("Mismatched latest pair");
    groups.add(group);
    const ids=new Set();
    for(const row of records){
      if(ids.has(row.id) || !Number.isFinite(row.x) || !Number.isFinite(row.y) || row.x===row.y)
        throw Error("Invalid numeric change");
      ids.add(row.id);
      const params=new URLSearchParams({drawer,period,id:row.id,earlier:ref.editions-2,later:ref.editions-1});
      entries.push({...row,drawer,period,observed,saved,collection:meta.name,rate:meta.rate,
        delta:difference(row.x,row.y),href:"?"+params,
        underway:partial(meta.rate,period,observed)});
    }
  }
  if(entries.length!==expected) throw Error("Incomplete numeric changes");
  return entries.sort((a,b)=>Date.parse(b.saved)-Date.parse(a.saved)||b.period.localeCompare(a.period));
}

export function recentCSV(entries) {
  return csv([["collection","period","record_id","name","earlier_saved_utc","later_saved_utc","earlier","later",
    "unit","change","change_unit","period_underway_at_first_save","earlier_flag","later_flag","precision_note","comparison"],
    ...entries.map(r=>[r.drawer,r.period,r.id,r.name,r.observed,r.saved,r.x,r.y,r.unit,r.delta,
      differenceUnit(r.unit),r.underway,r.earlier,r.later,precisionNote(r.delta,r.unit),"https://coolcode.ca/datadrawer/revisions/"+r.href])]);
}

// A stale or modified compact feed can have the right counts and unchanged
// source IDs. Match its bytes before relying on any example or export.
export async function verifyRecent(buffer,digest) {
  const result=await crypto.subtle.digest("SHA-256",buffer);
  const actual=Array.from(new Uint8Array(result),x=>x.toString(16).padStart(2,"0")).join("");
  if(actual!==digest)throw Error("Revision feed changed");
  return JSON.parse(new TextDecoder().decode(buffer));
}
