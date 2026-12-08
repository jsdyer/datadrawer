import { fold } from "./shared.mjs";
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
