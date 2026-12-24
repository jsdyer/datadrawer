import { fold } from "./shared.mjs";
// Always compare against the whole published year, even during a station search.
export function stationStanding(rows, id) {
  const ranked = rows.filter(r => Number.isSafeInteger(r.value) && r.value >= 0)
    .sort((a, b) => b.value - a.value || a.name.localeCompare(b.name, "en-CA"));
  const station = ranked.find(r => r.id === id);
  const total = ranked.reduce((n, r) => n + r.value, 0);
  if (!station || !total) return null;
  const rank = ranked.findIndex(r => r.value === station.value) + 1;
  const tied = ranked[rank]?.value === station.value;
  const pair = ranked.slice(rank, rank + 2);
  const result = { station, rank, tied, count: ranked.length, total };
  // Avoid picking an arbitrary pair when a tie straddles the cut.
  if (tied || pair.length < 2 || pair[1].value === ranked[rank + 2]?.value) return result;
  const combined = pair[0].value + pair[1].value;
  return { ...result, pair, combined, gap: station.value - combined };
}
export function latest(entries, index) {
  const chosen = new Map();
  for (const e of entries)
    if (index[e.period]?.hash === e.hash) chosen.set(e.period, e);
  return [...chosen.values()].sort((a, b) => a.period.localeCompare(b.period));
}
export function match(r, q) {
  const s = fold([r.id, r.name, r.detail].join(" "));
  return fold(q)
    .trim()
    .split(/\s+/)
    .every((x) => s.includes(x));
}
export function delta(a, b) {
  if (!a || !b || a.unit !== b.unit || a.value == null || b.value == null)
    return null;
  return b.value - a.value;
}
export function changed(a, b) {
  return (
    !a || !b || ["name", "unit", "detail", "value"].some((k) => a[k] !== b[k])
  );
}
export function csv(rows) {
  return (
    rows
      .map((r) =>
        r
          .map((x) => {
            let s = String(x ?? "");
            if (typeof x === "string" && /^[\s]*[=+@-]/.test(s)) s = "'" + s;
            return '"' + s.replaceAll('"', '""') + '"';
          })
          .join(","),
      )
      .join("\r\n") + "\r\n"
  );
}
