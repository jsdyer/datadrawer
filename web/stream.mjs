// One turn per subject, then one turn per collection within that subject.
// Rotate chart types when there is a choice. A seed recreates the same walk.
export function explore(cards, seed) {
  let n = Number(seed) >>> 0;
  const random = () =>
    (n = (Math.imul(n, 1664525) + 1013904223) >>> 0) / 4294967296;
  function shuffle(a) {
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  }
  const topics = new Map();
  for (const c of shuffle([...cards])) {
    const t = c.group.topic;
    if (!topics.has(t)) topics.set(t, new Map());
    const groups = topics.get(t);
    if (!groups.has(c.k)) groups.set(c.k, { turns: 0, buckets: new Map() });
    const { buckets } = groups.get(c.k);
    const key = String(!!c.featured) + c.style;
    if (!buckets.has(key)) buckets.set(key, []);
    buckets.get(key).push(c);
  }
  const out = [];
  const onlyTools = cards.length && cards.every((c) => c.group.origin);
  const boostVisual = (Number(seed) & 1) === 0;
  const illustrated = (c) =>
    c.style === "interactive" ||
    (c.featured &&
      ["radar", "langley-glow", "halifax-glow", "petlicences", "grocer"].some(
        (x) => x === c.k || x === c.slug,
      ));
  while (topics.size) {
    const round = shuffle([...topics.keys()]);
    while (round.length) {
      const last = out.at(-1);
      // Give an imported chart an early turn without overriding subject rotation.
      const preferTool =
        out.length === (onlyTools ? 0 : 2) && !out.some(illustrated);
      const candidates = [];
      for (const t of round) {
        const groups = topics.get(t);
        const min = Math.min(...Array.from(groups.values(), (g) => g.turns));
        for (const g of groups.values()) {
          if (g.turns !== min) continue;
          for (const [key, pile] of g.buckets) {
            const c = pile.at(-1);
            const score =
              (last?.group.topic !== t ? 64 : 0) +
              (preferTool && c.group.origin
                ? boostVisual && illustrated(c)
                  ? 48
                  : 32
                : 0) +
              (last?.k !== c.k ? 8 : 0) +
              (!!c.featured === (out.length % 3 !== 2) ? 4 : 0) +
              (last?.style !== c.style ? 2 : 0) +
              random();
            candidates.push({ score, t, g, key, pile });
          }
        }
      }
      const { t, g, key, pile } = candidates.reduce((a, b) =>
        a.score > b.score ? a : b,
      );
      const c = pile.pop();
      out.push(c);
      g.turns++;
      if (!pile.length) g.buckets.delete(key);
      if (!g.buckets.size) topics.get(t).delete(c.k);
      if (!topics.get(t).size) topics.delete(t);
      round.splice(round.indexOf(t), 1);
    }
  }
  return out;
}

export function landmarks(points) {
  // Only compare the same series. The two ends still show both values on a pair.
  const found = points.map((r, i) => i).filter((i) => points[i][1] != null);
  const low = found.reduce((a, b) => (points[a][1] <= points[b][1] ? a : b));
  const high = found.reduce((a, b) => (points[a][1] >= points[b][1] ? a : b));
  return [
    ["First", 0],
    ["Low", low],
    ["High", high],
    ["Latest", points.length - 1],
  ];
}

// A change from 20% to 25% is five percentage points. Avoid implying a
// relative change or dividing by a zero (or negative) baseline.
export function difference(from, to, unit) {
  const delta = to - from;
  if (!delta) return "has the same value.";
  const units = /^(%|percent\b)/i.test(unit) ? "percentage points" : unit;
  const amount = Math.abs(delta).toLocaleString("en-CA", {
    maximumSignificantDigits: 8,
  });
  return "is " + amount + " " + units + (delta > 0 ? " higher." : " lower.");
}

// Never substitute a neighbouring month, even on sparse or thinned charts.
export function previousYear(points, selected) {
  const t = points[selected]?.[0];
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(t)) return -1;
  const previous = String(Number(t.slice(0, 4)) - 1).padStart(4, "0") + t.slice(4);
  return points.findIndex(([date, value]) => date === previous && Number.isFinite(value));
}
