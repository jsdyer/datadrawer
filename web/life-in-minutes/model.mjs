// A cell contains estimate, low and high. A missing or rounded-to-zero share
// cannot support an exact percentage-point difference.
export function compare(days) {
  if (days.length !== 2 || days.some((d) => d.length !== 288))
    throw Error("Incomplete clocks");
  const paired = [];
  let largest,
    peak = -1;
  for (let slot = 0; slot < 288; slot++) {
    const [a, b] = days.map((d) => d[slot][0]);
    if (![a, b].every(Number.isFinite)) continue;
    const gap = Math.abs(Math.round((b - a) * 10));
    paired.push(slot);
    if (gap > peak) {
      peak = gap;
      largest = slot;
    }
  }
  return { paired, largest };
}

export function hour(slot, offset = 0) {
  const hours = Math.floor(slot / 12);
  return (
    (hours % 12 || 12) +
    ":" +
    String((slot % 12) * 5 + offset).padStart(2, "0") +
    (hours < 12 ? " am" : " pm")
  );
}

export function duration(value) {
  if (!Number.isFinite(value)) return "—";
  return value >= 60
    ? Math.floor(value / 60) + "h " + (value % 60) + "m"
    : value + "m";
}

// StatsCan's 2022 activity tree. Show one level at a time to avoid double counting.
export const levels = {
  all: [1, 4, 5, 6, 7, 11, 16, 17, 18, 19, 20, 23, 26],
  1: [2, 3],
  7: [8, 9, 10],
  11: [12, 13, 14, 15],
  20: [21, 22],
  23: [24, 25],
};
export const category = (row) => Number(/a(\d+)y/.exec(row.id)[1]);

export function byActivity(rows, selected, level) {
  return rows
    .filter(
      (row) =>
        row.geo === selected.geo &&
        row.age === selected.age &&
        row.gender === selected.gender &&
        levels[level].includes(category(row)),
    )
    .sort(
      (a, b) => (b.value ?? -1) - (a.value ?? -1) || category(a) - category(b),
    );
}

// Match the exact period and release hash, even if a decade contains
// multiple observations of a revised year.
export function readings(latest, files) {
  return Object.keys(latest)
    .sort()
    .map((period) => {
      const { file, hash, count } = latest[period];
      const match = files[file].find(
        (r) => r.period === period && r.hash === hash,
      );
      if (
        !match ||
        !count ||
        match.rows.length !== count ||
        new Set(match.rows.map((r) => r.id)).size !== count
      )
        throw Error("Saved records disagree with the index");
      return match;
    });
}

export function intervalStatus([v, lo, hi]) {
  if (v === "0s") return "Rounded to zero";
  if (!Number.isFinite(v)) return "Unavailable";
  if (![lo, hi].every(Number.isFinite)) return "No published range";
  return lo <= v && v <= hi ? "" : "Source range excludes estimate";
}
