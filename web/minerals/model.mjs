// Related goods, not a conversion between HS codes, NAPCS values and tonnage.
// HS links are individual, checked Import Trail records.
export const metals = {
  copper: {
    label: "Copper", id: "CU", production: "Recoverable copper",
    forms: {"152": "Copper ores and concentrates", "322": "Unwrought copper and alloys"},
    hs: "740311", good: "Refined copper cathodes and sections",
  },
  nickel: {
    label: "Nickel", id: "NI", production: "Recoverable nickel",
    forms: {"153": "Nickel ores and concentrates", "323": "Unwrought nickel and alloys"},
    hs: "750210", good: "Unwrought nickel, unalloyed",
  },
  iron: {
    label: "Iron", id: "FE", production: "Iron concentrates",
    forms: {"151": "Iron ores and concentrates"},
    hs: "260111", good: "Non-agglomerated iron ores and concentrates",
  },
  aluminum: {
    label: "Aluminum", id: "AL", production: "Aluminum",
    forms: {"321": "Unwrought aluminum and alloys"},
    hs: "760110", good: "Unwrought aluminum, unalloyed",
  },
};

function ordered(index) {
  let serial;
  const months = Object.keys(index.latest).sort();
  for (const m of months) {
    const now = +m.slice(0, 4) * 12 + +m.slice(5);
    if (!/^\d{4}-(0[1-9]|1[012])$/.test(m) || (serial && serial + 1 !== now))
      throw Error("Invalid month sequence");
    serial = now;
  }
  return months;
}

export function coverage(production, trade) {
  const p = ordered(production), t = ordered(trade);
  const months = p.filter(m => Object.hasOwn(trade.latest, m));
  if (!months.length) throw Error("No months shared by both archives");
  return {months, lastProduction: p.at(-1), lastTrade: t.at(-1)};
}

// Only use the edition selected in the archive index for each month.
export async function lookup(index, months, fetchFile) {
  const paths = new Set(months.map(m => index.latest[m].file));
  const editions = new Map();
  await Promise.all(Array.from(paths, async file => {
    if (!/^\d{4}s\.json$/.test(file)) throw Error("Check archive path");
    for (const doc of await fetchFile(file)) {
      const ref = index.latest[doc.period];
      if (!ref || ref.file !== file || ref.hash !== doc.hash) continue;
      const series = new Map(doc.rows.map(r => [r.id, r]));
      if (!doc.hash || editions.has(doc.period) || ref.count !== series.size || doc.rows.length !== ref.count)
        throw Error("Inconsistent monthly archive");
      editions.set(doc.period, series);
    }
  }));
  if (months.some(m => !editions.has(m))) throw Error("Missing edition");
  return editions;
}

export function comparison(data, metal, form, month) {
  const spec = metals[metal], position = data.months.indexOf(month);
  if (position < 0 || !Object.hasOwn(spec.forms, form)) throw Error("Invalid selection");
  const selected = data.months.slice(Math.max(0, position - 12), position + 1);
  return selected.map(m => {
    const rows = [data.production.get(m).get(spec.id), ...["X", "M"].map(d => data.trade.get(m).get(d + form))];
    for (const r of rows) {
      if (!r || !/^v\d+$/.test(r.vector) || !(r.value === null ? ["x", "..", "F"].includes(r.status) :
          Number.isFinite(r.value) && r.value >= 0 && ["", "p", "r"].includes(r.status)))
        throw Error("Check selected mineral records");
    }
    return {month: m, rows};
  });
}

export function change(rows) {
  if (rows.length !== 13) return "No year-earlier month in this view";
  const base = rows[0].value, last = rows.at(-1).value;
  if (base === null || last === null) return "No year-over-year comparison";
  if (!base) return "Year-earlier figure was zero";
  const pct = 100 * (last - base) / base;
  if (!pct) return "Unchanged from a year earlier";
  const text = Math.abs(pct) < .05 ? "Less than 0.1" : Math.abs(pct).toFixed(1);
  return text + "% " + (pct > 0 ? "higher" : "lower") + " than a year earlier";
}

export function historyCSV(selection, metal, form) {
  const lines = [["month", "metal", "production_stage", "traded_form", "NAPCS",
    ...["tonnes", "exports_million_CAD", "imports_million_CAD"].flatMap(s => [s, s + "_vector", s + "_status"])]];
  const spec = metals[metal];
  for (const {month, rows} of selection)
    lines.push([month, spec.label, spec.production, spec.forms[form], form,
      ...rows.flatMap(r => [r.value ?? "", r.vector, r.status])]);
  return lines.map(line => line.map(v => '"' + String(v).replaceAll('"', '""') + '"').join(",")).join("\r\n") + "\r\n";
}
