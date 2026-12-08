// Each year is independent. Never compare two units or substitute a nearby year.
export function pairs(
  first,
  last,
  meta,
  { words = "", group = "", gaps = false } = {},
) {
  const norm = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  const terms = norm(words).split(/\s+/).filter(Boolean),
    buckets = [];
  for (const k of Object.keys(meta)) {
    if (group && group !== k) continue;
    const d = meta[k],
      found = new Map();
    for (const [year, source] of [first, last].entries()) {
      for (const [id, name, unit, value] of source[k] || []) {
        const key = JSON.stringify([id, unit]);
        if (!found.has(key))
          found.set(key, {
            k,
            id,
            name,
            unit,
            values: [null, null],
            labels: [],
          });
        const r = found.get(key);
        r.values[year] = value;
        r.name = name;
        r.labels.push(name);
      }
    }
    const rows = [...found.values()].filter((r) => {
      if (!gaps && r.values.includes(null)) return false;
      const own = norm([r.id, ...r.labels].join(" "));
      r.score = terms.filter((t) => own.includes(t)).length;
      const hay = norm(
        [
          r.id,
          ...r.labels,
          r.unit,
          d.name,
          d.keywords,
          d.publisher,
          d.question,
        ].join(" "),
      );
      return terms.every((t) => hay.includes(t));
    });
    rows.sort(
      (a, b) =>
        b.score - a.score ||
        Number(a.values.includes(null)) - Number(b.values.includes(null)) ||
        Number(b.id === d.default) - Number(a.id === d.default) ||
        a.name.localeCompare(b.name),
    );
    if (rows.length) buckets.push(rows);
  }
  buckets.sort((a, b) => b[0].score - a[0].score);
  // Round-robin so one large table never fills the first screen.
  const result = [];
  for (let i = 0; buckets.some((b) => b.length > i); i++)
    for (const b of buckets) if (b[i]) result.push(b[i]);
  return result;
}
export function scale(values) {
  const lo = Math.min(0, ...values),
    hi = Math.max(0, ...values),
    width = hi - lo || 1;
  return {
    zero: (100 * Math.abs(lo)) / width,
    bar: (v) => ({
      left: (100 * (Math.min(0, v) - lo)) / width,
      width: (100 * Math.abs(v)) / width,
    }),
  };
}
export function record(r, years) {
  const shown = years.filter((y, i) => r.values[i] != null).sort();
  return (
    "../?" +
    new URLSearchParams({
      drawer: r.k,
      id: r.id,
      from: shown[0] + "-01",
      to: shown.at(-1) + "-01",
    }) +
    "#explore"
  );
}

// A lead in the first joint observation alone says nothing about a switch.
export function mobileLead(rows) {
  const both = (y) =>
    Number.isFinite(rows[y]?.mobile) && Number.isFinite(rows[y]?.phones);
  const year = Object.keys(rows)
    .map(Number)
    .sort((a, b) => a - b)
    .find((y) => both(y) && rows[y].mobile > rows[y].phones);
  return year === undefined ? null : { year, adjacent: both(year - 1) };
}
export function segments(rows, key) {
  const pieces = [];
  let previous;
  for (const y of Object.keys(rows)
    .map(Number)
    .sort((a, b) => a - b)) {
    if (!Number.isFinite(rows[y][key])) continue;
    if (previous !== y - 1) pieces.push([]);
    pieces.at(-1).push([y, rows[y][key]]);
    previous = y;
  }
  return pieces;
}
