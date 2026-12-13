export const topics = {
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
const yearly = (topic) => ["morocco", "mines"].includes(topic);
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
    delta: +(left[m][0] - right[m][0]).toFixed(6),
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
  topic === "morocco"
    ? v.toLocaleString("en-CA")
    : v.toFixed(topic === "births" ? 1 : 2);
export const value = (v, topic) =>
  amount(v, topic) + (["births", "morocco", "mines"].includes(topic) ? "" : "%");
export function finding(series, topic, names) {
  const { rows, peaks } = series;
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
          " had its busiest month in " +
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
      (topic === "mines" ? "index_points" : annual
        ? "guest_nights"
        : topic === "births"
          ? "index_points"
          : "percentage_points"),
  ];
  if (topic === "cars") cols.push(a+"_count", b+"_count", "total_cars");
  if (topic === "mines")
    for (const code of [a,b]) cols.push(code+"_quantity", code+"_unit", code+"_provisional");
  if (dated(topic)) cols.push("as_of");
  if (topic === "births")
    cols.push(a + "_births", b + "_births", "calendar_days");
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
