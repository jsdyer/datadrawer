export const topics = {
  banknotes: {
    pair: ["CA-100", "JP-10000"],
    title: "How much of the money in circulation is in large bills?",
    unit: "Share of banknote value outstanding on December 31 (%) · coins excluded",
    slug: "canada-japan-banknotes",
  },
  municipal: {
    pair: ["CA-5915022", "ZA-CPT"],
    title: "How much of municipal spending goes to employees?",
    unit: "Employee costs as a share of expenses (%) · fiscal years",
    slug: "vancouver-cape-town-expenses",
  },
  fisheries: {
    pair: ["CA-ALL", "FO-ALL"],
    title: "How have reported catches and landings changed?",
    unit: "Annual weight relative to each series’ own 2015 level (100)",
    slug: "canada-faroe-landings",
  },
  oil: {
    pair: ["CA-NL", "NOR"],
    title: "How has daily oil production changed since 2016?",
    unit: "Daily output each month · each place’s average day in 2016 = 100",
    slug: "newfoundland-norway-oil",
  },
  sales: {
    pair: ["CAN", "USA"],
    title: "Which markets appear in Estonian annual reports?",
    unit: "Share of reports listing positive sales by destination (%)",
    slug: "estonia-canada-sales",
  },
  mines: {
    pair: ["CA-CU", "CD-CU"],
    title: "How has mine production changed since 2019?",
    unit: "Production index · each series starts at 100 in 2019",
    slug: "copper-canada-congo",
  },
  cars: {
    pair: ["electric", "hybrid"],
    title: "What fuels Malaysia’s newly registered cars?",
    unit: "Share of car registrations in Malaysia (%)",
    slug: "malaysia-cars-by-fuel",
  },
  prices: {
    pair: ["CAN", "DEU"],
    title: "Where did inflation peak first?",
    unit: "Change in prices from the same month a year earlier (%)",
    slug: "inflation-canada-germany",
  },
  policy: {
    pair: ["CAN", "ZAF"],
    title: "When were their central bank rates furthest apart?",
    unit: "Annual policy rate at month-end (%) · BIS",
    slug: "south-africa-canada-policy",
  },
  cape: {
    pair: ["system", "theewaterskloof"],
    title: "When were the dams at their lowest?",
    unit: "Water stored as a share of gross capacity (%) · last reading in each month",
    slug: "cape-town-reservoir-storage",
  },
  morocco: {
    pair: ["RAK", "AGA"],
    title: "Where did visitors spend more nights?",
    unit: "Annual guest nights in Morocco’s tourist accommodation · 2012–2020",
    slug: "morocco-guest-nights",
  },
  rates: {
    pair: ["CAN", "PER"],
    title: "When did the two central banks agree?",
    unit: "Policy rate (%) on the last date both banks reported each month",
    slug: "canada-peru-rates",
  },
  births: {
    pair: ["CAN", "ISL"],
    title: "When is the busiest birth season?",
    unit: "Births per day · each place’s annual daily average = 100",
    slug: "nordic-birth-seasons",
  },
};
export const monthLabel = (time) =>
  new Intl.DateTimeFormat("en-CA", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(time + "-01T00:00:00Z"));
export function pairFor(data, topic, a, b) {
  const keys = Object.keys(data.places);
  if (!keys.includes(a)) a = topics[topic].pair[0];
  const compatible = (k) =>
    topic !== "morocco" || data.groups[k] === data.groups[a];
  if (!keys.includes(b) || a === b || !compatible(b))
    b = [...topics[topic].pair.slice().reverse(), ...keys].find(
      (k) => k !== a && keys.includes(k) && compatible(k),
    );
  return [a, b];
}
export const ordinal = (m) => Number(m.slice(0, 4)) * 12 + Number(m.slice(5));
export const dated = (topic) => ["rates", "policy", "cape"].includes(topic);
export const yearly = (topic) => ["fisheries", "sales", "morocco", "mines", "municipal", "banknotes"].includes(topic);
export const displayTime = (time, topic) =>
  yearly(topic) ? time.slice(0, 4) : monthLabel(time);

export function compare(data, topic, a, b, period) {
  const left = data.places[a],
    right = data.places[b];
  const months = Object.keys(left)
    .filter((m) => right[m])
    .sort();
  if (!months.length) throw new Error("No observations in common");
  let ranges, range, times;
  if (topic === "births") {
    const years = new Map();
    for (const m of months)
      years.set(m.slice(0, 4), (years.get(m.slice(0, 4)) || 0) + 1);
    ranges = [...years]
      .filter(([, n]) => n === 12)
      .reverse()
      .map(([y]) => [y, y]);
    if (!ranges.length) throw new Error("No complete shared year");
    range = ranges.find(([y]) => period === y)?.[0] || ranges[0][0];
    times = months.filter((m) => m.startsWith(range));
  } else {
    const since = (n) => ordinal(months.at(-1)) - n;
    ranges =
      yearly(topic)
        ? [["all", "All shared years"]]
        : [
            ["all", "All shared months"],
            ...[12, 36, 60, 120]
              .filter((n) => months.length > n)
              .map((n) => [String(n), "Last " + n + " months"]),
          ];
    range = ranges.some(([k]) => k === period) ? period : "all";
    times =
      range === "all"
        ? months
        : months.filter((m) => ordinal(m) > since(Number(range)));
  }
  const rows = times.map((m) => ({
    m,
    x: left[m],
    y: right[m],
    delta: +(left[m][0] - right[m][0]).toFixed(topic === "banknotes" ? 9 : 6),
  }));
  if (!rows.length) throw new Error("No observations in common");
  const best = (project) =>
    rows.reduce((i, r, j) => (project(r) > project(rows[i]) ? j : i), 0);
  return {
    rows,
    ranges,
    range,
    wide: best((r) => Math.abs(r.delta)),
    near: best((r) => -Math.abs(r.delta)),
    lows: [best((r) => -r.x[0]), best((r) => -r.y[0])],
    peaks: [best((r) => r.x[0]), best((r) => r.y[0])],
  };
}
export const amount = (v, topic) =>
  topic === "banknotes" && v !== 0 && Math.abs(v) < 0.01
    ? String(+v.toPrecision(3))
    : topic === "morocco"
    ? v.toLocaleString("en-CA")
    : v.toFixed(topic === "births" ? 1 : 2);
export const value = (v, topic) =>
  amount(v, topic) + (["births", "morocco", "mines", "oil", "fisheries"].includes(topic) ? "" : "%");
export function finding(series, topic, names) {
  const { rows, peaks } = series;
  if (topic === "banknotes" || topic === "municipal") {
    const start = rows[0], end = rows.at(-1);
    if (rows.length === 1) return "Only " + displayTime(end.m,topic) + " appears in both series.";
    if (topic === "banknotes") {
      const canadian = names.findIndex(name => name === "Canada · $100");
      if (canadian !== -1) {
        const key = canadian ? "y" : "x";
        const crossed = rows.findIndex(r => r[key][0] > 50);
        if (crossed > 0)
          return "In " + displayTime(rows[crossed].m,topic) +
            ", $100 bills passed half of Canadian banknote value. By " +
            displayTime(end.m,topic) + " their share was " + value(end[key][0],topic) + ".";
      }
    }
    const from = displayTime(start.m,topic), to = displayTime(end.m,topic);
    return "From " + from + " to " + to + ", " +
      ["x","y"].map((key,i) => {
        const diff = +(end[key][0] - start[key][0]).toFixed(9);
        return names[i] + (diff ? (diff > 0 ? " rose " : " fell ") +
          amount(Math.abs(diff), topic) + " percentage points" : " was unchanged");
      }).join(" and ") + ".";
  }
  if (topic === "sales") {
    const {m,x,y} = rows.at(-1);
    return "Of " + x[2].toLocaleString("en-CA") + " eligible reports in " + m.slice(0,4) +
      (x[3] ? " (provisional)" : "") + ", " +
      [x,y].map((p,i) => p[1].toLocaleString("en-CA") + " reported sales to " + names[i]).join(" and ") + ".";
  }
  if (topic === "oil" || topic === "fisheries") {
    const {m,x,y} = rows.at(-1);
    return "In " + displayTime(m, topic) + ", " + [x,y].map(([n],i) =>
      names[i] + (n === 100 ? " matched" : " was " + amount(Math.abs(n-100), topic) +
      (n > 100 ? "% above" : "% below")) +
      (topic === "oil" ? " its 2016 daily average" : " its 2015 weight")).join(" and ") + ".";
  }
  if (topic === "mines") {
    const r = rows.at(-1);
    return "From 2019 to " + r.m.slice(0, 4) + ", " + [r.x, r.y].map(([index], i) =>
      names[i] + (index === 100 ? " was unchanged" : (index > 100 ? " rose " : " fell ") +
        Math.abs(index - 100).toFixed(1) + "%")).join(" and ") + ".";
  }
  if (topic === "cars") {
    const r = rows.at(-1);
    return "In " + monthLabel(r.m) + ", " + r.x[2].toLocaleString("en-CA") +
      " cars were registered. " + [r.x, r.y].map((p,i) =>
        names[i] + " accounted for " + value(p[0],topic)).join(" and ") + ".";
  }
  if (topic === "morocco") {
    const flips = rows.filter((r, i) => i && r.delta * rows[i - 1].delta < 0);
    const r = flips.at(-1) || rows.at(-1);
    if (!r.delta)
      return (
        "Both recorded the same number of guest nights in " +
        r.m.slice(0, 4) +
        "."
      );
    return (
      names[r.delta > 0 ? 0 : 1] +
      (flips.length ? " took the lead in " : " led in ") +
      r.m.slice(0, 4) +
      " by " +
      amount(Math.abs(r.delta), topic) +
      " guest nights."
    );
  }
  if (topic === "cape")
    return series.lows
      .map(
        (idx, i) =>
          names[i] +
          " reached a low of " +
          value(rows[idx][i ? "y" : "x"][0], topic) +
          " on " +
          rows[idx].x[1] +
          ".",
      )
      .join(" ");
  if (topic === "policy") {
    const r = rows.at(-1);
    return (
      "On " +
      r.x[1] +
      ", " +
      names[0] +
      " stood at " +
      value(r.x[0], topic) +
      " and " +
      names[1] +
      " at " +
      value(r.y[0], topic) +
      "."
    );
  }
  if (topic === "rates") {
    const ties = rows.filter((r) => r.delta === 0);
    const last = ties.at(-1);
    return last
      ? "Rates matched in " +
          ties.length +
          " of " +
          rows.length +
          " months. The latest tie was " +
          value(last.x[0], topic) +
          " in " +
          monthLabel(last.m) +
          "."
      : "The two rates differed every month in this range.";
  }
  return peaks
    .map((idx, i) => {
      const peak = rows[idx][i ? "y" : "x"][0];
      const date = monthLabel(rows[idx].m);
      if (topic === "births")
        return (
          names[i] +
          " peaked in " +
          date +
          ", " +
          (peak - 100).toFixed(1) +
          "% above the daily average."
        );
      return (
        names[i] +
        " reached its high of " +
        value(peak, topic) +
        " in " +
        date +
        "."
      );
    })
    .join(" ");
}
export function toCSV(rows, topic, a, b, sources = []) {
  const annual = yearly(topic);
  const cols = [
    annual ? "year" : "month",
    a,
    b,
    "first_minus_second_" +
      (["mines","fisheries","oil"].includes(topic) ? "index_points" : topic === "morocco"
        ? "guest_nights"
        : topic === "births"
          ? "index_points"
          : "percentage_points"),
  ];
  const fields = {
    oil: ["output_per_day","unit","provisional","monthly_volume","days"],
    sales: ["reports_naming_destination","eligible_reports","provisional"],
    fisheries: ["weight","unit","assessment_year"],
    municipal: ["employee_costs","expenses","currency","fiscal_end","provisional","expense_basis","treasury_publication"],
    banknotes: ["denomination_value","total_notes_value","currency","source_code"],
    prices: ["index_year_ago","index_now","statcan_vector"],
  }[topic];
  // Skip the two source amounts for Japan, including in older cached comparisons.
  const start = [a,b].map((code,i) =>
    !fields || !(rows[0]?.[i ? "y" : "x"].length > 1) ? 0 :
      topic === "banknotes" && code.startsWith("JP-") ? 3 : 1);
  for (const [i,code] of [a,b].entries())
    if (start[i]) cols.push(...fields.slice(start[i] - 1).map(k => code + "_" + k));
  if (topic === "cars") cols.push(a+"_count", b+"_count", "total_cars");
  if (topic === "mines")
    for (const code of [a,b]) cols.push(code+"_quantity", code+"_unit", code+"_provisional");
  if (dated(topic)) cols.push("as_of");
  if (topic === "births")
    cols.push(...[a,b].map(k => k + (["CA-ON","KOR"].includes(k) ? "_registrations" : "_births")), "calendar_days");
  if (sources.length) cols.push("credits_and_licences");
  const escape = (s) =>
    /[",\r\n]/.test(s)
      ? '"' + String(s).replaceAll('"', '""') + '"'
      : String(s);
  return (
    [
      cols,
      ...rows.map(({ m, x, y, delta }) => [
        annual ? m.slice(0, 4) : m,
        x[0],
        y[0],
        delta,
        ...(start[0] ? x.slice(start[0]) : []),
        ...(start[1] ? y.slice(start[1]) : []),
        ...(topic === "cars" ? [x[1],y[1],x[2]] : []),
        ...(topic === "mines" ? [...x.slice(1), ...y.slice(1)] : []),
        ...(dated(topic)
          ? [x[1]]
          : topic === "births"
            ? [x[1], y[1], x[2]]
            : []),
        ...(sources.length ? [sources.join(" | ")] : []),
      ]),
    ]
      .map((r) => r.map(escape).join(","))
      .join("\r\n") + "\r\n"
  );
}
