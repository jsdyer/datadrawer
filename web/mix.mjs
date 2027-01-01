import { fold, seriesTerms } from "./shared.mjs";
import { linkedNames, origin } from "./tools.mjs";
const clean = (s) =>
  fold(s)
    .replaceAll("₂", "2")
    .replace(/\b(b\.c|a\.b|s\.k|m\.b|o\.n|q\.c|n\.[bslut]|p\.e(?:\.i)?|y\.t)\b\.?/g, s => s.replaceAll(".", ""))
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
// Match whole words and their beginnings, so rain finds rainfall without
// finding trains. Only a complete related tool name broadens the search.
const aliases = new Map([
  ["egg", ["egg", "eggs"]],
  ["baby", ["baby", "birth"]],
  ["babies", ["baby", "birth"]],
  ["plane", ["airline", "aviation", "aircraft"]],
  ["planes", ["airline", "aviation", "aircraft"]],
  ["airplanes", ["airline", "aviation", "aircraft"]],
  ["cost", ["cost", "price"]],
  ["prices", ["price", "cost"]],
]);
const forms = (w) =>
  aliases.get(w) ??
  (w.endsWith("ies") && w.length > 4
    ? [w, w.slice(0, -3) + "y"]
    : w.endsWith("s") && w.length > 3 && !w.endsWith("ss")
      ? [w, w.slice(0, -1)]
      : [w]);
export function prepare(index) {
  const groups = new Map();
  for (const [k, d] of Object.entries(index.groups))
    groups.set(k, {
      ...d,
      origin: origin(k),
      searchText:
        " " +
        clean([k, d.name, d.keywords, d.unit, d.publisher].join(" ")) +
        " ",
      tools: linkedNames(k).map(clean),
      subject: clean(d.topic),
    });
  for (const c of index.cards) {
    if (!c.seriesNames) continue;
    const group = groups.get(c.k);
    group.seriesTerms ??= new Set();
    for (const word of seriesTerms(c.seriesNames)) group.seriesTerms.add(word);
  }
  return index.cards.map((c) => ({
    ...(c.seriesNames ? { seriesText: " " + clean(c.seriesNames.join(" ")) + " " } : {}),
    ...c,
    group: groups.get(c.k),
    text:
      " " + clean([c.title, c.words, c.id, c.slug, c.style].join(" ")) + " ",
  }));
}
export function match(cards, p, saved) {
  const query = clean(p.q),
    phrase = " " + query + " ",
    words = query
      .split(" ")
      .filter(
        (w) => w && !(query.includes(" ") && ["of", "the", "in"].includes(w)),
      )
      .map(forms);
  const exactTopic = query && cards.some((c) => c.group.subject === query);
  const broad = new Map();
  const found = (text, variants) =>
    variants.some((w) => text.includes(" " + w + (w.length <= 3 ? " " : "")));
  // A commodity or crop in a mixed table's keywords should only select
  // rows about that item. Keep table-wide searches such as Canada intact.
  const specific = new Map();
  if (words.length)
    for (const c of cards) {
      if (
        ![
          "pantry",
          "sown",
          "nsbirth",
          "grocer",
          "petlicences",
          "fees",
        ].includes(c.k)
      )
        continue;
      if (!specific.has(c.k)) specific.set(c.k, new Set());
      for (const v of words) if (found(c.text, v)) specific.get(c.k).add(v);
    }
  return cards.filter((c) => {
    if (
      (p.stream && p.sources !== "all" && !c.group.publicSource) ||
      (p.via &&
        (p.via === "tools" ? !c.group.origin : c.group.origin?.id !== p.via)) ||
      (p.group && c.k !== p.group) ||
      (p.topic && c.group.topic !== p.topic) ||
      (p.guess && !c.game) ||
      (p.period &&
        (p.period === "century"
          ? Number(c.end.slice(0, 4)) - Number(c.start.slice(0, 4)) < 100
          : c.group.rate !== p.period)) ||
      (p.shelf === "recent" && !c.recent) ||
      (p.shelf === "interactive" && !c.interactive) ||
      (p.shelf === "world" && !c.world) ||
      (p.shelf === "saved"
        ? !saved.has(c.slug)
        : p.shelf === "stories" && !c.featured)
    )
      return false;
    // Keep old chart collection bookmarks useful after the move to agency files.
    if (["fred", "federal reserve economic data", "economic history"].includes(query))
      return c.group.searchText.includes(" economic history ");
    if (exactTopic) return c.group.subject === query;
    if (c.seriesText && words.some(variants =>
      variants.some(w => c.group.seriesTerms.has(w)) &&
      !variants.some(w => c.seriesText.includes(" " + w + " "))
    )) return false;
    if (!broad.has(c.k)) {
      const tools = c.group.tools
        .filter((t) => phrase.includes(" " + t + " "))
        .join(" ");
      const terms = c.group.searchText + tools + " ";
      broad.set(
        c.k,
        words.filter((v) => specific.get(c.k)?.has(v) || !found(terms, v)),
      );
    }
    return broad.get(c.k).every((v) => found(c.text, v));
  });
}

// Prefer the editor's connection, then the same place in a different collection.
// Only join common identifiers within known families, never arbitrary row numbers.
export function neighbour(c, cards) {
  const pick = c.next && cards.find((x) => x.slug === c.next);
  if (pick) return pick;
  const world = [
    "phones",
    "mobile",
    "broadband",
    "internet",
    "air",
    "rail",
    "renew",
    "forest",
    "lifecsv",
    "fertility",
    "visitors",
  ];
  const family = [
    world,
    ["tpl", "cards", "loans"],
    ["webeditions", "webcookies", "webdomains"],
    ["ustemp", "usrain"],
  ].find((f) => f.includes(c.k));
  if (family) {
    const peer = cards.find(
      (x) => x.k !== c.k && family.includes(x.k) && x.id === c.id,
    );
    if (peer) return peer;
  }
  return (
    cards.find((x) => x.featured && x.k === c.k && x.slug !== c.slug) ||
    cards.find(
      (x) => x.featured && x.group.topic === c.group.topic && x.slug !== c.slug,
    )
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
  rate === "decade" ? t.slice(0, 4) + "s" :
  rate === "year"
    ? t.slice(0, 4)
    : rate === "quarter"
      ? t.slice(0, 4) + " Q" + (1 + Math.floor((Number(t.slice(5, 7)) - 1) / 3))
      : t.includes("T")
        ? t.slice(0, 16).replace("T", " ") + " UTC"
        : t;

// These are interactive exhibits outside the wall's chart catalogue. Keep
// them out of counts, guesses and the shuffle, even when a search finds both.
const exhibits = [
  ["new-charts/eclipse", "A shadow on the grid · Ontario’s solar eclipse", "power Ontario April 8 2024 electricity demand grid solar eclipse Niagara Falls megawatts hourly Monday IESO"],
  ["revisions", "Compare saved editions", "what changed revisions honey harvest"],
  ["life-in-minutes", "Life in Minutes · weekday and weekend clocks", "two clocks time use sleep asleep"],
  ["rail-freight", "Rail freight by month", "train railway seasons wheat cargo"],
  ["deep-climate", "Deep Climate · 800,000 years of Antarctic ice cores", "icecore icecores Antarctica CO₂ carbon dioxide Mauna Loa 800000 years"],
  ["waste", "Waste Ledger · disposal and diversion", "garbage recycling plastic plastics"],
  ["building-energy", "Energy use in Ontario buildings", "library libraries properties"],
  ["minerals", "Canadian metals · production and trade", "minerals copper iron aluminum nickel"],
  ["emissions", "Canada’s greenhouse gas emissions", "Canada sectors GHG emissions"],
  ["debt-service", "Household debt payments", "debt service mortgage interest"],
  ["measurement", "Measurement Canada inspections", "inspected devices scales meters"],
];

export function findExhibits(query) {
  const words = clean(query).split(" ").filter((w) => w && !["of", "the", "in"].includes(w));
  if (!words.some((w) => w.length >= 3)) return [];
  return exhibits.filter(([path, label, terms]) => {
    const tokens = clean([path, label, terms].join(" ")).split(" ").flatMap(forms);
    return words.every((w) => forms(w).some((v) => tokens.includes(v)));
  }).map(([path, label]) => ({ url: "./" + path + "/", label }));
}
