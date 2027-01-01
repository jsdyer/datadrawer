import { csv } from "../../model.mjs";
import { fold } from "../../shared.mjs";

export const allFlags = report => report.groups.flatMap(group =>
  group.hits.map(hit => ({group, hit, drawer:group.drawer, saved:group.saved})));

export function focus(hit) {
  return !(hit.flags.length === 1 && hit.flags[0] === "old");
}

export function find(rows, {drawer, reason, search}) {
  const words = fold(search || "").split(/\s+/).filter(Boolean);
  return rows.filter(({haystack, drawer:key, hit}) => {
    if (drawer && drawer !== key) return false;
    if (reason && (!hit || !(reason === "focus" ? focus(hit) : hit.flags.includes(reason)))) return false;
    return words.every(word => haystack.includes(word));
  });
}

export function comparison({group:g, hit:h}) {
  if (g.period === "permits" || g.earlier == null) return null;
  if (g.period === "targets") return "../#standard";
  return "../../revisions/?" + new URLSearchParams({drawer:g.drawer, period:g.period,
    id:h.id, earlier:g.earlier, later:g.later});
}

export function bucket(g) {
  return "../../data/" + encodeURIComponent(g.drawer) + "/" + encodeURIComponent(g.file);
}

export function exportFlags(records, origin) {
  return csv([["collection","period","record_id","record","flags","earlier_utc","later_utc",
    "old_name","old_value","value","old_unit","unit","old_area","area","old_met","met",
    "old_count","count","old_total","total","open_period","provisional","earlier_index","later_index",
    "earlier_hash","later_hash","earlier_source","later_source","saved_file","comparison"],
    ...records.map(({group:g,hit:h}) => {
      const url = comparison({group:g,hit:h});
      return [g.drawer,g.period,h.id,h.name,h.flags.join("|"),g.observed,g.saved,
        h.old_name ?? h.name,h.x,h.y,h.old_unit ?? h.unit,h.unit,h.old_area,h.area,
        h.old_met,h.met,h.old_count,h.count,h.old_total,h.total,!!g.open_period,!!h.provisional,
        g.earlier,g.later,g.before,g.after,g.prior_source ?? g.source,g.source,
        new URL(bucket(g),origin).href,url ? new URL(url,origin).href : ""];
    })]);
}
