import { $, el, link, fmt } from "./shared.mjs";
export function organizationLinks(value) {
  const name = value.trim();
  return [
    ["Corporate registrations", "corporateghosts", "q"],
    ["Federal lobbying", "lobbytrail", "query"],
    ["Grants and contributions", "granttrail", "q"],
    ["Contracts", "contractpatterns", "q"],
  ].map(([label, k, key]) => [
    label,
    "/" + k + "/" + (name ? "#" + new URLSearchParams({ [key]: name }) : ""),
  ]);
}
export function setupTrails() {
  const update = () =>
    $("orgLinks").replaceChildren(
      ...organizationLinks($("organization").value).map(([label, url]) =>
        link(label, url),
      ),
    );
  $("organization").oninput = update;
  update();
}
export function calendar(entries, id, onPick) {
  const box = $("calendar");
  box.replaceChildren();
  box.hidden = !entries;
  if (!entries) return;
  const dates = new Map(entries.map((e) => [e.period, e.map.get(id)]));
  const months = [
    ...new Set([...dates.keys()].map((t) => t.slice(0, 7))),
  ].reverse();
  const picker = el("select");
  for (const m of months) picker.add(new Option(m, m));
  const label = el("label", "Month ");
  label.append(picker);
  const grid = el("div", null, "days"),
    caption = el("p"),
    detail = el("p", "Choose a day to compare it on the chart.");
  detail.setAttribute("aria-live", "polite");
  box.append(
    el("h2", "Fine particles by day"),
    label,
    caption,
    grid,
    detail,
    link("Check wildfire evidence in Fire Footprints", "/firefootprints/"),
    el(
      "p",
      "Daily averages in µg/m³. Darker cells have higher concentrations within this month. A dash means no usable reading. These colours do not indicate a health threshold or prove a fire caused a reading.",
    ),
  );
  function draw() {
    const m = picker.value,
      first = new Date(m + "-01T00:00Z"),
      n = new Date(
        Date.UTC(first.getUTCFullYear(), first.getUTCMonth() + 1, 0),
      ).getUTCDate();
    const days = Array.from(
      { length: n },
      (_, i) => m + "-" + String(i + 1).padStart(2, "0"),
    );
    const values = days.map((t) => dates.get(t)?.value).filter(Number.isFinite);
    const max = Math.max(0, ...values);
    caption.textContent = values.length
      ? values.length +
        " measured days · " +
        fmt(Math.min(...values)) +
        " to " +
        fmt(Math.max(...values)) +
        " µg/m³"
      : "No measured days here.";
    detail.textContent = "Choose a day to compare it on the chart.";
    grid.replaceChildren(
      ...["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"].map((d) => el("strong", d)),
    );
    days.forEach((t, i) => {
      const r = dates.get(t),
        b = el("button", i + 1);
      b.type = "button";
      b.disabled = !Number.isFinite(r?.value);
      if (i === 0) b.style.gridColumnStart = first.getUTCDay() + 1;
      b.append(el("small", b.disabled ? "—" : fmt(r.value)));
      b.setAttribute(
        "aria-label",
        t +
          " · " +
          (b.disabled ? "No reading" : r.value + " micrograms per cubic metre"),
      );
      if (!b.disabled) {
        const f = max ? Math.max(0, r.value) / max : 0;
        b.style.background = "hsl(184 55% " + (95 - 72 * f) + "%)";
        b.style.color = f > 0.58 ? "white" : "#071a20";
        b.onclick = () =>
          onPick(t, t + " · " + r.value + " µg/m³ · " + r.detail);
      }
      grid.append(b);
    });
  }
  picker.onchange = draw;
  draw();
  const selected = box.dataset.date;
  if (selected && dates.has(selected)) {
    picker.value = selected.slice(0, 7);
    draw();
    detail.textContent = box.dataset.detail;
  }
}
