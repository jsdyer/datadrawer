// The seed fixes both the deal and the order of choices without tracking players.
export function random(seed) {
  let n = 2166136261;
  for (const ch of seed) n = Math.imul(n ^ ch.charCodeAt(0), 16777619);
  return () => {
    n = (Math.imul(n, 1664525) + 1013904223) >>> 0;
    return n / 4294967296;
  };
}
export function shuffle(rows, r) {
  const a = [...rows];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(r() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}
// Sample a subject first so large collections cannot crowd out smaller ones.
export function deal(cards, seed) {
  const r = random(seed),
    groups = new Map();
  for (const c of cards) {
    if (!groups.has(c.k)) groups.set(c.k, []);
    groups.get(c.k).push(c);
  }
  return shuffle(groups.values(), r).map((a) => {
    const chosen = a.filter((c) => c.featured),
      pool = chosen.length && r() < 0.62 ? chosen : a;
    return pool[Math.floor(r() * pool.length)];
  });
}
export function neighbours(card, cards, shapes, n = 4) {
  const [a] = shapes[card.slug],
    best = new Map();
  for (const c of cards) {
    if (c.k === card.k) continue;
    const [b] = shapes[c.slug],
      d = a.reduce((t, v, i) => t + (v - b[i]) ** 2, 0);
    if (!best.has(c.k) || best.get(c.k).d > d) best.set(c.k, { c, d });
  }
  return [...best.values()]
    .sort((x, y) => x.d - y.d)
    .slice(0, n)
    .map((x) => x.c);
}
export function split(n) {
  return Math.max(2, Math.min(n - 4, Math.floor(n * 0.66)));
}
export function bounds(values) {
  const lo = Math.min(...values),
    hi = Math.max(...values),
    pad = (hi - lo || Math.abs(hi) || 1) * 0.55;
  return [lo - pad, hi + pad];
}
export function stroke(a, i, y, j, z) {
  if (i > j) return stroke(a, j, z, i, y);
  for (let k = i; k <= j; k++)
    a[k] = i === j ? z : y + ((z - y) * (k - i)) / (j - i);
}
export function error(actual, guess) {
  return (
    actual.reduce((n, v, i) => n + Math.abs(v - guess[i]), 0) / actual.length
  );
}
export const pattern = ["mystery", "draw", "first", "mystery", "draw"];
