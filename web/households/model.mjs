// Discard invalid percentages, including missing values. Zero is a measurement.
export function sample(round, item, area = 0) {
  const n = round.values[item]?.[area];
  return Number.isFinite(n) && n >= 0 && n <= 100 ? n : null;
}

export function catalogue(data) {
  const groups = new Map();
  const items = Object.keys(data.indicators);
  for (const round of data.surveys) {
    if (!items.some((i) => sample(round, i) !== null)) continue;
    if (!groups.has(round.country)) groups.set(round.country, []);
    groups.get(round.country).push(round);
  }
  if (!groups.size) throw new Error("No survey rounds");
  for (const rounds of groups.values()) {
    rounds.sort((a, b) => a.year - b.year || a.id.localeCompare(b.id));
  }
  return new Map(
    [...groups].sort(([, a], [, b]) =>
      a.at(-1).name.localeCompare(b.at(-1).name, "en-CA"),
    ),
  );
}

export function selection(groups, indicators, query) {
  const country = groups.has(query.country)
    ? query.country
    : groups.has("KE")
      ? "KE"
      : groups.keys().next().value;
  const rounds = groups.get(country);
  const round = rounds.find((r) => r.id === query.survey) ?? rounds.at(-1);
  const items = Object.keys(indicators).filter(
    (key) => sample(round, key) !== null,
  );
  const item =
    [query.item, "mobile", "electricity"].find((key) => items.includes(key)) ??
    items[0];
  const ranking = items
    .slice()
    .sort((a, b) => sample(round, b) - sample(round, a));
  return { country, rounds, round, items, item, ranking };
}

export function gap(a, b) {
  return a === null || b === null ? null : Math.round(10 * (a - b)) / 10;
}

export function comparison({ round, item, ranking, rounds }) {
  const electric = sample(round, "electricity");
  const history = rounds.filter((r) => sample(r, item) !== null);
  return {
    higher:
      electric === null
        ? null
        : ranking.filter((i) => sample(round, i) > electric),
    aboveElectricity: gap(sample(round, item), electric),
    urbanMinusRural: gap(sample(round, item, 1), sample(round, item, 2)),
    first: history[0],
    last: history.at(-1),
    change:
      history.length > 1
        ? gap(sample(history.at(-1), item), sample(history[0], item))
        : null,
  };
}

export function discover(groups, indicators, country) {
  // Randomly choose a different country, then highlight the largest
  // positive gap over electricity in its most recent comparable round.
  const others = [...groups.keys()].filter((key) => key !== country);
  if (!others.length) return { country };
  const next = others[Math.floor(Math.random() * others.length)];
  const round = groups
    .get(next)
    .findLast(
      (r) =>
        sample(r, "electricity") !== null &&
        Object.keys(indicators).some(
          (key) =>
            sample(r, key) !== null &&
            sample(r, key) > sample(r, "electricity"),
        ),
    );
  if (!round) return { country: next };
  return {
    country: next,
    survey: round.id,
    item: selection(groups, indicators, { country: next, survey: round.id })
      .ranking[0],
  };
}
