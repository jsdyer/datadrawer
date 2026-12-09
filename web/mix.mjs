import { fold } from "./shared.mjs";
import { linkedNames } from "./tools.mjs";
const clean = (s) =>
  fold(s)
    .replaceAll("₂", "2")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
export function prepare(index) {
  const terms = new Map();
  for (const [k, d] of Object.entries(index.groups))
    terms.set(
      k,
      clean(
        [
          k,
          d.name,
          d.topic,
          d.keywords,
          d.publisher,
          d.unit,
          ...linkedNames(k),
        ].join(" "),
      ),
    );
  return index.cards.map((c) => ({
    ...c,
    group: index.groups[c.k],
    text: clean(
      [c.title, c.words, c.id, c.slug, c.style, terms.get(c.k)].join(" "),
    ),
  }));
}
export function match(cards, p, saved) {
  const words = clean(p.q).split(" ").filter(Boolean);
  return cards.filter(
    (c) =>
      (!p.group || c.k === p.group) &&
      (!p.topic || c.group.topic === p.topic) &&
      (!p.guess || c.game) &&
      (!p.period ||
        (p.period === "century"
          ? Number(c.end.slice(0, 4)) - Number(c.start.slice(0, 4)) >= 100
          : c.group.rate === p.period)) &&
      (p.shelf === "saved"
        ? saved.has(c.slug)
        : p.shelf !== "stories" || c.featured) &&
      words.every((w) => c.text.includes(w)),
  );
}
// Seeded order keeps Back and shared shuffles useful. Deal once from each
// collection before returning to its remaining places, even for very large tables.
export function mix(cards, seed) {
  let n = Number(seed) >>> 0;
  const random = () => {
    n = (Math.imul(n, 1664525) + 1013904223) >>> 0;
    return n / 4294967296;
  };
  function shuffle(a) {
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  }
  function deal(items) {
    const groups = new Map();
    for (const c of shuffle(items)) {
      if (!groups.has(c.k)) groups.set(c.k, []);
      groups.get(c.k).push(c);
    }
    const deck = [];
    while (groups.size)
      for (const key of shuffle([...groups.keys()])) {
        const g = groups.get(key);
        deck.push(g.pop());
        if (!g.length) groups.delete(key);
      }
    return deck;
  }
  const stories = deal(cards.filter((c) => c.featured)),
    rest = deal(cards.filter((c) => !c.featured)),
    out = [];
  let i = 0,
    j = 0;
  while (out.length < cards.length)
    out.push(
      i < stories.length &&
        (out.length < 2 || out.length % 3 === 0 || j === rest.length)
        ? stories[i++]
        : rest[j++],
    );
  return out;
}
export const dateText = (t, rate) =>
  rate === "year"
    ? t.slice(0, 4)
    : rate === "quarter"
      ? t.slice(0, 4) + " Q" + (1 + Math.floor((Number(t.slice(5, 7)) - 1) / 3))
      : t.includes("T")
        ? t.slice(0, 16).replace("T", " ") + " UTC"
        : t;
