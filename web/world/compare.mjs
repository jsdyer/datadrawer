export const topics = {
  prices: {
    pair: ["CAN", "DEU"],
    title: "Where did inflation peak first?",
    unit: "Change in prices from the same month a year earlier (%)",
    slug: "inflation-canada-germany",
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
  if (!keys.includes(b) || a === b)
    b = [...topics[topic].pair.slice().reverse(), ...keys].find(
      (k) => k !== a && keys.includes(k),
    );
  return [a, b];
}
export function compare(data, topic, a, b, period) {
  const left = data.places[a],
    right = data.places[b];
  const months = Object.keys(left)
    .filter((m) => right[m])
    .sort();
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
    ranges = [
      ["all", "All shared months"],
      ...[12, 36, 60, 120]
        .filter((n) => months.length > n)
        .map((n) => [String(n), "Last " + n + " months"]),
    ];
    range = ranges.some(([k]) => k === period) ? period : "all";
    times = range === "all" ? months : months.slice(-Number(range));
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
    peaks: [best((r) => r.x[0]), best((r) => r.y[0])],
  };
}
export const value = (v, topic) =>
  topic === "births"
    ? v.toFixed(1)
    : v.toFixed(topic === "prices" ? 1 : 2) + "%";
export function finding(series, topic, names) {
  const { rows, peaks } = series;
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
export function toCSV(rows, topic, a, b) {
  const cols = [
    "month",
    a,
    b,
    "first_minus_second_" +
      (topic === "births" ? "index_points" : "percentage_points"),
  ];
  if (topic === "rates") cols.push("as_of");
  if (topic === "births")
    cols.push(a + "_births", b + "_births", "calendar_days");
  return (
    [
      cols,
      ...rows.map(({ m, x, y, delta }) => [
        m,
        x[0],
        y[0],
        delta,
        ...(topic === "rates"
          ? [x[1]]
          : topic === "births"
            ? [x[1], y[1], x[2]]
            : []),
      ]),
    ]
      .map((r) => r.join(","))
      .join("\r\n") + "\r\n"
  );
}
