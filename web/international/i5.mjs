import { counties, series, years, growth, asCSV } from "./counties.mjs";

const el = (tag, text) => {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  return node;
};

function graphic(rows, people, homes) {
  const svg = (tag, attrs) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    return node;
  };
  const plot = svg("svg", { viewBox: "0 0 360 175", "aria-hidden": true });
  const peak = Math.ceil(Math.max(...people, ...homes) / 20) * 20;
  const x = i => 48 + i * 290 / (rows.length - 1);
  const y = value => 146 - 132 * value / peak;
  function label(px, py, text, align = "middle") {
    const node = svg("text", { x: px, y: py, "text-anchor": align });
    node.textContent = text;
    plot.append(node);
  }
  for (const value of [0, peak / 2, peak]) {
    plot.append(svg("line", {x1: 45, x2: 345, y1: y(value), y2: y(value), stroke: "#b7cac8"}));
    label(39, y(value) + 4, value + "%", "end");
  }
  rows.forEach((row, i) => label(x(i), 166, row.year));
  for (const [points, color, dashed] of [[people, "#006461", false], [homes, "#a03b0b", true]]) {
    plot.append(svg("polyline", { fill: "none", stroke: color, "stroke-width": 2.6,
      "stroke-dasharray": dashed ? "5 3" : "none",
      points: points.map((value, i) => [x(i), y(value)].join(",")).join(" ") }));
    points.forEach((value, i) => plot.append(dashed
      ? svg("rect", {x: x(i)-3, y: y(value)-3, width: 6, height: 6, fill: color})
      : svg("circle", {cx: x(i), cy: y(value), r: 3.4, fill: color})));
  }
  return plot;
}

// The same component is available on demand inside Main Street Census.
export function mountCorridor(host) {
  if (host.shadowRoot) return;
  const root = host.attachShadow({mode: "open"});
  const sheet = el("link");
  sheet.rel = "stylesheet";
  sheet.href = new URL("./i5.css", import.meta.url).href;
  const options = el("div");
  options.className = "options";
  const county = el("select"), start = el("select");
  for (const c of counties) county.add(new Option(c.name, c.fips));
  for (const year of years.slice(0, -1)) start.add(new Option(year, year));
  const query = new URLSearchParams(location.search);
  if (counties.some(c => c.fips === query.get("county"))) county.value = query.get("county");
  if (years.slice(0, -1).includes(Number(query.get("start")))) start.value = query.get("start");
  for (const [name, input] of [["Washington county", county], ["Start year", start]]) {
    const label = el("label", name);
    label.append(input);
    options.append(label);
  }
  const answer = el("p"), chart = el("div"), data = el("div"), layout = el("div");
  answer.setAttribute("role", "status");
  layout.className = "pair";
  layout.append(chart, data);
  const limits = el("details");
  limits.append(el("summary", "Sources and limits"));
  const all = series(counties[0].fips, 1970);
  for (const [row, name] of [[all[0], "1970–2010 · Washington, Table 4 (PDF, p. 6)"], [all.at(-1), "2020 · Washington redistricting data (ZIP, 35 MB)"]]) {
    const link = el("a", name);
    link.href = row.url;
    limits.append(link);
  }
  limits.append(el("p", "U.S. Census Bureau counts for whole counties at each census. The 2010 table includes revised 2000 counts for King, Pierce and Whatcom. The 2020 figures come from the county rows in wageo2020.pl. Boundaries and definitions can change."),
    el("p", "Housing units include vacant units. The counts cannot tell us how many homes were affordable or available to rent. The lines connect census dates. No intervening years were measured here."));
  root.append(sheet, options, answer, layout, limits);
  function draw() {
    const rows = series(county.value, Number(start.value));
    const people = growth(rows, "population"), homes = growth(rows, "housing_units_including_vacant");
    const end = rows.at(-1);
    const delta = values => values.at(-1).toFixed(1) + "%";
    answer.textContent = end.county + " · " + start.value + "–2020";
    const key = el("div");
    key.className = "key";
    key.append(el("span", "● People +" + delta(people)), el("span", "■ Housing units +" + delta(homes)));
    chart.replaceChildren(key, graphic(rows, people, homes), el("small", "Growth since " + start.value + " · solid line for people, dashed for housing units"));
    const table = el("table");
    table.append(el("caption", "Census counts, including vacant units"));
    const heading = table.createTHead().insertRow();
    for (const title of ["Year", "People", "Housing units"]) {
      const cell = el("th", title);
      cell.scope = "col";
      heading.append(cell);
    }
    const body = table.createTBody();
    for (const row of rows) {
      const tr = body.insertRow();
      const year = el("th", row.year);
      year.scope = "row";
      tr.append(year);
      for (const v of [row.population, row.housing_units_including_vacant]) tr.insertCell().textContent = v.toLocaleString("en-CA");
    }
    const nav = el("nav");
    nav.setAttribute("aria-label", "Selected county data");
    for (const [format, type, content] of [["CSV", "text/csv", asCSV(rows)], ["JSON", "application/json", JSON.stringify(rows, null, 2)]]) {
      const link = el("a", format);
      link.download = "wa-" + county.value + "-" + start.value + "-2020." + format.toLowerCase();
      link.href = "data:" + type + ";charset=utf-8," + encodeURIComponent(content);
      nav.append(link);
    }
    const share = el("a", "Link to this chart");
    share.href = "/datadrawer/international/?county=" + county.value + "&start=" + start.value + "#i5";
    nav.append(share);
    data.replaceChildren(table, nav);
  }
  options.addEventListener("change", draw);
  draw();
}
