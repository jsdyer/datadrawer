import { el, fmt, get, link } from "./shared.mjs";
import { dateText } from "./mix.mjs";

// Both bars use exactly the selected date. Never substitute a nearby observation.
export function snapshot(series, keys, date, dollars = null) {
  return keys.map((key) => {
    const [name, readings] = series[key];
    const raw = readings[date] ?? null;
    const value = dollars === null ? raw : raw > 0 ? dollars / raw : null;
    return { name, raw, value };
  });
}

const rounded = (v) => v.toLocaleString("en-CA", { maximumFractionDigits: 2 });

// A common zero keeps opposite signs on opposite sides of the baseline.
export function barScale(rows) {
  const values = rows.map(r => r.value ?? 0);
  const low = Math.min(0, ...values), high = Math.max(0, ...values);
  const span = high - low || 1;
  return values.map(v => ({
    zero: -100 * low / span || 0,
    start: 100 * (Math.min(v, 0) - low) / span,
    width: 100 * Math.abs(v) / span,
  }));
}

export function comparePanel(c, d) {
  const { rate } = c.group;
  const { comparison } = d;
  const food = c.k === "usfood";
  const kind = comparison.kind || {medicare: "Enrollment measure", oshainspections: "Inspection count", uspatents: "Patent type", weblanguages: "Language", webfetch: "Outcome", webprotocol: "Protocol", websize: "Measure",
    usagencies: "Measure", onlinesales: "Retail group", transitmodes: "Mode", releasecalendar: "Package"}[c.k];
  const panel = el("details", null, "worldCompare");
  const title = food
    ? "What could US$10 buy?"
    : c.k === "usfailures"
      ? "Compare states in the same year"
      : c.k === "treasuryrates"
        ? "Compare interest rates in the same month"
      : kind ? "Compare two " + kind.toLowerCase() + "s in the same " + (rate === "month" ? "month" : "year")
      : "Compare places in the same year";
  const status = el("p", "Opening saved figures…");
  panel.append(el("summary", comparison.heading || title), status);
  const fields = el("div", null, "worldFields");
  const picks = [el("select"), el("select")];
  const results = el("div");
  results.setAttribute("aria-live", "polite");
  const budget = el("input");
  budget.type = "number";
  budget.min = "0.01";
  budget.max = "1000000";
  budget.step = "0.01";
  budget.value = "10";
  budget.oninput = render;
  let series, date, loading = false;

  function render() {
    if (!series || !panel.open) return;
    if (food && (!budget.value || !budget.validity.valid)) {
      results.textContent = "Enter a budget from US$0.01 to US$1,000,000.";
      return;
    }
    const keys = picks.map((s) => s.value);
    const rows = snapshot(series, keys, date, food ? budget.valueAsNumber : null);
    const bars = barScale(rows);
    const unit = food ? "pounds if you spent the whole budget on one food" : d.unit;
    results.replaceChildren(el("strong", dateText(date, rate) + " · " + unit));
    for (const [i, { name, value, raw }] of rows.entries()) {
      const price = food && raw !== null ? " at US$" + raw.toFixed(3) + "/lb" : "";
      const note = comparison.flags?.[date]?.[keys[i]] ||
        (comparison.provisional?.[date]?.includes(keys[i]) ? "provisional" : "");
      const flag = note ? " (" + note + ")" : "";
      const reading = food && value !== null ? rounded(value) + " lb" : fmt(value);
      const line = el("div", name + " · " + (value === null ? "No reading" : reading + price + flag));
      const track = el("div", null, "worldTrack");
      const bar = el("span");
      track.style.setProperty("--zero", bars[i].zero + "%");
      bar.style.marginLeft = bars[i].start + "%";
      bar.style.width = bars[i].width + "%";
      track.hidden = value === null;
      track.append(bar);
      line.append(track);
      results.append(line);
    }
    if (rows.every((r) => r.value !== null) && keys[0] !== keys[1]) {
      const gap = Math.abs(rows[0].value - rows[1].value);
      const units = food ? "lb" : c.k === "leavinghome" ? "years" : c.k === "hotdays" ? "days" : unit.startsWith("%") ? "percentage points" : unit;
      const amount = gap > 0 && gap < 0.01 ? "under 0.01" : rounded(gap);
      results.append(el("p", "Difference · " + amount + " " + (comparison.differenceUnit || units)));
    }
    const params = new URLSearchParams({ drawer: c.k, id: keys[0] });
    if (keys[1] !== keys[0]) params.set("compare", keys[1]);
    results.append(link(food ? "Chart these prices over time →" : "Chart this selection over time →",
      "?" + params + "#explore"));
    params.set("from", date);
    params.set("to", date);
    results.append(" · ", link("Check this date", "?" + params + "#explore"));
  }

  panel.ontoggle = async () => {
    if (series) return render();
    if (!panel.open || loading) return;
    loading = true;
    status.textContent = "Opening saved figures…";
    try {
      const data = await get("./feed/" + comparison.file);
      const keys = Object.keys(data).sort((a, b) => data[a][0].localeCompare(data[b][0]));
      const other = d.other || (comparison.default !== c.id
        ? comparison.default : keys.find((key) => key !== c.id));
      if (!data[c.id] || !data[other]) throw Error("Selection unavailable");
      for (const [i, picker] of picks.entries()) {
        picker.replaceChildren(...keys.map((key) => new Option(data[key][0], key)));
        picker.value = i ? other : c.id;
        picker.onchange = render;
        const label = el("label", (food ? "Food " : c.k === "treasuryrates" ? "Security " : (kind || "Place") + " ") + (i + 1));
        label.append(picker);
        fields.append(label);
      }
      if (food) {
        const label = el("label", "Budget in US dollars");
        label.append(budget);
        fields.append(label);
      }
      status.textContent = food
        ? "Move the date slider above. Prices use dollars of the day. Amounts ignore package sizes."
        : "Move the date slider above. Both bars use the same source and date.";
      panel.append(fields, results);
      series = data;
      render();
    } catch {
      status.textContent = "This comparison could not load. Reopen it to retry or use the full chart.";
    } finally {
      loading = false;
    }
  };
  return { panel, update(t) { date = t; render(); } };
}
