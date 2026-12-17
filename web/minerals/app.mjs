import {metals, coverage, lookup, comparison, change, historyCSV} from "./model.mjs";

const $ = id => document.getElementById(id);
const formatter = new Intl.DateTimeFormat("en-CA", {month:"short", year:"numeric", timeZone:"UTC"});
const label = m => formatter.format(new Date(m + "-01T00:00:00Z"));
const quantities = new Intl.NumberFormat("en-CA", {maximumFractionDigits:3});
const dollars = new Intl.NumberFormat("en-CA", {minimumFractionDigits:1, maximumFractionDigits:1});
const display = (n, trade) => n === null ? "—" : (trade ? dollars : quantities).format(n);
function element(tag, text = "", cls = "") {
  const out = document.createElement(tag);
  out.textContent = text;
  if (cls) out.className = cls;
  return out;
}
function link(id, url, text) {
  $(id).href = url;
  $(id).textContent = text;
}

function reading(periods, index, detail, scale) {
  const rows = periods.map(p => p.rows[index]);
  const last = rows.at(-1);
  const card = element("article");
  const title = ["Production in Canada", "Exports", "Imports"][index];
  const unit = index ? "million CAD" : "metric tonnes";
  const unitLabel = last.value === null ? last.detail : [unit, last.detail].filter(Boolean).join(" · ");
  card.append(element("h3", title), element("p", detail, "detail"),
    element("strong", display(last.value, index)), element("p", unitLabel),
    element("p", change(rows)));
  const strip = element("div", "", "spark");
  strip.setAttribute("aria-hidden", "true");
  rows.forEach((r, i) => {
    const bar = element("span");
    if (r.value === null) {
      bar.className = "gap";
      bar.textContent = "—";
    } else {
      bar.style.height = (scale ? r.value / scale * 100 : 0) + "%";
    }
    bar.title = label(periods[i].month) + " · " + (r.value === null ? r.detail : display(r.value, index) + " " + unit);
    strip.append(bar);
  });
  const ends = element("div", "", "ends");
  if (periods.length > 1) ends.append(element("span", label(periods[0].month)));
  ends.append(element("span", label(periods.at(-1).month)));
  card.append(strip, ends);
  return card;
}

function balance(period) {
  const [, x, m] = period.rows;
  if (x.value === null || m.value === null) return "One or both trade values are unavailable.";
  const gap = Math.round(x.value * 10) - Math.round(m.value * 10);
  if (!gap) return "Exports and imports were equal at the published precision.";
  const amount = Math.abs(gap) / 10;
  const text = amount >= 1000 ? (amount / 1000).toFixed(2) + " billion" : dollars.format(amount) + " million";
  return (gap > 0 ? "Exports exceeded imports" : "Imports exceeded exports") + " by about $" + text + " CAD.";
}

function handoff(spec, form, month, lastTrade) {
  link("production", "../?drawer=cametals&id=" + spec.id + "&to=" + month + "#explore",
    spec.production + " since 2020");
  const trade = "../?drawer=camineraltrade&id=X" + form + "&compare=M" + form;
  link("trade", trade + "&to=" + month + "#explore", spec.forms[form] + " trade since 1988");
  $("full").hidden = month === lastTrade;
  link("full", trade + "#explore", "Latest trade figures for " + spec.forms[form].toLowerCase());
  $("africa").hidden = spec.id !== "CU";
  if (spec.id === "CU") link("africa", "../?drawer=drcmines&id=CA-CU&compare=CD-CU#explore",
    "Compare annual copper trends in Canada and DR Congo");
  const hs = element("a", spec.good + " (HS " + spec.hs + ")");
  hs.href = "https://coolcode.ca/importtrail/records/hs-" + spec.hs + "/";
  const note = ["152", "153"].includes(form)
    ? "This is a processed form of the metal. It falls outside the ore category above."
    : "This customs code covers a narrower product than the monthly category.";
  $("crosswalk").replaceChildren("Find Canadian importers in Import Trail’s annual reports for ", hs,
    ". " + note + " These reports cannot identify which firms contributed to a monthly total.");
}

function saveCSV(periods, metal, form) {
  const data = new Blob([historyCSV(periods, metal, form)], {type:"text/csv;charset=utf-8"});
  const a = element("a");
  a.href = URL.createObjectURL(data);
  a.download = ["canada", metal, form, periods.at(-1).month].join("-") + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}

function render(data) {
  const metal = $("metal").value, form = $("form").value, month = $("month").value;
  const spec = metals[metal], periods = comparison(data, metal, form, month);
  const pos = data.months.indexOf(month);
  $("prev").disabled = pos === 0;
  $("next").disabled = $("latest").disabled = pos === data.months.length - 1;
  const trade = spec.forms[form] + " · NAPCS " + form;
  $("summary").textContent = label(month) + " · " + spec.forms[form] + ". " + balance(periods.at(-1));
  const quantity = Math.max(...periods.map(p => p.rows[0].value ?? 0));
  const money = Math.max(...periods.flatMap(p => p.rows.slice(1).map(r => r.value ?? 0)));
  $("results").replaceChildren(reading(periods, 0, spec.production, quantity),
    reading(periods, 1, trade, money), reading(periods, 2, trade, money));
  $("caption").textContent = spec.production + " and trade in " + spec.forms[form].toLowerCase() + ".";
  $("body").replaceChildren(...periods.slice().reverse().map(({month, rows}) => {
    const tr = element("tr"), date = element("th", label(month));
    date.scope = "row";
    tr.append(date, ...rows.map((r, i) => element("td", display(r.value, i) + (r.detail ? " · " + r.detail : ""))));
    return tr;
  }));
  $("download").onclick = () => saveCSV(periods, metal, form);
  handoff(spec, form, month, data.lastTrade);
  const url = new URL(location.href);
  url.search = new URLSearchParams({metal, form, month});
  history.replaceState(null, "", url);
  url.hash = "";
  $("share").href = url;
}

function options(id, pairs, selected) {
  $(id).replaceChildren(...pairs.map(([v, t]) => new Option(t, v, false, v === selected)));
}

async function read(key, file) {
  const response = await fetch("../data/" + key + "/" + file);
  if (!response.ok) throw Error("Archive file unavailable");
  return response.json();
}

function failed() {
  $("lab").hidden = true;
  $("loading").hidden = false;
  $("loading").textContent = "Couldn’t verify both monthly records. Reload the page or use the Statistics Canada tables below.";
}

async function start() {
  const [p, t] = await Promise.all(["cametals", "camineraltrade"].map(k => read(k, "index.json")));
  const data = coverage(p, t);
  [data.production, data.trade] = await Promise.all([
    lookup(p, data.months, file => read("cametals", file)),
    lookup(t, data.months, file => read("camineraltrade", file)),
  ]);
  const params = new URLSearchParams(location.search);
  const months = data.months;
  const ranges = "Production through " + label(data.lastProduction) + " · Trade through " + label(data.lastTrade) + ".";
  $("context").textContent = ranges + " Shared months start in " + label(months[0]) + "." +
    (p.errors.length || t.errors.length ? " A recent update failed. These are the last saved figures." : "");
  $("coverage").textContent = "Latest archive checks for production and trade were on " +
    p.checked.slice(0, 10) + " and " + t.checked.slice(0, 10) + " (UTC). Published figures may be revised.";
  options("metal", Object.entries(metals).map(([id, m]) => [id, m.label]), params.get("metal"));
  const requested = params.get("month");
  options("month", months.slice().reverse().map(m => [m, label(m)]), requested);
  if (requested && !months.includes(requested)) {
    const missing = /^\d{4}-(0[1-9]|1[012])$/.test(requested) ? label(requested) : "The requested month";
    $("requested").textContent = missing + " falls outside the shared months. Showing " + label(months.at(-1)) + " instead.";
    $("requested").hidden = false;
  }
  const forms = (selected) => {
    const pairs = Object.entries(metals[$("metal").value].forms);
    options("form", pairs, selected);
    $("form").disabled = pairs.length === 1;
  };
  forms(params.get("form"));
  function update() {
    $("requested").hidden = true;
    try { render(data); }
    catch { failed(); }
  }
  $("metal").onchange = () => { forms(); update(); };
  $("form").onchange = $("month").onchange = update;
  function jump(index) {
    $("month").value = months[index];
    update();
  }
  $("prev").onclick = () => jump(months.indexOf($("month").value) - 1);
  $("next").onclick = () => jump(months.indexOf($("month").value) + 1);
  $("latest").onclick = () => jump(months.length - 1);
  render(data);
  $("loading").hidden = true;
  $("lab").hidden = false;
}

start().catch(failed);
