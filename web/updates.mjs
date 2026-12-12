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
  if (d.checked_access) box.append(" · " + d.checked_access);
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
export function filterApis(rows, query) {
  const words = fold(query).trim().split(/\s+/).filter(Boolean);
  const index = rows.map(api => ({
    api, title: fold(api.name),
    text: fold([api.name, api.access, api.refresh, api.tool, api.join_fields,
                api.use, api.endpoint, api.trip_updates].join(" ")),
  }));
  // If a short query is a named provider, match it as a word. For example,
  // STM should find Montréal transit without matching "adjustments".
  const exact = new Set(words.filter(w => /^[a-z0-9]{2,5}$/.test(w) &&
    index.some(r => r.title.split(/[^a-z0-9]+/).includes(w))));
  const matches = index.filter(({text}) => words.every(w =>
    exact.has(w) ? text.split(/[^a-z0-9]+/).includes(w) : text.includes(w)));
  const score = r => words.filter(w => r.title.includes(w)).length;
  return matches.sort((a,b) => score(b)-score(a) || a.api.name.localeCompare(b.api.name))
    .map(r => r.api);
}
export function updates(data) {
  const section = $("updates"),
    list = $("updateList"),
    q = $("updateFilter");
  const method = $("inputMethod"), service = $("inputService"), health = $("inputHealth");
  const region = $("inputRegion"), agency = $("inputAgency"), tool = $("inputTool");
  const params = new URLSearchParams(location.search);
  const isInternational = (area) => Boolean(area) && area !== "Canada" && area !== "Space / other non-geographic";
  const matchesRegion = (item) => !region.value || (region.value === "international"
    ? isInternational(item?.region) : item?.region === region.value);
  const guideList = $("sourceGuideList");
  const apiList = $("savedApiList");
  $("savedApis").addEventListener("toggle", async () => {
    if (!$("savedApis").open || !$("apiFilter").disabled) return;
    try {
      const { candidates, companion_tools = [] } = await get("./data/api-register.json");
      const search = $("apiFilter"), live = $("companionList");
      search.value = params.get("apiQuery") || "";
      function display() {
        const active = filterApis(companion_tools, search.value);
        const future = filterApis(candidates, search.value);
        const selected = new URLSearchParams({view:"archive",apis:"1"});
        if (search.value.trim()) selected.set("apiQuery", search.value.trim());
        $("apiShare").href = "?" + selected + "#updates";
        $("apiShare").hidden = !search.value.trim();
        live.scrollTop = apiList.scrollTop = 0;
        $("apiMatches").textContent = active.length || future.length
          ? active.length + " in use · " + future.length + " recorded for later"
          : "No matching services. Try a tool name or a different term.";
        $("companionHeading").hidden = !active.length;
        $("candidateHeading").hidden = !future.length;
        live.replaceChildren(...active.map(api => {
          const row = el("li"), info = el("details");
          row.append(link(api.name, api.view), " · " + (api.refresh || api.access), el("p",api.use));
          info.append(el("summary", "Endpoint and fields"), el("p", "Access via " + api.access), el("code", api.endpoint), el("p", api.join_fields));
          if (api.trip_updates) info.append(el("p","Trip updates"),el("code",api.trip_updates));
          row.append(info);
          return row;
        }));
        apiList.replaceChildren(...future.map(api => {
          const row = el("li");
          row.append(link(api.name, api.documentation), " · " + api.access + ". " + api.use);
          return row;
        }));
      }
      search.disabled = false;
      search.oninput = display;
      display();
    } catch {
      $("apiMatches").textContent = "The API register could not load. Close and reopen to try again.";
    }
  });
  $("sourceGuides").addEventListener("toggle", async () => {
    if (!$("sourceGuides").open || guideList.childElementCount) return;
    try {
      const records = await get("./data/source-guides.json");
      guideList.replaceChildren(...records.map(record => {
        const li = el("li");
        li.append(link(record.title, record.url), " · " + record.kind + ". " + record.use);
        return li;
      }));
    } catch {
      guideList.textContent = "The companion directory could not load.";
    }
  });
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
      if (!matchesRegion(item) || (agency.value && !item.federal_agencies?.includes(agency.value)) ||
          !["open", "key"].includes(item.method) || (method.value && item.method !== method.value)) continue;
      for (const name of names(item)) counts.set(name, (counts.get(name) || 0) + 1);
    }
    const prev = service.value;
    service.replaceChildren(new Option("All services", ""));
    for (const name of [...counts.keys()].sort())
      service.add(new Option(name + " (" + counts.get(name) + ")", name));
    service.value = counts.has(prev) ? prev : "";
    service.disabled = !counts.size;
  }
  function agencies(selected) {
    const counts = new Map();
    for (const item of Object.values(directory)) {
      if (!matchesRegion(item)) continue;
      for (const name of item.federal_agencies || []) counts.set(name, (counts.get(name) || 0) + 1);
    }
    agency.replaceChildren(new Option("All publishers", ""));
    for (const name of [...counts.keys()].sort())
      agency.add(new Option(name + " (" + counts.get(name) + ")", name));
    agency.value = counts.has(selected) ? selected : "";
    agency.disabled = !counts.size;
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
        region:region.value, agency:agency.value, health:health.value, tool:tool.value, sourceQuery:q.value.trim()})) if (v) selected.set(k,v);
    $("inputShare").href = "?" + selected + "#updates";
    if (location.hash === "#updates" && Object.keys(directory).length && params.get("view") === "archive" && !$("savedApis").open)
      history.replaceState(null, "", $("inputShare").href);
    list.replaceChildren();
    for (const [k, d] of entries) {
      const item = directory[k];
      const connections = item?.connections || [];
      if (tool.value === "all" ? !connections.length : tool.value && !connections.some(c => c.tool === tool.value)) continue;
      if (!matchesRegion(item) || (method.value && item?.method !== method.value)) continue;
      if (agency.value && !item?.federal_agencies?.includes(agency.value)) continue;
      if (service.value && !names(item).includes(service.value)) continue;
      if (health.value && Boolean(d.errors.length) !== (health.value === "errors")) continue;
      const cadence =
        d.adapter === "reviewed" ? "Manual review" : schedule(d.minutes);
      if (
        !words.every((w) =>
          fold(
            [
              d.name, d.question, ...Object.values(d.labels || {}),
              item?.aliases, item?.region, ...(item?.federal_agencies || []), methods.get(item?.method), ...names(item),
              ...connections.map(c => [c.title, c.fields.join(" "), c.use, c.limit].join(" ")),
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
        const line = el("p", item.region + " · " + methods.get(item.method) + " · ");
        names(item).forEach((name,i) => {
          if (i) line.append(" · ");
          if (item.request?.method === "POST" && name === item.request.service)
            line.append(link(name, item.request.documentation));
          else line.append(link(name, item.links[name]));
        });
        card.append(line);
        if (item.file) card.append(link("Open the published data file", item.file));
        for (const req of [item.request, ...(item.additional_requests || [])].filter(Boolean)) {
          const details = el("details"), code = el("code");
          code.textContent = req.method + " " + req.url;
          const endpoint = el("p");
          endpoint.style.overflowWrap = "anywhere";
          endpoint.append(code);
          details.append(el("summary", req.name || "API request for reuse"), endpoint,
            el("p", req.format + " · " + req.access + ". " + req.selection));
          if (req.body) {
            const body = el("pre", JSON.stringify(req.body, null, 2));
            body.style.cssText = "white-space:pre-wrap;overflow-wrap:anywhere";
            details.append(el("p", "Content-Type: application/json"), body);
          }
          for (const [name, value] of Object.entries(req.headers || {}))
            details.append(el("p", name + ": " + value));
          details.append(link("Publisher documentation", req.documentation));
          card.append(details);
        }
        if (connections.length) {
          const details = el("details");
          details.append(el("summary", "Potential tool connections"));
          for (const c of connections) {
            const heading = el("p");
            heading.append(link(c.title, c.url), " · " + c.status);
            details.append(heading, el("p", c.use), el("p", "Matching fields · " + c.fields.join(", ")), el("p", c.limit));
          }
          card.append(details);
        }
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
  region.onchange = () => { agencies(agency.value); services(); render(); };
  agency.onchange = method.onchange = () => { services(); render(); };
  tool.onchange = service.onchange = health.onchange = render;
  get("./data/inputs.json").then((rows) => {
    if (entries.some(([k]) => !rows[k]) || Object.keys(rows).length !== entries.length)
      throw Error("Directory update in progress");
    directory = rows;
    const regions = new Map();
    const rowsByScope = Object.values(directory);
    const relatedTools = new Map();
    for (const item of rowsByScope)
      for (const c of item.connections || []) relatedTools.set(c.tool, c.title);
    for (const [id, title] of [...relatedTools].sort((a,b) => a[1].localeCompare(b[1])))
      tool.add(new Option(title, id));
    if ([...tool.options].some(o => o.value === params.get("tool"))) tool.value = params.get("tool");
    tool.disabled = false;
    const internationalCount = rowsByScope.filter(item => isInternational(item.region)).length;
    for (const item of rowsByScope) regions.set(item.region, (regions.get(item.region) || 0) + 1);
    region.add(new Option("International (" + internationalCount + ")", "international"));
    for (const name of [...regions.keys()].sort())
      region.add(new Option(name + " (" + regions.get(name) + ")", name));
    if ([...region.options].some(o => o.value === params.get("region"))) region.value = params.get("region");
    region.disabled = false;
    const counts = indexServices();
    $("inputTotals").textContent = counts.open + " services without a key · " +
      counts.key + " with a key · " + entries.length + " collections in total. " + internationalCount + " cover places outside Canada or multiple countries. Menu counts show collections per service.";
    method.querySelector('option[value="key"]').hidden = !counts.key;
    method.disabled = false;
    if (methods.has(params.get("inputs")) && (counts.key || params.get("inputs") !== "key")) method.value = params.get("inputs");
    agencies(params.get("agency"));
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
      if (params.get("apis") === "1") $("savedApis").open = true;
      ($("savedApis").open ? $("savedApis") : section).scrollIntoView();
    }
  }
  addEventListener("hashchange", reveal);
  reveal();
}
