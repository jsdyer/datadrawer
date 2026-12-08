import { $, el, link, fold, fmt, svg } from "./shared.mjs";

const references = [
  {
    title: "Halifax radio audiences in 1974",
    keywords:
      "Nova Scotia Halifax Canada radio audience share ratings BBM Bureau of Broadcast Measurement Numeris station listening CHNS CJCH CFDR CBH CHFX CHNX historical 1974 1976",
    text: "Table 8.3 in Ownership in the Broadcasting Industry covers the Halifax metropolitan radio market. Its audience figures draw on the October 28 to November 10, 1974 BBM survey. Some stations share an entry. The link opens the original table. We have not confirmed permission to republish the BBM figures.",
    label: "Open Table 8.3 in the government scan ↗",
    url: "https://publications.gc.ca/collections/collection_2020/isde-ised/Co24/Co24-516-1976-eng.pdf#page=149",
    extra:
      "If you see an archive notice, continue to the publication and go to PDF page 149.",
  },
  {
    title: "Consumption through SSC’s cloud service",
    keywords:
      "Canada Canadian government federal cloud spending consumption contracts Microsoft Azure Shared Services Canada Statistics Canada StatsCan CSE brokering fees Cloud Ledger 2019 2020 2021 2022 2023",
    text: "Cloud Ledger puts four years of recorded service use beside a Statistics Canada Azure filing. The bars cover all customers using SSC’s service. The evaluation lists brokering fees separately. Federal purchases outside the service are excluded.",
    label: "Explore the four bars in Cloud Ledger",
    url: "/cloud-ledger/stories/statcan-azure/#consumption",
    source:
      "https://www.canada.ca/en/shared-services/corporate/about-us/transparency/audits-evaluations/2024-25/evaluation-ssc-cloud-services.html#toc2",
  },
];
export function reading(query, scope) {
  const box = $("reading"),
    words = fold(query)
      .trim()
      .split(/[^a-z0-9]+/)
      .filter(Boolean);
  box.replaceChildren();
  for (const r of references) {
    if (scope && !(scope === "radio" && r === references[0])) continue;
    // Broad place searches should put the charts first.
    if (
      !words.some(
        (w) =>
          w.length >= 3 &&
          ![
            "canada",
            "canadian",
            "nova",
            "scotia",
            "halifax",
            "government",
            "federal",
          ].includes(w),
      )
    )
      continue;
    const terms = fold(r.title + " " + r.keywords);
    if (!words.length || !words.every((w) => terms.includes(w))) continue;
    const article = el("article");
    article.append(
      el("small", "Historical source · linked separately"),
      el("h3", r.title),
      el("p", r.text),
      link(r.label, r.url),
    );
    if (r.extra) article.append(el("small", r.extra));
    if (r.source)
      article.append(" · ", link("SSC evaluation, Table 3 ↗", r.source));
    box.append(article);
  }
  box.hidden = !box.childElementCount;
}
export const types = {
  high: "Highest reading",
  low: "Lowest reading",
  rise: "Largest rise",
  fall: "Largest drop",
  cross: "One overtook the other",
};
// Deterministic shuffle so a shared URL or More button keeps the same order.
export function spread(items, seed) {
  let n = Number(seed) >>> 0 || 1;
  function shuffle(a) {
    for (let i = a.length - 1; i > 0; i--) {
      n = (Math.imul(1664525, n) + 1013904223) >>> 0;
      const j = Math.floor((n / 4294967296) * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  }
  const buckets = new Map();
  for (const item of items) {
    if (!buckets.has(item.k)) buckets.set(item.k, []);
    buckets.get(item.k).push(item);
  }
  let groups = shuffle([...buckets.values()].map(shuffle)),
    out = [];
  while (groups.length) {
    for (const g of groups) out.push(g.pop());
    groups = groups.filter((g) => g.length);
  }
  return out;
}
export function selectEvents(data, index, hits, kind, year, seed) {
  const allowed = new Map();
  for (const h of hits) {
    if (!allowed.has(h.k)) allowed.set(h.k, new Set());
    allowed.get(h.k).add(h.id);
  }
  const items = [];
  for (const [k, ids] of allowed) {
    const { cards, dates } = index[k];
    const byId = new Map(
      cards.map(([id, name, unit, line, count]) => [
        id,
        { k, id, name, unit, line, count, dates },
      ]),
    );
    for (const event of data[k] || []) {
      const [type, id, from, to, , , other] = event;
      if (
        (kind !== "mix" && type !== kind) ||
        !to.startsWith(year) ||
        (!ids.has(id) && !ids.has(other))
      )
        continue;
      if (!byId.has(id) || (other && !byId.has(other))) continue;
      items.push({ ...byId.get(id), event, partner: byId.get(other) });
    }
  }
  return spread(items, seed);
}
function crossing(a, b, x, y) {
  const g = svg("svg", { viewBox: "0 0 300 80", "aria-hidden": "true" });
  const low = Math.min(a, b, x, y),
    high = Math.max(a, b, x, y);
  const height = (v) => 71 - ((v - low) * 62) / (high - low);
  for (const [start, end, colour, dash] of [
    [x, y, "#7352a2", "6 4"],
    [a, b, "#00685e", "none"],
  ]) {
    g.append(
      svg("line", {
        x1: 14,
        x2: 286,
        y1: height(start),
        y2: height(end),
        stroke: colour,
        "stroke-width": 3,
        "stroke-dasharray": dash,
      }),
    );
    for (const [cx, v] of [
      [14, start],
      [286, end],
    ])
      g.append(svg("circle", { cx, cy: height(v), r: 5, fill: colour }));
  }
  return g;
}
export function decorate(a, c, d, preview) {
  const [type, , from, to, v, w, other, x, y] = c.event;
  const date = (t) => (d.period === "year" ? t.slice(0, 4) : t);
  const badge = el("span", types[type], "eventBadge");
  const headline = el(
    "strong",
    c.k === "move" && !c.name.includes(" · ")
      ? c.name + " · net moves"
      : c.name,
  );
  a.replaceChildren(el("small", d.name), badge, headline);
  if (other) {
    headline.textContent = c.name + " moved ahead of " + c.partner.name;
    a.append(
      crossing(v, w, x, y),
      el("small", date(from) + " → " + date(to) + " · " + c.unit),
      el("b", c.name + " · " + fmt(v) + " → " + fmt(w), "leader"),
      el("b", c.partner.name + " · " + fmt(x) + " → " + fmt(y), "runner"),
    );
  } else {
    const text =
      from === to
        ? fmt(w) + " " + c.unit
        : fmt(v) + " → " + fmt(w) + " " + c.unit;
    const span = from === to ? date(to) : date(from) + " → " + date(to);
    const pts = c.line.filter(Boolean);
    a.append(
      preview,
      el("b", text),
      el(
        "small",
        span +
          " · full series " +
          date(c.dates[pts[0][0]]) +
          "–" +
          date(c.dates[pts.at(-1)[0]]),
      ),
    );
  }
}
