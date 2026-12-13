import {
  topics,
  pairFor,
  compare,
  monthLabel,
  value,
  finding,
  toCSV,
} from "./compare.mjs";
const el = (id) => document.getElementById(id);
const node = (tag, text) => {
  const e = document.createElement(tag);
  e.textContent = text;
  return e;
};
const params = new URLSearchParams(location.search);
const topic = Object.hasOwn(topics, params.get("topic"))
  ? params.get("topic")
  : "prices";
const rules = topics[topic];
el(topic).setAttribute("aria-current", "page");
const birth = topic === "births",
  rates = topic === "rates";
const num = (v) => value(v, topic);
function options(select, choices, key) {
  select.replaceChildren(
    ...choices.map(
      ([code, text]) => new Option(text, code, false, code === key),
    ),
  );
}
function start(data) {
  let [a, b] = pairFor(data, topic, params.get("a"), params.get("b"));
  let series,
    idx = 0,
    names,
    move,
    blob;
  const short = {
    DEFOOD: "German food & non-alcoholic drinks",
    DEU: "Germany",
    CAN: "Canada",
  };
  const label = (id) => short[id] || data.labels[id];
  const choices = Object.keys(data.labels)
    .filter((k) => data.places[k])
    .map((k) => [
      k,
      k === "DEFOOD" ? "Germany · food & non-alcoholic drinks" : data.labels[k],
    ]);
  const links = new Set();
  for (const s of data.sources) {
    if (links.has(s.source)) continue;
    links.add(s.source);
    const li = node("li", ""),
      a = node("a", s.service),
      licence = node("a", s.terms);
    a.href = s.source;
    licence.href = s.licence;
    li.append(a, " · ", licence);
    el("sources").append(li);
  }
  el("credit").textContent = data.credit;
  if (birth) {
    const cc = node("a", "Iceland, Finland and Norway · CC BY 4.0");
    cc.href = "https://creativecommons.org/licenses/by/4.0/";
    el("credit").append(" ", cc);
  }
  el("method").textContent = data.notes;
  el("status").hidden = true;
  el("sheet").hidden = false;
  el("range").setAttribute("aria-label", birth ? "Shared year" : "Time range");
  el("period").firstChild.textContent = birth ? "Shared year" : "Period";
  el("measure").textContent = rules.unit;
  el("card").href = "../?stream=1&card=" + rules.slug;
  const pointUnit = birth ? "index points" : "percentage points";
  function update(wanted, time) {
    series = compare(data, topic, a, b, wanted);
    const { rows, ranges, range, wide } = series;
    names = [a, b].map((k) =>
      [a, b].includes("DEFOOD") && k !== "DEFOOD" ? data.labels[k] : label(k),
    );
    options(el("a"), choices, a);
    options(el("b"), choices, b);
    options(el("range"), ranges, range);
    el("question").textContent = birth
      ? "When were the most babies born per day in " + range + "?"
      : [a, b].includes("DEFOOD")
        ? "How did German food prices compare?"
        : rules.title;
    el("finding").textContent = finding(series, topic, names);
    el("slider").max = rows.length - 1;
    el("records").href = "../?drawer=" + data.id + "&id=" + a + "#explore";
    el("checked").textContent =
      rows.length +
      " shared months · " +
      monthLabel(rows[0].m) +
      " – " +
      monthLabel(rows.at(-1).m) +
      " · Sources checked " +
      data.checked.slice(0, 10) +
      " UTC";
    const nz = [a, b];
    let text = birth
      ? "An index of 110 means 10% more births per day than usual for that year. Only years with all 12 months in both places appear."
      : rates
        ? "These are central bank targets. The rates households pay on mortgages or earn on deposits can be different."
        : "Each rate measures how fast prices changed in that country’s own basket. A lower rate can still mean rising prices. This chart cannot tell you where it costs less to live.";
    if (nz.includes("DEFOOD"))
      text +=
        " The German food series includes non-alcoholic beverages and is a subset of Germany’s all-items basket.";
    if (birth) {
      if (nz.includes("CAN") && range === "2024")
        text += " Canada’s 2024 counts are provisional and rounded.";
      if (nz.includes("CAN") && +range >= 2017 && +range <= 2022)
        text += " Canada excludes Yukon for this year.";
      if (nz.includes("CA-ON"))
        text += " Ontario reports registrations and may revise counts.";
      if (nz.includes("SWE") && +range >= 2025)
        text += " Sweden applies a small privacy adjustment.";
    }
    el("explain").textContent = text;
    const head = node("tr", "");
    for (const heading of [
      rates ? "Common date" : "Month",
      ...names,
      "Gap (first − second)",
    ])
      head.append(node("th", heading));
    el("values").replaceChildren(
      head,
      ...rows
        .slice()
        .reverse()
        .map(({ m, x, y, delta }) => {
          const tr = node("tr", "");
          tr.append(node("th", rates ? x[1] : monthLabel(m)));
          for (const p of [x, y])
            tr.append(
              node(
                "td",
                num(p[0]) +
                  (birth
                    ? " · " + p[1].toLocaleString("en-CA") + " births"
                    : ""),
              ),
            );
          tr.append(node("td", delta.toFixed(rates ? 2 : 1) + " " + pointUnit));
          return tr;
        }),
    );
    if (blob) URL.revokeObjectURL(blob);
    blob = URL.createObjectURL(
      new Blob([toCSV(rows, topic, a, b)], { type: "text/csv" }),
    );
    el("csv").href = blob;
    el("csv").download = [topic, a, b, range].join("-") + ".csv";
    const i = rows.findIndex((r) => r.m === time);
    idx = i >= 0 ? i : wide;
    redraw();
    inspect(idx);
  }
  function inspect(i) {
    idx = i;
    const { m, x, y, delta } = series.rows[i];
    const date = monthLabel(m);
    el("slider").value = i;
    el("slider").setAttribute("aria-valuetext", date);
    el("month").textContent = date;
    el("date").textContent = rates ? "As of " + x[1] : date;
    el("readings").replaceChildren(
      ...[x, y].map((p, j) => {
        const row = node("div", ""),
          key = node("span", names[j]);
        key.className = j ? "second" : "first";
        if (birth)
          key.append(
            node(
              "small",
              p[1].toLocaleString("en-CA") +
                " births · " +
                (p[1] / p[2]).toFixed(1) +
                "/day",
            ),
          );
        row.append(key, node("strong", num(p[0])));
        return row;
      }),
    );
    el("gap").textContent =
      (delta === 0
        ? "Equal readings"
        : "Gap of " +
          Math.abs(delta).toFixed(rates ? 2 : 1) +
          " " +
          pointUnit) + (i === series.wide ? " · widest shown" : "");
    const q = new URLSearchParams({
      topic,
      a,
      b,
      range: series.range,
      month: m,
    });
    el("share").href = "?" + q;
    move(idx);
  }
  function redraw() {
    move = plot(series.rows, inspect);
    move(idx);
  }
  el("a").onchange = () => {
    if (el("a").value === b) b = a;
    a = el("a").value;
    update(series.range);
  };
  el("b").onchange = () => {
    if (el("b").value === a) a = b;
    b = el("b").value;
    update(series.range);
  };
  el("swap").onclick = () => {
    [a, b] = [b, a];
    update(series.range, series.rows[idx].m);
  };
  el("range").onchange = () => update(el("range").value);
  el("slider").oninput = (e) => inspect(+e.target.value);
  for (const key of ["wide", "near", "latest"])
    el(key).onclick = () =>
      inspect(key === "latest" ? series.rows.length - 1 : series[key]);
  update(params.get("range"), params.get("month"));
  new ResizeObserver(redraw).observe(el("plot"));
}
function plot(rows, inspect) {
  const box = el("plot"),
    w = Math.max(230, box.clientWidth),
    h = w > 560 ? 285 : 224;
  const left = 42,
    right = w - 14,
    top = 16,
    bottom = h - 30;
  function svg(tag, attrs, parent, text) {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (text) n.textContent = text;
    parent.append(n);
    return n;
  }
  box.replaceChildren();
  const s = svg(
    "svg",
    {
      viewBox: "0 0 " + w + " " + h,
      role: "img",
      "aria-label":
        el("question").textContent +
        " " +
        rules.unit +
        ". Use the slider or view the table for each month.",
    },
    box,
  );
  const nums = rows.flatMap((r) => [r.x[0], r.y[0]]);
  const baseline = birth ? 100 : 0;
  const lo = Math.min(baseline, ...nums),
    hi = Math.max(baseline, ...nums);
  const rough = (hi - lo || 1) / 5,
    scale = 10 ** Math.floor(Math.log10(rough));
  const step = scale * [1, 2, 2.5, 5, 10].find((n) => n * scale >= rough);
  const min = Math.floor(lo / step) * step,
    max = Math.ceil(hi / step) * step || step;
  const x = (i) => left + ((right - left) * i) / Math.max(1, rows.length - 1),
    y = (v) => bottom - ((bottom - top) * (v - min)) / (max - min || 1);
  for (let j = min; j <= max + step / 10; j += step) {
    svg(
      "line",
      {
        x1: left,
        x2: right,
        y1: y(j),
        y2: y(j),
        stroke: Math.abs(j - baseline) < 0.001 ? "#788f95" : "#d6e4e5",
      },
      s,
    );
    svg(
      "text",
      { x: left - 6, y: y(j) + 4, "text-anchor": "end" },
      s,
      String(+j.toFixed(2)),
    );
  }
  const ticks = Math.max(
    2,
    Math.min(rows.length, Math.floor((right - left) / (birth ? 39 : 85))),
  );
  for (let j = 0; j < ticks; j++) {
    const i = Math.round((j * (rows.length - 1)) / (ticks - 1));
    svg(
      "text",
      {
        x: x(i),
        y: h - 7,
        "text-anchor": j === 0 ? "start" : j === ticks - 1 ? "end" : "middle",
      },
      s,
      birth ? monthLabel(rows[i].m).slice(0, 3) : monthLabel(rows[i].m),
    );
  }
  const cursor = svg(
    "line",
    { stroke: "#4c656a", y1: top, y2: bottom, "stroke-dasharray": "3 3" },
    s,
  );
  const dots = ["x", "y"].map((key, j) => {
    const colour = j ? "#ac4b17" : "#08638c";
    svg(
      "polyline",
      {
        points: rows.map((r, i) => [x(i), y(r[key][0])].join(",")).join(" "),
        fill: "none",
        stroke: colour,
        "stroke-width": 2.7,
        "stroke-linejoin": "round",
        "stroke-dasharray": j ? "7 4" : "none",
      },
      s,
    );
    return svg(
      "circle",
      { r: j ? 4 : 6, fill: colour, stroke: "white", "stroke-width": 1.3 },
      s,
    );
  });
  const pick = (e) => {
    const pos =
      (e.clientX - s.getBoundingClientRect().left - left) / (right - left);
    inspect(Math.round(Math.max(0, Math.min(1, pos)) * (rows.length - 1)));
  };
  s.onpointerdown = pick;
  s.onpointermove = (e) => {
    if (e.pointerType === "mouse" || e.buttons) pick(e);
  };
  return (i) => {
    cursor.setAttribute("x1", x(i));
    cursor.setAttribute("x2", x(i));
    dots.forEach((dot, j) => {
      dot.setAttribute("cx", x(i));
      dot.setAttribute("cy", y(rows[i][j ? "y" : "x"][0]));
    });
  };
}
fetch(topic + ".json")
  .then((r) => {
    if (!r.ok) throw Error();
    return r.json();
  })
  .then(start)
  .catch(() => {
    el("status").hidden = false;
    el("status").textContent =
      "Could not open this comparison. Reload to try again or choose another topic.";
  });
