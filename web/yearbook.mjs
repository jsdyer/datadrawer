import { $, el, link, get, fmt } from "./shared.mjs";
import { pairs, scale, record } from "./year-model.mjs";
const p = new URLSearchParams(location.search),
  cache = new Map(),
  controls = ["first", "last", "words", "group", "gaps"];
let serial = 0,
  shown = 12,
  results = [],
  years = [],
  meta = {},
  available = [],
  rounds = {};
function load(y) {
  if (!available.includes(y)) return Promise.resolve({});
  if (!cache.has(y))
    cache.set(
      y,
      get("../data/years/" + y + ".json").catch((e) => {
        cache.delete(y);
        throw e;
      }),
    );
  return cache.get(y);
}
const pretty = (v) =>
  v !== 0 && Math.abs(v) < 0.001
    ? v.toPrecision(4)
    : v.toLocaleString("en-CA", { maximumFractionDigits: 6 });
function card(r) {
  const d = meta[r.k],
    a = el("article"),
    s = scale(r.values),
    h = el("h2");
  h.append(link(r.name, record(r, years)));
  a.append(el("small", d.name), h, el("span", r.unit));
  for (const [i, y] of years.entries()) {
    const v = r.values[i],
      row = el("div", null, "yb-value");
    row.append(
      el("span", y),
      el("strong", v == null ? "No reading" : pretty(v)),
    );
    a.append(row);
    if (v == null) continue;
    const track = el("div", null, "yb-track"),
      bar = el("i", null, i ? "later" : ""),
      zero = el("b"),
      b = s.bar(v);
    track.setAttribute("aria-hidden", "true");
    zero.style.left = s.zero + "%";
    bar.style.left = b.left + "%";
    bar.style.width = b.width + "%";
    track.append(bar, zero);
    a.append(track);
  }
  const [x, y] = r.values;
  if (x != null && y != null && years[0] !== years[1]) {
    const diff = y - x,
      points = r.unit.includes("%") || /percent(age)?$/i.test(r.unit);
    a.append(
      el(
        "strong",
        diff === 0
          ? "Same value"
          : (diff > 0 ? "+" : "−") +
              pretty(Math.abs(diff)) +
              " " +
              (points ? "percentage points" : r.unit),
      ),
    );
  }
  if (r.labels[0] !== r.name)
    a.append(el("small", "First label in this comparison · " + r.labels[0]));
  const links = el("div", null, "yb-links");
  links.append(
    link("Open full chart", record(r, years)),
    " · ",
    link(d.publisher, d.url),
    " · ",
    link(d.terms, d.licence),
  );
  if (["mobile", "phones", "broadband"].includes(r.k))
    links.append(
      " · ",
      link(
        "Compare all three services",
        "?" + new URLSearchParams({ place: r.id, at: years[1] }) + "#phones",
      ),
    );
  const game = rounds[JSON.stringify([r.k, r.id])];
  if (game)
    links.append(
      " · ",
      link(
        "Try the question",
        "?" + new URLSearchParams({ play: game }) + "#guess",
      ),
    );
  a.append(links);
  return a;
}
function append() {
  const container = $("pairs");
  container.append(
    ...results.slice(container.children.length, shown).map(card),
  );
  $("morePairs").hidden = shown >= results.length;
}
async function update() {
  const ticket = ++serial;
  years = [$("first").value, $("last").value];
  $("pairs").replaceChildren();
  $("morePairs").hidden = true;
  if (
    years.some(
      (y) => !/^\d{4}$/.test(y) || y < available[0] || y > available.at(-1),
    )
  ) {
    $("summary").textContent =
      "Choose two whole years from " +
      available[0] +
      " to " +
      available.at(-1) +
      ".";
    $("permalink").removeAttribute("href");
    return;
  }
  const u = new URL(location.href);
  for (const id of controls) {
    const value =
      id === "gaps" ? ($("gaps").checked ? "1" : "") : $(id).value.trim();
    if (value) u.searchParams.set(id, value);
    else u.searchParams.delete(id);
  }
  history.replaceState(null, "", u);
  u.hash = "main";
  $("permalink").href = u.href;
  $("summary").textContent = "Finding readings…";
  try {
    const [a, b] = await Promise.all(years.map(load));
    if (ticket !== serial) return;
    results = pairs(a, b, meta, {
      words: $("words").value,
      group: $("group").value,
      gaps: $("gaps").checked,
    });
    shown = 12;
    append();
    const n = new Set(results.map((r) => r.k)).size;
    $("summary").textContent = results.length
      ? fmt(results.length) +
        " matching records across " +
        n +
        " collection" +
        (n === 1 ? "" : "s") +
        " · " +
        years.join(" and ") +
        "."
      : "No matching readings. Try different years, clear the search or include records with just one year.";
  } catch {
    if (ticket === serial)
      $("summary").textContent =
        "These records could not load. Change a year to retry.";
  }
}
async function start() {
  const [dates, status, games] = await Promise.all([
    get("../data/years/index.json"),
    get("../data/status.json"),
    get("../endings.json").catch(() => []),
  ]);
  available = dates;
  rounds = Object.fromEntries(
    games.map((r) => [JSON.stringify([r.k, r.id]), r.slug]),
  );
  const priority = [
    "lakeice",
    "phones",
    "internet",
    "bcmun",
    "maple",
    "air",
    "broadband",
    "sun",
  ];
  const rank = (k) => (priority.includes(k) ? priority.indexOf(k) : 99);
  meta = Object.fromEntries(
    Object.entries(status.drawers)
      .filter(([, d]) => d.period === "year" && !d.categorical && d.periods)
      .sort(
        ([a, x], [b, y]) => rank(a) - rank(b) || x.name.localeCompare(y.name),
      ),
  );
  for (const [k, d] of Object.entries(meta))
    $("group").add(new Option(d.name, k));
  for (const id of ["first", "last"]) {
    $(id).min = dates[0];
    $(id).max = dates.at(-1);
    if (p.has(id)) $(id).value = p.get(id);
  }
  $("group").value = p.get("group") in meta ? p.get("group") : "";
  $("words").value = p.get("words") || "";
  $("gaps").checked = p.get("gaps") === "1";
  $("coverage").textContent =
    Object.keys(meta).length +
    " annual collections · " +
    dates[0] +
    "–" +
    dates.at(-1) +
    " including calculated eclipses. Coverage varies. Search words and years appear in the address. No account or saved profile.";
  for (const id of controls) $(id).oninput = update;
  function choose(a, b) {
    $("first").value = a;
    $("last").value = b;
    $("words").value = "";
    $("group").value = "";
    $("gaps").checked = false;
    update();
  }
  document
    .querySelectorAll("[data-years]")
    .forEach((b) => (b.onclick = () => choose(...b.dataset.years.split(" "))));
  $("shuffle").onclick = () => {
    const pool = dates.filter(
        (y) => +y >= 1973 && +y <= new Date().getFullYear(),
      ),
      i = Math.floor(Math.random() * (pool.length - 1));
    choose(
      pool[i],
      pool[i + 1 + Math.floor(Math.random() * (pool.length - i - 1))],
    );
  };
  $("morePairs").onclick = () => {
    shown += 12;
    append();
  };
  await update();
}

// Year cards and the game arrive separately above shared fragments. Keep the
// chosen panel in view while they settle, until the visitor takes control.
function followOpeningLink() {
  const hash = location.hash;
  if (!["#guess", "#phones"].includes(hash)) return;
  const target = $(hash.slice(1)),
    events = [
      "pointerdown",
      "wheel",
      "touchstart",
      "keydown",
      "hashchange",
      "pagehide",
    ];
  const observer = new ResizeObserver(() => {
    if (location.hash !== hash) return stop();
    target.scrollIntoView({ block: "start", behavior: "instant" });
  });
  function stop() {
    observer.disconnect();
    for (const event of events) window.removeEventListener(event, stop, true);
  }
  for (const event of events)
    window.addEventListener(event, stop, { capture: true, passive: true });
  observer.observe($("main"));
}
followOpeningLink();
start().catch(() => {
  $("summary").textContent =
    "The year index could not load. Reload to try again.";
});
