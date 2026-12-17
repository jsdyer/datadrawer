import { csv } from "../model.mjs";

export function compare(before, after, unit = "") {
  const a = new Map(before.rows.map(r => [r.id, r]));
  const b = new Map(after.rows.map(r => [r.id, r]));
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
      versions.at(-1)?.hash !== info.last) throw Error("Archive updated. Reload to get a matching pair of editions.");
  return versions;
}

export function partial(rate,t,saved) {
  const start = new Date(t.length === 7 ? t + "-01T00:00:00Z" : t);
  if (rate === "year") start.setUTCFullYear(start.getUTCFullYear()+1);
  else if (rate === "month" || rate === "quarter") start.setUTCMonth(start.getUTCMonth()+(rate === "quarter" ? 3 : 1));
  else if (rate === "day") start.setUTCDate(start.getUTCDate()+1);
  else return false;
  return start > new Date(saved);
}
