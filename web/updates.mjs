import { $, el, link, stamp, fold, get } from "./shared.mjs";
import { yearOnly } from "./discover.mjs";

export function schedule(minutes) {
  if (!minutes) return "Every run";
  if (minutes % 1440 === 0)
    return minutes === 1440
      ? "Daily"
      : minutes === 10080
        ? "Weekly"
        : "Every " + minutes / 1440 + " days";
  return minutes % 60 === 0
    ? "Every " + minutes / 60 + " hours"
    : "Every " + minutes + " minutes";
}
export function coverage(k, d) {
  const format = (t) =>
    yearOnly(k, d) ? t.slice(0, 4) : t.includes("T") ? stamp(t) : t;
  return !d.first
    ? "No readings yet"
    : d.first === d.last
      ? format(d.last)
      : format(d.first) + " – " + format(d.last);
}
export function credit(k, d) {
  if (d.stat_product)
    return (
      "Adapted from Statistics Canada, " +
      d.stat_product +
      ", " +
      coverage(k, d) +
      ". This does not constitute an endorsement by Statistics Canada of this product."
    );
  return d.attribution || d.publisher;
}
export function verification(d) {
  const box = el("div");
  box.append(el("span", stamp(d.checked)));
  if (d.checked_run && /^\d+$/.test(d.checked_run))
    box.append(
      " · ",
      link(
        "Actions run",
        "https://github.com/jsdyer/datadrawer/actions/runs/" + d.checked_run,
      ),
    );
  else if (d.checked_method) box.append(" · " + d.checked_method);
  if (d.errors?.length)
    box.append(
      el(
        "p",
        "Latest attempt " +
          stamp(d.attempted) +
          " needs attention. " +
          d.errors.join(" · "),
        "checkError",
      ),
    );
  return box;
}
export function updates(data) {
  const section = $("updates"),
    list = $("updateList"),
    q = $("updateFilter");
  const method = $("inputMethod"), service = $("inputService"), health = $("inputHealth");
  const params = new URLSearchParams(location.search);
  const methods = new Map(Array.from(method.options, o => [o.value, o.text]));
  let directory = {};
  const names = (item) => Object.keys(item?.links || {});
  function indexServices() {
    const box = $("serviceIndex");
    const counts = {};
    for (const type of ["open", "key"]) {
      const totals = new Map();
      for (const item of Object.values(directory)) {
        if (item.method !== type) continue;
        for (const name of names(item)) {
          const t = totals.get(name) || { collections: 0, charts: 0 };
          t.collections++;
          t.charts += item.charts;
          totals.set(name, t);
        }
      }
      counts[type] = totals.size;
      if (!totals.size) continue;
      const list = el("ul");
      for (const name of [...totals.keys()].sort((a,b) => a.localeCompare(b))) {
        const { collections, charts } = totals.get(name);
        const row = el("li");
        const query = new URLSearchParams({view: "archive", inputs: type, service: name});
        row.append(link(name, "?" + query + "#updates"), el("small",
          collections + (collections === 1 ? " collection" : " collections") +
          " · " + charts.toLocaleString("en-CA") + (charts === 1 ? " chart" : " charts")));
        list.append(row);
      }
      box.append(el("h3", methods.get(type)), list);
    }
    box.hidden = false;
    return counts;
  }
  q.value = params.get("sourceQuery") || "";
  if (params.get("health") === "errors" || params.get("health") === "ok")
    health.value = params.get("health");
  function services() {
    const counts = new Map();
    for (const item of Object.values(directory)) {
      if (!["open", "key"].includes(item.method) || (method.value && item.method !== method.value)) continue;
      for (const name of names(item)) counts.set(name, (counts.get(name) || 0) + 1);
    }
    const prev = service.value;
    service.replaceChildren(new Option("All services", ""));
    for (const name of [...counts.keys()].sort())
      service.add(new Option(name + " (" + counts.get(name) + ")", name));
    service.value = counts.has(prev) ? prev : "";
    service.disabled = !counts.size;
  }
  const entries = Object.entries(data.drawers).sort(
    ([, a], [, b]) =>
      Number(!!b.errors.length) - Number(!!a.errors.length) ||
      a.name.localeCompare(b.name),
  );
  function render() {
    const words = fold(q.value).trim().split(/\s+/);
    const selected = new URLSearchParams({view:"archive"});
    for (const [k,v] of Object.entries({inputs:method.value, service:service.value,
        health:health.value, sourceQuery:q.value.trim()})) if (v) selected.set(k,v);
    $("inputShare").href = "?" + selected + "#updates";
    if (location.hash === "#updates" && Object.keys(directory).length && params.get("view") === "archive")
      history.replaceState(null, "", $("inputShare").href);
    list.replaceChildren();
    for (const [k, d] of entries) {
      const item = directory[k];
      if (method.value && item?.method !== method.value) continue;
      if (service.value && !names(item).includes(service.value)) continue;
      if (health.value && Boolean(d.errors.length) !== (health.value === "errors")) continue;
      const cadence =
        d.adapter === "reviewed" ? "Manual review" : schedule(d.minutes);
      if (
        !words.every((w) =>
          fold(
            [
              d.name,
              item?.aliases, methods.get(item?.method), ...names(item),
              d.publisher,
              d.terms,
              d.keywords,
              cadence,
              d.errors.length ? "needs attention" : "",
            ].join(" "),
          ).includes(w),
        )
      )
        continue;
      const card = el("article"),
        heading = el("h3");
      heading.append(
        d.periods
          ? link(
              d.name,
              "?scope=" +
                encodeURIComponent(k) +
                "&drawer=" +
                encodeURIComponent(k) +
                "#find",
            )
          : d.name,
      );
      const source = el("p");
      source.append(link(d.publisher, d.url), " · ", link(d.terms, d.licence));
      const checks = el("div");
      checks.append(
        el("b", cadence),
        " · Last successful check ",
        verification(d),
      );
      card.append(
        heading,
        el("p", "Data coverage · " + coverage(k, d)),
        checks,
        source,
      );
      if (item) {
        const line = el("p", methods.get(item.method) + " · ");
        names(item).forEach((name,i) => {
          if (i) line.append(" · ");
          line.append(link(name, item.links[name]));
        });
        card.append(line);
        if (item.charts) card.append(link("Browse " + item.charts.toLocaleString("en-CA") +
          (item.charts === 1 ? " chart" : " charts") + " →", item.pictures));
      }
      if (d.stat_product || d.attribution)
        card.append(el("small", credit(k, d)));
      list.append(card);
    }
    $("shownUpdates").textContent =
      list.childElementCount + " of " + entries.length + " collections";
  }
  q.oninput = render;
  method.onchange = () => { services(); render(); };
  service.onchange = health.onchange = render;
  get("./data/inputs.json").then((rows) => {
    if (entries.some(([k]) => !rows[k]) || Object.keys(rows).length !== entries.length)
      throw Error("Directory update in progress");
    directory = rows;
    const counts = indexServices();
    $("inputTotals").textContent = counts.open + " services without a key · " +
      counts.key + " with a key · " + entries.length + " collections in total. Menu counts show collections per service.";
    method.querySelector('option[value="key"]').hidden = !counts.key;
    method.disabled = false;
    if (methods.has(params.get("inputs")) && (counts.key || params.get("inputs") !== "key")) method.value = params.get("inputs");
    services();
    if ([...service.options].some(o => o.value === params.get("service")))
      service.value = params.get("service");
    render();
  }).catch(() => {
    $("inputTotals").textContent = "The API directory could not load. Showing the ordinary collection list. Try refreshing.";
  });
  render();
  function reveal() {
    if (location.hash === "#updates") {
      section.open = true;
      section.scrollIntoView();
    }
  }
  addEventListener("hashchange", reveal);
  reveal();
}
