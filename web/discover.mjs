import { $, el, fold, fmt, get, svg } from "./shared.mjs";
export const yearOnly = (k, d) => k === "licences" || d.period === "year";
export function monthFor(periods, p) {
  const months = [...new Set(periods.map((t) => t.slice(0, 7)))]
    .sort()
    .reverse();
  const a = p.get("from")?.slice(0, 7),
    b = p.get("to")?.slice(0, 7);
  const wanted = p.get("month") || (a && b && a !== b ? "all" : a || b);
  return wanted === "all" || months.includes(wanted) ? wanted : months[0];
}
export function rank(index, meta, query, scope = "") {
  const normalize = (s) =>
    fold(s)
      .replace(/co₂/g, "co2")
      .replace(/[^\p{L}\p{N}]+/gu, " ")
      .trim();
  const words = normalize(query).split(/\s+/).filter(Boolean);
  const phrase = words.join(" ");
  const groups = [];
  for (const [k, { cards, dates }] of Object.entries(index)) {
    if (scope && scope !== k) continue;
    const d = meta[k],
      broad = normalize(
        [d.name, d.question, d.keywords, d.publisher, d.unit, k].join(" "),
      );
    const title = normalize(d.name);
    const titleScore = phrase && title.includes(phrase) ? 6 : 0;
    const matches = [];
    for (const [id, name, unit, line, count] of cards) {
      const narrow = normalize(name + " " + id + " " + unit);
      const has = (s, w) =>
        w.length < 3 ? (" " + s + " ").includes(" " + w + " ") : s.includes(w);
      if (!words.every((w) => has(narrow, w) || has(broad, w))) continue;
      let score = words.reduce((v, w) => v + (has(narrow, w) ? 4 : 0), 0);
      if (phrase) {
        const label = normalize(name);
        score += titleScore;
        if (label === phrase) score += 12;
        else if (words.length > 1 && label.includes(phrase)) score += 3;
      }
      matches.push({ k, id, name, unit, line, count, dates, score });
    }
    if (matches.length) groups.push(matches.sort((a, b) => b.score - a.score));
  }
  // Offer one strong match per collection before filling with additional places.
  const order = [
    "bcmun",
    "sun",
    "internet",
    "halifax",
    "temp",
    "pop",
    "vanpermits",
    "tpl",
    "jobbank",
    "co2",
  ];
  const priority = (k) => (order.includes(k) ? order.indexOf(k) : order.length);
  groups.sort(
    (a, b) => b[0].score - a[0].score || priority(a[0].k) - priority(b[0].k),
  );
  const out = [];
  for (let i = 0; groups.length; i++) {
    for (let j = 0; j < groups.length;) {
      const g = groups[j];
      out.push(g[i]);
      if (i + 1 === g.length) groups.splice(j, 1);
      else j++;
    }
  }
  return out;
}
function mini(c) {
  const plot = svg("svg", { viewBox: "0 0 300 80", "aria-hidden": "true" });
  const pts = c.line.filter(Boolean),
    vals = pts.map((p) => p[1]);
  if (!pts.length) return el("p", "No numeric reading");
  const lo = Math.min(...vals),
    hi = Math.max(...vals),
    delta = hi - lo;
  const a = Date.parse(c.dates[pts[0][0]]),
    b = Date.parse(c.dates[pts.at(-1)[0]]);
  const x = (i) =>
    a === b ? 150 : 6 + (288 * (Date.parse(c.dates[i]) - a)) / (b - a);
  const y = (v) => (delta ? 72 - (62 * (v - lo)) / delta : 40);
  if (lo < 0 && hi > 0)
    plot.append(
      svg("line", {
        x1: 0,
        x2: 300,
        y1: y(0),
        y2: y(0),
        stroke: "#85989a",
        "stroke-dasharray": "4 3",
      }),
    );
  let path = "",
    pen = false;
  for (const p of c.line) {
    if (!p) {
      pen = false;
      continue;
    }
    const [i, v] = p;
    path += (pen ? "L" : "M") + x(i) + "," + y(v);
    pen = true;
    if (pts.length < 30 || p === pts.at(-1))
      plot.append(
        svg("circle", {
          cx: x(i),
          cy: y(v),
          r: p === pts.at(-1) ? 4 : 2,
          fill: "currentColor",
        }),
      );
  }
  plot.append(
    svg("path", {
      d: path,
      stroke: "currentColor",
      "stroke-width": 2.4,
      fill: "none",
      "stroke-linejoin": "round",
    }),
  );
  return plot;
}
// Match a named geography within the publisher's level of reporting.
// Keep counties, municipalities, provinces and countries distinct.
function subject(k, name, d) {
  const place = fold(name.split(" · ")[0]);
  if (d.indicator) return "country/" + fold(name);
  if (["ustemp", "usrain"].includes(k)) return "state/" + place;
  if (["tpl", "loans", "cards"].includes(k)) return "branch/" + fold(name);
  if (["ns", "nsbirth"].includes(k) && place !== "nova scotia")
    return "ns-county/" + place;
  if (k === "bcmun" && place !== "british columbia") return null;
  if (
    [
      "pop",
      "jobbank",
      "move",
      "bcmun",
      "ns",
      "nsbirth",
      "honey",
      "maple",
    ].includes(k)
  )
    return place === "canada" ? "country/canada" : "province/" + place;
  return null;
}
export function related(index, meta, k, id) {
  const name = index[k]?.cards.find((c) => c[0] === id)?.[1];
  if (!name) return [];
  const key = subject(k, name, meta[k]);
  if (!key) return [];
  return rank(index, meta, name.split(" · ")[0])
    .filter(
      (c) => c.k !== k && c.count && subject(c.k, c.name, meta[c.k]) === key,
    )
    .slice(0, 12);
}
export async function discover(meta, open) {
  const index = await get("./data/charts.json");
  const search = $("search"),
    scope = $("scope"),
    grid = $("gallery");
  for (const k of Object.keys(index).sort((a, b) =>
    meta[a].name.localeCompare(meta[b].name),
  ))
    scope.add(new Option(meta[k].name, k));
  for (const [k, id, compare, label] of [
    [
      "nsbirth",
      "HALIFAX-live births",
      "HALIFAX-deaths",
      "Halifax births and deaths",
    ],
    [
      "cal",
      "Bus Boarding Passengers",
      "CTrain Boarding Passengers",
      "Calgary buses and CTrain",
    ],
    ["eia", "CLETPUS", "NGETPUS", "US coal and natural gas"],
  ]) {
    if (
      [id, compare].every((key) =>
        index[k]?.cards.some((c) => c[0] === key && c[4]),
      )
    ) {
      const a = el("a", label);
      a.href =
        "?" +
        new URLSearchParams({ drawer: k, id, compare, scope: k }) +
        "#explore";
      $("comparisons").append(a);
    }
  }
  const initial = new URLSearchParams(location.search).get("scope");
  if (index[initial]) scope.value = initial;
  let limit = 6;
  function show() {
    const hits = rank(index, meta, search.value, scope.value).filter(
      (h) => h.count,
    );
    const collections = new Set(hits.map((h) => h.k)).size;
    $("found").textContent =
      fmt(hits.length) +
      (hits.length === 1 ? " chart in " : " charts in ") +
      fmt(collections) +
      (collections === 1 ? " collection. " : " collections. ") +
      (hits.length
        ? "Open a chart for exact values, dates and sources."
        : "Try a shorter search or choose all collections.");
    grid.replaceChildren();
    const maxima = new Map();
    for (const h of hits)
      if (h.count === 1) {
        const key = h.k + "|" + h.unit;
        maxima.set(key, Math.max(maxima.get(key) || 0, h.line[0][1]));
      }
    for (const c of hits.slice(0, limit)) grid.append(card(c, maxima));
    $("showMore").hidden = limit >= hits.length;
  }
  function card(c, maxima) {
    const d = meta[c.k],
      pts = c.line.filter(Boolean),
      first = pts[0],
      last = pts.at(-1);
    const period = (i) =>
      yearOnly(c.k, d)
        ? c.dates[i].slice(0, 4)
        : c.dates[i].replace("T", " ").replace("Z", " UTC");
    const params = new URLSearchParams({ drawer: c.k, id: c.id });
    if (first) {
      params.set("from", c.dates[first[0]]);
      params.set("to", c.dates[last[0]]);
    }
    if (search.value) params.set("search", search.value);
    if (scope.value) params.set("scope", scope.value);
    const a = el("a");
    a.href = "?" + params + "#explore";
    const caption = first
      ? period(first[0]) +
        (c.count > 1 ? " – " + period(last[0]) : " · one reading")
      : "No reported value";
    let visual = mini(c);
    if (c.count === 1) {
      const peak = maxima.get(c.k + "|" + c.unit) || 1;
      visual = el("div", null, "snapshot");
      visual.style.setProperty("--size", (100 * last[1]) / peak + "%");
      visual.title =
        "Relative to the largest matching single reading in this collection and unit";
    }
    a.append(
      el("small", d.name),
      el(
        "strong",
        c.k === "move" && !c.id.endsWith("-in") && !c.id.endsWith("-out")
          ? c.name + " · net moves"
          : c.name,
      ),
      visual,
      el("b", last ? fmt(last[1]) + " " + c.unit : "Unavailable"),
      el("small", caption),
    );
    a.onclick = (ev) => {
      if (ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
      ev.preventDefault();
      open(c.k, params);
      $("explore").focus();
      $("explore").scrollIntoView();
    };
    return a;
  }
  search.oninput = scope.onchange = () => {
    const u = new URL(location.href);
    for (const [k, v] of [
      ["search", search.value],
      ["scope", scope.value],
    ])
      v ? u.searchParams.set(k, v) : u.searchParams.delete(k);
    u.hash = "";
    history.replaceState(null, "", u);
    u.hash = "explore";
    if ($("share").hasAttribute("href")) $("share").href = u.href;
    limit = 6;
    show();
  };
  $("showMore").onclick = () => {
    limit += 12;
    show();
  };
  for (const b of $("examples").querySelectorAll("button"))
    b.onclick = () => {
      scope.value = "";
      search.value = b.value;
      search.oninput();
      search.focus();
    };
  function nearby() {
    const matches = related(
      index,
      meta,
      new URL(location).searchParams.get("drawer"),
      $("series").value,
    );
    $("related").hidden = !matches.length;
    $("neighbors").replaceChildren(
      ...matches.map((c) =>
        card(c, new Map([[c.k + "|" + c.unit, c.line[0]?.[1]]])),
      ),
    );
  }
  document.addEventListener("chartchange", nearby);
  show();
  nearby();
  if (location.hash === "#updates") $("updates").scrollIntoView();
  if (location.hash === "#explore") $("explore").scrollIntoView();
}
