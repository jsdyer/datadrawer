import {
  topics,
  pairFor,
  compare,
  amount,
  dated,
  yearly,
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
// The links remain available without script. On phones show the same destinations in a picker.
for (const [selector, id, title] of [
  [".drawer-views", "page-picker", "Data Drawer view"],
  [".topics", "topic-picker", "Chart topic"],
]) {
  const nav = document.querySelector(selector);
  const picker = node("select", "");
  picker.id = id;
  picker.setAttribute("aria-label",title);
  for (const link of nav.querySelectorAll("a"))
    picker.add(new Option(link.textContent, link.getAttribute("href"), false, link.hasAttribute("aria-current")));
  picker.onchange = () => { location.href = picker.value; };
  nav.append(picker);
  nav.classList.add("compact");
}
const birth = topic === "births",
  rates = topic === "rates" || topic === "policy",
  cars = topic === "cars",
  fisheries = topic === "fisheries",
  oil = topic === "oil",
  sales = topic === "sales",
  mines = topic === "mines" || oil || fisheries,
  stays = topic === "morocco",
  municipal = topic === "municipal",
  cash = topic === "banknotes",
  prices = topic === "prices",
  annual = yearly(topic);
const monthLabel = (m) => displayTime(m, topic);
const examples = {
  banknotes: [
    ["$100 & ¥10,000", "CA-100", "JP-10000"],
    ["$100 & $20", "CA-100", "CA-20"],
    ["$50 & ¥5,000", "CA-50", "JP-5000"],
    ["$5 & $10", "CA-5", "CA-10"],
  ],
  municipal: [
    ["Vancouver & Cape Town", "CA-5915022", "ZA-CPT"],
    ["Toronto & Johannesburg", "CA-3520005", "ZA-JHB"],
    ["Halifax & Vancouver", "CA-1209034", "CA-5915022"],
    ["Local governments in BC & Ontario", "CA-BC", "CA-ON"],
  ],
  fisheries: [
    ["Canada & Faroe Islands", "CA-ALL", "FO-ALL"],
    ["Snow crab", "CA-CRAB", "GL-CRAB"],
    ["Halibut", "CA-HAL", "GL-HAL"],
    ["Cod in Canada & Greenland", "CA-COD", "GL-COD"],
    ["B.C. & Nova Scotia", "CA-BC", "CA-NS"],
    ["Canadian tuna & Pacific skipjack", "CA-TUNA", "SPC-SKJ"],
    ["Swordfish", "CA-SWO", "SPC-SWO"],
  ],
  oil: [
    ["Newfoundland & Labrador and Norway", "CA-NL", "NOR"],
    ["Canada & Norway", "CAN", "NOR"],
    ["B.C. & Alberta", "CA-BC", "CA-AB"],
    ["Alberta & Saskatchewan", "CA-AB", "CA-SK"],
  ],
  sales: [
    ["Canada & U.S.", "CAN", "USA"],
    ["Canada & U.K.", "CAN", "GBR"],
    ["Canada & Finland", "CAN", "FIN"],
    ["Canada & Estonia", "CAN", "EST"],
  ],
  mines: [
    ["Copper", "CA-CU", "CD-CU"], ["Cobalt", "CA-CO", "CD-CO"],
    ["Gold", "CA-AU", "CD-AU"], ["Canadian copper & gold", "CA-CU", "CA-AU"],
  ],
  cars: [
    ["Electric & hybrid", "electric", "hybrid", "60"],
    ["Petrol & electric", "petrol", "electric"],
    ["Diesel & hybrid", "diesel", "hybrid", "120"],
  ],
  births: [
    ["Canada & Hong Kong", "CAN", "HKG"],
    ["Ontario & South Korea", "CA-ON", "KOR"],
    ["Canada & Denmark", "CAN", "DNK"], ["Estonia & Netherlands", "EST", "NLD"],
    ["Iceland & Denmark", "ISL", "DNK"],
  ],
  prices: [
    ["Vancouver & Hong Kong", "CA-VAN", "HK", "60"],
    ["Halifax & Vancouver", "CA-HFX", "CA-VAN", "60"],
    ["Canada & Hong Kong", "CAN", "HK", "60"],
    ["Canadian groceries & rent", "CA-STORES", "CA-RENT", "60"],
    ["Clothing in Canada & Hong Kong", "CA-CLOTHES", "HK-03", "60"],
    ["Canada & Japan", "CAN", "JP", "60"],
    ["Philippines by income", "PH", "PH-LOW", "60"],
    ["Rice by income", "PH-RICE", "PH-LOW-RICE", "36"],
    ["Canada & Malaysia", "CAN", "MY", "60"],
    ["Canada & Brazil", "CAN", "BR", "60"],
    ["Canada & Argentina", "CAN", "ARG"],
    ["São Paulo & Rio", "BR-3501", "BR-3301"],
    ["Food in Argentina", "ARG", "ARFOOD"],
    ["Canada & Germany", "CAN", "DEU"],
  ],
  policy: [
    ["Canada & South Africa", "CAN", "ZAF"],
    ["Canada & Japan", "CAN", "JPN"],
    ["Canada & Türkiye", "CAN", "TUR", "120"],
    ["China & euro area", "CHN", "EUR"],
    ["Indonesia & Thailand", "IDN", "THA"],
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
  const label = (id) => short[id] || (prices ? data.labels[id].replace(/ · all items$/, "") : data.labels[id]);
  const choices = Object.keys(data.labels)
    .filter((k) => data.places[k])
    .map((k) => [
      k,
      k === "DEFOOD" ? "Germany · food & non-alcoholic drinks"
        : prices && k.startsWith("CA-") ? label(k) : data.labels[k],
    ]);
  if (prices || birth) choices.sort((x,y) => {
    const order = (k) => k === "CAN" ? 0 : k.startsWith("CA-") ? 1 : 2;
    return order(x[0]) - order(y[0]) || x[1].localeCompare(y[1],"en-CA");
  });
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
  if (presets.children.length) {
    const choices = node("select", "");
    choices.setAttribute("aria-label", "Example comparisons");
    choices.id = "example-picker";
    const buttons = [...presets.children];
    choices.add(new Option("Try another comparison…",""));
    buttons.forEach((btn,i) => choices.add(new Option(btn.textContent, String(i))));
    choices.onchange = () => {
      if (choices.value) buttons[Number(choices.value)].click();
      choices.value = "";
    };
    presets.append(choices);
  }
  if (annual) el("slider").setAttribute("aria-label", "Inspect year");
  function setOptions(select, selected, restrict = false) {
    if (!stays && !prices && !cash && !municipal && !fisheries)
      return options(select, choices, selected);
    const groups = new Map();
    for (const [code, text] of choices) {
      if (restrict && stays && data.groups[code] !== data.groups[a]) continue;
      const group = fisheries
        ? ({CA:"Canada",GL:"Greenland",FO:"Faroe Islands",SPC:"Pacific assessment"})[code.split("-")[0]]
        : municipal
        ? {municipality:"Canadian municipalities", metro:"South African metros",
           "local sector":"Canadian local governments by province or territory"}[data.groups[code]]
        : cash ? (code.startsWith("CA-") ? "Canadian dollars" : "Japanese yen")
        : stays
        ? {
            market: "Guest origins",
            destination: "Destinations",
            total: "National totals",
          }[data.groups[code]]
        : code === "CAN" ? "Canada"
        : code.startsWith("CA-") ? data.groups[code]
        : ["ARG", "BR", "DEU","JP","MY","PH","HK"].includes(code)
          ? "Elsewhere · all items"
          : code.startsWith("HK-") ? "Hong Kong · categories or spending groups"
          : code.startsWith("JP-") ? "Japan · exclusions"
          : code.startsWith("MY-") ? "Malaysia · categories"
          : code.startsWith("PH-") ? "Philippines · category or income group"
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
        const chosen = [a,b];
        if (prices && doc === data.origins.asiaprices &&
            !chosen.some(k => k.split("-")[0].toLowerCase() === src.key ||
                (src.key === "phlow" && k.startsWith("PH-LOW")))) continue;
        if (birth && !chosen.includes(src.id)) continue;
        if (fisheries && !chosen.some(k => k.startsWith(src.key + "-"))) continue;
        if (oil && !chosen.some(k => (k === "NOR" ? "NO" : "CA") === src.key)) continue;
        if (cash && !chosen.some(k => k.startsWith(src.key + "-"))) continue;
        if (municipal && !chosen.some(k => ({
            municipality:"CA", "local sector":"PT", metro:"ZA"
          })[data.groups[k]] === src.key)) continue;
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
    if (stays) {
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
  const pointUnit = birth || mines
    ? "index points"
    : stays
      ? "guest nights"
      : "percentage points";
  const money = p => p[3] + " " + p[1].toLocaleString("en-CA") + " of " + p[2].toLocaleString("en-CA");
  const detail = (p, code) => cash && p[3] === "JPY" ? "JPY share · " + p[4] + " / MACCV2"
      : cash ? money(p) + " · " + p[4]
      : municipal ? money(p) + " · year ending " + p[4] +
        (p[5] ? " · preliminary" : "") + (p[6] === "reported" ? "" : " · sum of expense lines")
      : prices && p[3] ? p[3] + " · index " + p[1] + " to " + p[2]
      : fisheries ? p[1].toLocaleString("en-CA") + " tonnes" + (p[3] ? " · " + p[3] + " assessment" : "")
      : sales ? p[1].toLocaleString("en-CA") + " of " + p[2].toLocaleString("en-CA") + " reports" + (p[3] ? " · provisional" : "")
      : mines
      ? p[1].toLocaleString("en-CA") + " " + p[2] + (p[3] ? " (provisional)" : "")
      : cars ? p[1].toLocaleString("en-CA") + " of " + p[2].toLocaleString("en-CA") + " cars"
      : birth ? p[1].toLocaleString("en-CA") + (["KOR","CA-ON"].includes(code) ? " registrations" : " births") : "";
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
    if (stays)
      el("question").textContent = {
        market: "Which origin accounted for more guest nights?",
        total: "Who accounted for more guest nights?",
        destination: rules.title,
      }[data.groups[a]];
    if (municipal) {
      const ends = [rows[0], rows.at(-1)].map(row => monthLabel(row.m));
      el("question").textContent = "What share went to employees in " +
        (ends[0] === ends[1] ? ends[0] : ends.join("–")) + "?";
    }
    if (cash) el("question").textContent = "What share of banknote value did each bill represent?";
    if (birth && [a,b].some(k => k === "KOR" || k === "CA-ON")) {
      el("question").textContent = "When did daily counts peak in " + range + "?";
      el("measure").textContent = "Daily counts by reported month · each annual daily average = 100";
    } else el("measure").textContent = rules.unit;
    el("canada").hidden = !(prices || birth || rates || oil || sales) || a === "CAN";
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
    const slug = prices && [a,b].some(k => k.startsWith("CA-") || k.startsWith("HK"))
      ? "halifax-vancouver-inflation"
      : {
        asiaprices: "philippines-rice-prices",
        argprices: "argentina-food-prices",
        brazilprices: "brazil-city-prices",
      }[data.drawerFor[a]] ||
      {
        asiaprices: "philippines-rice-prices",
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
    if (cash)
      text = "The banks report the value of bills outstanding at year-end. One $100 bill counts as much as five $20 bills. The totals include older notes. These percentages measure face value, so they cannot tell us how many bills people carry or how often they pay with cash.";
    if (municipal) {
      const scopes = nz.map(k => data.groups[k]);
      text = "For each $100 of expenses, a 35% share means $35 went to employee costs. Services, utilities and outsourcing vary. This is not an efficiency rating.";
      if (scopes.includes("municipality")) text += " Statistics Canada’s individual city accounts cover 2018–2020.";
      if (scopes.includes("local sector")) text += " A local sector combines all municipalities and other local public administrations in the province or territory.";
      if (scopes.includes("metro")) text += " South African metros report to June 30 and exclude councillor pay. Before 2023 the total comes from the expense lines.";
      if (scopes.some(x => x !== "metro")) text += " Canada uses the fiscal year ending nearest December 31.";
    }
    if (prices && nz.some(k => k.startsWith("HK"))) {
      text += " Hong Kong’s Composite CPI covers the combined population. Groups A, B and C refer to lower, middle and higher spending. Spending and income groups can differ.";
    }
    if (prices && nz.some(k => k === "CAN" || k.startsWith("CA-")))
      text += " Canadian index values use 2002 = 100. The table shows last year’s index and this year’s index for each month.";
    if (stays)
      text =
        "One guest staying three nights counts as three guest nights. Choose a destination, origin market or national total first. The second list shows the same type. These historical tables end in 2020.";
    if (sales)
      text = "Each eligible Estonian report lists positive sales by destination. A report can name several markets. The percentages show how often a market appears, regardless of sale size. The latest filing year can change.";
    if (oil)
      text = "We divide each month’s output by the number of days in that month. A value of 120 means 20% more oil per day than that place produced on average in 2016. Only shared months appear. Withheld production stays blank.";
    if (fisheries) {
      text = "A reading of 80 means 20% less weight than in 2015. Species, fishing areas and weighing methods differ. Use the lines to compare changes over time.";
      const regions = new Set(nz.map(code => code.split("-")[0]));
      if (nz.includes("CA-ATL")) text += " DFO’s Atlantic coast includes Quebec.";
      if (regions.has("SPC")) text += " The Pacific Community models catches for an entire stock. The figures cannot tell you how healthy a stock is.";
      if (regions.has("FO")) text += " Faroese weights include fish processed at sea. Canadian landings use live-weight equivalents.";
      if (regions.has("GL")) text += " Greenland reports landings in live weight.";
    }
    if (topic === "mines")
      text = "100 is each series’ own production in 2019. Canada reports recoverable metal. DR Congo reports production on a different basis. Compare growth, and check the original quantities below.";
    if (cars)
      text = "Each percentage uses all car registrations in Malaysia that month. The counts below are registrations by fuel. Sales and the fleet already on the road can differ.";
    if (topic === "prices" && nz.some(k => k.startsWith("PH")))
      text += " In the Philippines, the lowest 30% are households ranked by income. They also count in the all-households measure. The rice series covers rice alone.";
    if (topic === "cape")
      text =
        "The last shared reading here is " +
        rows.at(-1).x[1] +
        ". The combined figure weights dams by capacity. Levels can exceed 100% of nominal capacity. Gaps mark missing readings.";
    if (topic === "policy") {
      text =
        "The BIS records the policy rate at each month-end. Countries use different instruments. These are central bank rates, distinct from consumer borrowing costs.";
      if (nz.includes("JPN"))
        text += " Breaks in Japan’s series are left blank, including 2001–06 and 2013–16.";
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
      if (nz.includes("KOR"))
        text += " South Korea counts registrations in the filing month. Delays can shift a count into another month, including January.";
      if (nz.includes("HKG"))
        text += " Hong Kong counts births in the month they occurred.";
      if (nz.includes("SWE") && +range >= 2025)
        text += " Sweden applies a small privacy adjustment.";
    }
    el("explain").textContent = text;
    const notice = el("source-note");
    notice.hidden = true;
    if (cash && nz.some(k => k.startsWith("JP-"))) {
      notice.textContent = data.credit;
      notice.hidden = false;
    } else if (municipal && nz.some(k => k.startsWith("ZA-"))) {
      const published = [...new Set(rows.flatMap(r => [r.x[7],r.y[7]]).filter(Boolean))];
      notice.textContent = "Source · National Treasury of South Africa, Municipal Money. Published " + published.join(", ") + ".";
      notice.hidden = false;
    } else if (nz.some(k => k.startsWith("HK"))) {
      notice.textContent = "Hong Kong data © Government of the Hong Kong Special Administrative Region, Census and Statistics Department, via DATA.GOV.HK.";
      notice.hidden = false;
    }
    if (topic === "cape" && nz.includes("theewaterskloof"))
      el("explain").append(
        " The satellite view measures wet area. The readings there may fall on other dates in the month.",
      );
    if (cars) {
      const link = node("a", "Canada’s separate quarterly new vehicle table ↗");
      link.href = "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=2010002501";
      el("explain").append(" ", link);
    }
    if (!cash && !municipal && data.reference && (topic !== "policy" || nz.includes("ZAF"))) {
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
          for (const [j,p] of [x,y].entries())
            tr.append(
              node(
                "td",
                num(p[0]) +
                  (detail(p,nz[j]) ? " · " + detail(p,nz[j]) : ""),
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
        : annual || cars || prices || oil || topic === "policy"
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
        if (mines || cars || cash || municipal || sales) key.append(node("small", detail(p)));
        if (birth)
          key.append(
            node(
              "small",
              p[1].toLocaleString("en-CA") +
                ([a,b][j] === "KOR" || [a,b][j] === "CA-ON" ? " registrations · " : " births · ") +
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
  el("canada").onclick = () => {
    if (b === "CAN") b = a;
    a = "CAN";
    update(series.range, series.rows[idx].m);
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
  update(params.get("range") || (cars || prices ? "60" : "all"), params.get("month"));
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
  const baseline = birth || mines ? 100 : 0;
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
      cash && j !== 0 && Math.abs(j) < 0.01 ? (+j.toPrecision(2)).toExponential() : annual
        ? Intl.NumberFormat("en-CA", { notation: "compact" }).format(j)
        : String(+j.toFixed(2)),
    );
  }
  const ticks = Math.max(
    2,
    Math.min(rows.length, Math.floor((right - left) / (birth ? 39 : 85))),
  );
  for (let j = 0; j < (rows.length === 1 ? 1 : ticks); j++) {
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
  .then(async data => {
    if (prices && params.has("challenge")) {
      const { startChallenge } = await import("./challenge.mjs");
      return startChallenge(data, params);
    }
    el("try-inflation").hidden = !prices;
    start(data);
  })
  .catch(() => {
    el("status").hidden = false;
    el("status").textContent =
      "Could not open this comparison. Reload to try again or choose another topic.";
  });
