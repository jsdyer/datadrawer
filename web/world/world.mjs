import {
  topics,
  pairFor,
  compare,
  amount,
  dated,
  displayTime,
  ordinal,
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
  rates = topic === "rates" || topic === "policy",
  annual = topic === "morocco";
const monthLabel = (m) => displayTime(m, topic);
const examples = {
  prices: [
    ["Canada & Brazil", "CAN", "BR", "60"],
    ["Canada & Argentina", "CAN", "ARG"],
    ["São Paulo & Rio", "BR-3501", "BR-3301"],
    ["Food in Argentina", "ARG", "ARFOOD"],
    ["Canada & Germany", "CAN", "DEU"],
  ],
  policy: [
    ["Canada & South Africa", "CAN", "ZAF"],
    ["Brazil & Peru", "BRA", "PER"],
    ["Morocco & Canada", "MAR", "CAN"],
  ],
  cape: [
    ["System & Theewaterskloof", "system", "theewaterskloof"],
    ["Upper & Lower Steenbras", "steenbrasupper", "steenbraslower"],
    ["Berg River & Voëlvlei", "bergriver", "voelvlei"],
  ],
  morocco: [
    ["Marrakech & Agadir", "RAK", "AGA"],
    ["Residents & non-residents", "RES", "NON"],
    ["France & UK", "FRA", "GBR"],
  ],
};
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
    BR: "Brazil",
    ARG: "Argentina",
    CAN: "Canada",
  };
  const label = (id) => short[id] || data.labels[id];
  const choices = Object.keys(data.labels)
    .filter((k) => data.places[k])
    .map((k) => [
      k,
      k === "DEFOOD" ? "Germany · food & non-alcoholic drinks" : data.labels[k],
    ]);
  const presets = el("presets");
  for (const [label, left, right, span] of examples[topic] || []) {
    const btn = node("button", label);
    btn.onclick = () => {
      a = left;
      b = right;
      update(span || "all");
    };
    presets.append(btn);
  }
  if (annual) el("slider").setAttribute("aria-label", "Inspect year");
  function setOptions(select, selected, restrict = false) {
    if (!annual && topic !== "prices")
      return options(select, choices, selected);
    const groups = new Map();
    for (const [code, text] of choices) {
      if (restrict && annual && data.groups[code] !== data.groups[a]) continue;
      const group = annual
        ? {
            market: "Guest origins",
            destination: "Destinations",
            total: "National totals",
          }[data.groups[code]]
        : ["CAN", "ARG", "BR", "DEU"].includes(code)
          ? "National · all items"
          : code === "DEFOOD"
            ? "Germany · category"
            : code.startsWith("BR")
              ? /^BR-\d/.test(code)
                ? "Brazil · areas"
                : "Brazil · categories"
              : /^AR(GBA|PAM|NEA|NOA|CUY|PAT)$/.test(code)
                ? "Argentina · regions"
                : "Argentina · categories";
      if (!groups.has(group)) {
        const g = node("optgroup", "");
        g.label = group;
        groups.set(group, g);
      }
      groups
        .get(group)
        .append(new Option(text, code, false, selected === code));
    }
    select.replaceChildren(...groups.values());
    select.value = selected;
  }
  function provenance() {
    const docs = [...new Set([a, b].map((k) => data.drawerFor[k]))].map(
      (k) => data.origins[k],
    );
    const links = new Set();
    el("sources").replaceChildren();
    const credits = [];
    const attr = el("attribution");
    attr.replaceChildren("Sources · ");
    for (const doc of docs) {
      const terms = new Set();
      for (const src of doc.sources) {
        if (links.has(src.source)) continue;
        links.add(src.source);
        const li = node("li", ""),
          service = node("a", src.service),
          licence = node("a", src.terms);
        service.href = src.source;
        licence.href = src.licence;
        li.append(service, " · ", licence);
        el("sources").append(li);
        if (attr.children.length) attr.append(" · ");
        attr.append(service.cloneNode(true));
        terms.add(src.licence);
        if (annual || src.service.startsWith("INDEC"))
          attr.append(" (", licence.cloneNode(true), ")");
      }
      credits.push(doc.credit + " " + [...terms].join(" "));
    }
    el("credit").textContent = docs.map((d) => d.credit).join(" ");
    el("method").textContent = docs.map((d) => d.notes).join(" ");
    if (annual) {
      const licence = node(
        "a",
        "Moroccan source credits and database under ODbL 1.0",
      );
      licence.href = "../data/morocco/LICENCE.txt";
      el("method").append(" ", licence);
    }
    return { credits, checked: docs.map((d) => d.checked).sort()[0] };
  }
  el("status").hidden = true;
  el("sheet").hidden = false;
  el("range").setAttribute("aria-label", birth ? "Shared year" : "Time range");
  el("period").firstChild.textContent = birth ? "Shared year" : "Period";
  el("measure").textContent = rules.unit;
  el("card").href = "../?stream=1&card=" + rules.slug;
  const pointUnit = birth
    ? "index points"
    : annual
      ? "guest nights"
      : "percentage points";
  function update(wanted, time) {
    [a, b] = pairFor(data, topic, a, b);
    const { credits, checked } = provenance();
    series = compare(data, topic, a, b, wanted);
    const { rows, ranges, range, wide } = series;
    names = [a, b].map((k) =>
      [a, b].includes("DEFOOD") && k !== "DEFOOD" ? data.labels[k] : label(k),
    );
    setOptions(el("a"), a);
    setOptions(el("b"), b, true);
    options(el("range"), ranges, range);
    el("question").textContent = birth
      ? "When were the most babies born per day in " + range + "?"
      : [a, b].includes("DEFOOD")
        ? "How did German food prices compare?"
        : rules.title;
    if (annual)
      el("question").textContent = {
        market: "Which origin accounted for more guest nights?",
        total: "Who accounted for more guest nights?",
        destination: rules.title,
      }[data.groups[a]];
    el("finding").textContent = finding(series, topic, names);
    el("slider").max = rows.length - 1;
    for (const [id, code] of [
      ["records", a],
      ["second-record", b],
    ]) {
      el(id).href =
        "../?drawer=" + data.drawerFor[code] + "&id=" + code + "#explore";
      el(id).textContent = "Records · " + label(code);
    }
    const slug =
      {
        argprices: "argentina-food-prices",
        brazilprices: "brazil-city-prices",
      }[data.drawerFor[a]] ||
      {
        argprices: "argentina-food-prices",
        brazilprices: "brazil-city-prices",
      }[data.drawerFor[b]] ||
      rules.slug;
    el("card").href = "../?stream=1&card=" + slug;
    el("card").textContent = "Related chart on the wall";
    el("checked").textContent =
      rows.length +
      (annual ? " shared years · " : " shared months · ") +
      monthLabel(rows[0].m) +
      " – " +
      monthLabel(rows.at(-1).m) +
      " · Sources checked " +
      checked.slice(0, 10) +
      " UTC";
    const nz = [a, b];
    let text = birth
      ? "An index of 110 means 10% more births per day than usual for that year. Only years with all 12 months in both places appear."
      : rates
        ? "These are central bank targets. The rates households pay on mortgages or earn on deposits can be different."
        : "Each rate measures how fast prices changed in that country’s own basket. A lower rate can still mean rising prices. This chart cannot tell you where it costs less to live.";
    if (annual)
      text =
        "One guest staying three nights counts as three guest nights. Choose a destination, origin market or national total first. The second list shows the same type. These historical tables end in 2020.";
    if (topic === "cape")
      text =
        "The last shared reading here is " +
        rows.at(-1).x[1] +
        ". The combined figure weights dams by capacity. Levels can exceed 100% of nominal capacity. Gaps mark missing readings.";
    if (topic === "policy") {
      text =
        "The BIS records the policy rate at each month-end. Countries use different instruments. These are central bank rates, distinct from consumer borrowing costs.";
      if (nz.includes("ARG"))
        text +=
          " Argentina changed instruments. December 2001 is missing and the series stops in June 2025.";
    }
    if (topic === "prices" && nz.some((k) => k.startsWith("BR-")))
      text +=
        " Brazil’s metro areas include surrounding towns. Its food group includes meals away from home.";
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
    if (topic === "cape" && nz.includes("theewaterskloof"))
      el("explain").append(
        " The satellite view measures wet area. The readings there may fall on other dates in the month.",
      );
    if (data.reference) {
      const link = node(
        "a",
        topic === "cape"
          ? "City’s weekly dam report"
          : "South African Reserve Bank rates",
      );
      link.href = data.reference;
      el("explain").append(" ", link);
    }
    const head = node("tr", "");
    for (const heading of [
      dated(topic) ? "Common date" : annual ? "Year" : "Month",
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
          tr.append(node("th", dated(topic) ? x[1] : monthLabel(m)));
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
          tr.append(node("td", amount(delta, topic) + " " + pointUnit));
          return tr;
        }),
    );
    if (blob) URL.revokeObjectURL(blob);
    blob = URL.createObjectURL(
      new Blob([toCSV(rows, topic, a, b, credits)], { type: "text/csv" }),
    );
    el("csv").href = blob;
    el("csv").download = [topic, a, b, range].join("-") + ".csv";
    const i = rows.findIndex((r) => r.m === time);
    idx =
      i >= 0
        ? i
        : annual || topic === "policy"
          ? rows.length - 1
          : topic === "cape"
            ? series.lows[0]
            : wide;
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
    el("date").textContent = dated(topic) ? "As of " + x[1] : date;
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
        : "Gap of " + amount(Math.abs(delta), topic) + " " + pointUnit) +
      (i === series.wide ? " · widest shown" : "");
    const q = new URLSearchParams({
      topic,
      a,
      b,
      range: series.range,
      month: m,
    });
    el("share").href = "?" + q;
    if (topic === "cape") {
      const link = el("surface");
      link.hidden = ![a, b].includes("theewaterskloof");
      link.href =
        "/radarscenes/africa/?month=" +
        Number(m.slice(5)) +
        "&year=" +
        m.slice(0, 4) +
        "#history";
      link.textContent =
        "Check Theewaterskloof’s satellite water coverage in " + date + " ↗";
    }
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
        ". Use the slider or view the table for individual readings.",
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
  const stamps = rows.map((r) => ordinal(r.m));
  const x = (i) =>
      left +
      ((right - left) * (stamps[i] - stamps[0])) /
        Math.max(1, stamps.at(-1) - stamps[0]),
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
      annual
        ? Intl.NumberFormat("en-CA", { notation: "compact" }).format(j)
        : String(+j.toFixed(2)),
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
    const segments = [];
    rows.forEach((row, i) => {
      if (i === 0 || stamps[i] - stamps[i - 1] !== (annual ? 12 : 1))
        segments.push([]);
      segments.at(-1).push([x(i), y(row[key][0])]);
    });
    for (const segment of segments) {
      if (segment.length === 1)
        svg(
          "circle",
          { cx: segment[0][0], cy: segment[0][1], r: 2.5, fill: colour },
          s,
        );
      else
        svg(
          "polyline",
          {
            points: segment.map((p) => p.join(",")).join(" "),
            fill: "none",
            stroke: colour,
            "stroke-width": 2.7,
            "stroke-linejoin": "round",
            "stroke-dasharray": j ? "7 4" : "none",
          },
          s,
        );
    }
    return svg(
      "circle",
      { r: j ? 4 : 6, fill: colour, stroke: "white", "stroke-width": 1.3 },
      s,
    );
  });
  const pick = (e) => {
    const pos =
      (e.clientX - s.getBoundingClientRect().left - left) / (right - left);
    const target = stamps[0] + pos * (stamps.at(-1) - stamps[0]);
    inspect(
      stamps.reduce(
        (i, v, j) =>
          Math.abs(v - target) < Math.abs(stamps[i] - target) ? j : i,
        0,
      ),
    );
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
