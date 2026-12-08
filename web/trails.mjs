import { $, el, link, fmt } from "./shared.mjs";
export function organizationLinks(value) {
  const name = value.trim();
  return [
    ["Corporate registrations", "corporateghosts", "q"],
    ["Merger reviews", "mergerdiary", "q"],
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
export function satellite(day, centre) {
  const [, lat, lon] = centre || [];
  const v = centre
    ? [lon - 3, lat - 2, lon + 3, lat + 2].map((n) => n.toFixed(3)).join(",")
    : "-140,47,-113,61";
  const layers =
    "Reference_Labels_15m,Reference_Features_15m,Coastlines_15m,VIIRS_NOAA20_Thermal_Anomalies_375m_Day,VIIRS_NOAA20_Thermal_Anomalies_375m_Night,VIIRS_NOAA20_CorrectedReflectance_TrueColor";
  return (
    "https://worldview.earthdata.nasa.gov/?" +
    new URLSearchParams({ v, t: day, l: layers })
  );
}
let stations;
export function calendar(entries, id, onPick, end) {
  const box = $("calendar");
  box.replaceChildren();
  box.hidden = !entries;
  if (!entries) return;
  stations ??= fetch("./data/particles/locations.json")
    .then((r) => (r.ok ? r.json() : {}))
    .catch(() => ({}));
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
        b.style.color = f > 0.72 ? "white" : "#071a20";
        if (f > 0.6 && f <= 0.72) b.style.background = "hsl(184 55% 57%)";
        b.onclick = () => onPick(t);
      }
      grid.append(b);
    });
  }
  picker.onchange = draw;
  draw();
  const selected = end;
  const reading = dates.get(selected);
  if (reading) {
    picker.value = selected.slice(0, 7);
    draw();
    detail.textContent =
      selected + " · " + reading.value + " µg/m³ · " + reading.detail;
    const context = el("span");
    detail.append(context);
    stations.then((map) => {
      const centre = map[id];
      context.append(
        el("br"),
        link(
          "Inspect satellite imagery and heat detections " +
            (centre ? "near this station" : "over BC") +
            " on " +
            selected +
            " ↗",
          satellite(selected, centre),
        ),
        el("br"),
        "NASA Worldview opens on the same calendar date" +
          (centre
            ? ", centred near the latest listed station coordinates"
            : "") +
          ". Check adjacent UTC dates too. Cloud cover and satellite timing can hide fires. A heat detection alone cannot explain the station reading.",
      );
    });
  }
}
