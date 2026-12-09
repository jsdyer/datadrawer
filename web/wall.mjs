import { $, el, link, get, fmt, stamp } from "./shared.mjs";
import { prepare, match, mix, dateText, neighbour } from "./mix.mjs";
import { destinations } from "./tools.mjs";
import { puzzle } from "./guess.mjs";
import { poster } from "./poster.mjs";

const storage = "coolcode:datadrawer:prints",
  grid = $("prints"),
  batch = 8;
let saved = new Set(),
  cards = [],
  rounds = [],
  order = [],
  shown = 0,
  p = {},
  seed,
  offset = 0,
  observer;
try {
  const value = JSON.parse(localStorage.getItem(storage));
  if (Array.isArray(value)) saved = new Set(value);
} catch {}
const button = (label, action) => {
  const b = el("button", label);
  b.type = "button";
  b.onclick = action;
  return b;
};
const random = () => crypto.getRandomValues(new Uint32Array(1))[0];
const target = (slug, guess = false) =>
  "?" + new URLSearchParams({ card: slug, ...(guess ? { guess: "1" } : {}) });
const source = (group) => link(group.publisher, group.url);
function buildCard(host, c, d) {
  const g = c.group,
    heading = el("div", null, "ink headInk"),
    title = el("h2"),
    label = el("div", d.label, "unit");
  const sub = el("div", null, "caption");
  sub.append(
    link(c.featured ? g.topic : g.name, "?group=" + encodeURIComponent(c.k)),
    el("span", d.range),
  );
  title.append(link(c.title, target(c.slug)));
  heading.append(sub, title, label);
  const plot = el("div", null, "picture"),
    img = el("img"),
    marker = el("span", null, "marker");
  img.width = 540;
  img.height = 260;
  img.alt = "Chart for " + d.range + ". Use the slider or open the list below for individual values.";
  img.src = c.featured
    ? "./feed/" + c.slug + ".svg"
    : "data:image/svg+xml;charset=utf-8," + encodeURIComponent(d.svg);
  marker.setAttribute("aria-hidden", "true");
  plot.append(img, marker);
  const body = el("div", null, "ink lower"),
    read = el("output"),
    slider = el("input");
  slider.type = "range";
  slider.min = 0;
  slider.max = d.points.length - 1;
  slider.step = 1;
  slider.setAttribute("aria-label", "Inspect dates for " + c.title);
  slider.title = "Drag, use the arrow keys or point at the chart";
  read.className = "readout";
  function describe(row) {
    const [t, ...vs] = row;
    const suffix = !c.featured && !d.legend.length && d.unit ? " " + d.unit : "";
    return (
      dateText(t, g.rate) +
      "   ·   " +
      vs
        .map(
          (v, j) =>
            (d.legend[j] ? d.legend[j] + "  " : "") +
            (v == null
              ? "No reading"
              : c.slug === "groundhog"
                ? v
                  ? "Shadow"
                  : "No shadow"
                : fmt(v) + suffix),
        )
        .join("    /    ")
    );
  }
  const paths = el("div", null, "related"),
    original = link("Full chart & data →", d.record);
  const fixed = rounds.find((r) => r.k === c.k && r.id === c.id);
  const matchLink = fixed
    ? link(
        "Play Guess the ending",
        "./yearbook/?play=" + encodeURIComponent(fixed.slug) + "#guess",
      )
    : c.game
      ? link("Guess the ending", target(c.slug, true))
      : null;
  const related = link(
    "More in " + g.name,
    "?group=" + encodeURIComponent(c.k),
  );
  const numbers = d.numbers && el("details");
  function courseReading(t, count, note) {
    const action = c.id === "added" ? "added" : c.id === "missing" ? "missing" : "listed";
    return note.replace(/^([0-9]{4}–[0-9]{2})\. /, "$1 · " + fmt(count) + " " + action + ". ");
  }
  let selected = -1;
  function inspect(i) {
    if (i === selected) return;
    selected = i;
    slider.value = i;
    const row = d.points[i],
      t = row[0],
      s = describe(row);
    read.textContent = s;
    slider.setAttribute("aria-valuetext", s);
    marker.style.left = d.pos[i][0] / 5.4 + "%";
    marker.style.top = d.pos[i][1] / 2.6 + "%";
    paths.replaceChildren(original);
    const doc = d.documents?.[t];
    if (doc) {
      paths.append(link("Source for " + dateText(t, g.rate), doc[0]));
      read.textContent = c.k === "courses"
        ? courseReading(t, row[1], doc[1])
        : s + (doc[1] ? " · " + doc[1] : "");
      slider.setAttribute("aria-valuetext", read.textContent);
    }
    if (numbers) {
      const codes = d.numbers[t];
      const year = t.slice(0,4);
      numbers.replaceChildren(
        el("summary", "Which " + codes.length + " numbers were listed in " + year + "?"),
        el("p", "Look under Computer Science (CPSC) in the linked calendar. Each of these numbers counts once."),
        el("p", codes.join(", ")),
      );
    }
    if (matchLink) paths.append(matchLink);
    if (["phones", "mobile", "broadband"].includes(c.k))
      paths.append(
        link(
          "Compare phone services",
          "./yearbook/?place=" +
            encodeURIComponent(c.id) +
            "&at=" +
            t.slice(0, 4) +
            "#phones",
        ),
      );
    const tools = destinations(c.k, c.id, d.other || "", t);
    for (const x of tools.slice(0, 2)) {
      const a = link(x.title, x.path);
      a.title = x.description;
      paths.append(a);
    }
    const one = link(
      "Inspect " + dateText(t, g.rate) + " in the archive",
      "?" +
        new URLSearchParams({ drawer: c.k, id: c.id, from: t, to: t }) +
        "#explore",
    );
    further.replaceChildren(one, related);
    if (["ustemp","usrain"].includes(c.k))
      further.append(link("NOAA dataset on Data.gov", "https://catalog.data.gov/dataset/noaa-monthly-u-s-climate-divisional-database-nclimdiv"));
    for (const x of tools.slice(2)) further.append(link(x.title, x.path));
    permalink.href = target(c.slug) + "&at=" + encodeURIComponent(t);
  }
  slider.oninput = () => inspect(+slider.value);
  function point(e) {
    const box = img.getBoundingClientRect(),
      x = ((e.clientX - box.left) * 540) / box.width,
      y = ((e.clientY - box.top) * 260) / box.height;
    let nearest = 0,
      min = Infinity;
    d.pos.forEach(([px, py], i) => {
      const dist =
        (px - x) ** 2 +
        (["tiles", "calendar"].includes(c.style) ? (py - y) ** 2 : 0);
      if (dist < min) {
        min = dist;
        nearest = i;
      }
    });
    inspect(nearest);
  }
  plot.onpointermove = (e) => {
    if (e.pointerType === "mouse") point(e);
  };
  plot.onclick = point;
  const detail = el("details"),
    summary = el("summary", "Source, context & more links"),
    further = el("div", null, "related");
  const credit = el("small");
  credit.textContent = (g.credit !== g.publisher ? g.credit + " · " : "") + "Checked " + stamp(g.checked);
  detail.append(summary, el("p", g.notes), credit, further);
  const table = el("details");
  table.append(
    el("summary", "Read all " + d.points.length.toLocaleString() + " values"),
  );
  table.ontoggle = () => {
    if (table.open && table.children.length === 1) {
      const list = el("ol");
      for (const r of d.points) {
        const note = d.documents?.[r[0]]?.[1];
        list.append(el("li", c.k === "courses" && note ? courseReading(r[0], r[1], note) : describe(r)));
      }
      table.append(list);
    }
  };
  const pub = el("small", null, "byline");
  pub.append(source(g), " · ", g.url === g.licence ? g.terms : link(g.terms, g.licence));
  const actions = el("div", null, "actions"),
    permalink = link("Chart link", target(c.slug)),
    msg = el("small");
  msg.setAttribute("role", "status");
  const save = button("", () => {
    if (saved.has(c.slug)) saved.delete(c.slug);
    else saved.add(c.slug);
    try {
      localStorage.setItem(storage, JSON.stringify([...saved]));
      msg.textContent = saved.has(c.slug)
        ? "In My saved charts on this browser."
        : "Removed from saved charts.";
    } catch {
      msg.textContent =
        "Storage is unavailable. Changes last only on this page.";
    }
    savedLabel();
    if (p.shelf === "saved") render();
  });
  function savedLabel() {
    save.textContent = saved.has(c.slug) ? "★ Saved" : "☆ Save";
    save.setAttribute("aria-pressed", String(saved.has(c.slug)));
  }
  savedLabel();
  const download = button("Save image", async () => {
    try {
      await poster(img, c, d);
      msg.textContent = "PNG prepared with the source and chart link.";
    } catch {
      msg.textContent =
        "Could not save this image. Use the chart link instead.";
    }
  });
  const copy = button("Copy link", async () => {
    try {
      await navigator.clipboard.writeText(permalink.href);
      msg.textContent = "Copied the chart and selected date.";
    } catch {
      msg.replaceChildren(
        "Copy this address  ",
        link(permalink.href, permalink.href),
      );
    }
  });
  if (c.game) actions.append(link("Draw the ending", "./play/?mode=draw&card="+encodeURIComponent(c.slug)));
  const twins=link("Find a similar shape","./play/?mode=shapes&card="+encodeURIComponent(c.slug));
  if(c.game) actions.append(twins);
  actions.append(save, download, copy, permalink);
  if (c.k === "courses") body.append(el("small", "Pick a school year to see what changed."));
  body.append(read, slider);
  if (numbers) body.append(numbers);
  if (d.note) body.append(el("p", d.note));
  body.append(el("p", d.fact, "fact"), paths, pub, actions, msg, detail, table);
  const next = neighbour(c, cards);
  if (next) {
    const follow = el("div", null, "follow");
    follow.append(
      el("span", "Next chart"),
      link(
        (next.featured ? "" : next.group.name + " · ") + next.title + " →",
        target(next.slug),
      ),
    );
    body.append(follow);
  }
  const requested = c.slug === p.card ? p.at : null;
  let i = d.points.findIndex((r) => r[0] === requested);
  if (i < 0)
    i = Math.max(
      0,
      d.points.findIndex((r) => r[0] === d.focus),
    );
  inspect(i);
  host.replaceChildren(heading, plot, body);
}
async function fill(node, c) {
  try {
    const d = await get("./feed/" + c.slug + ".json");
    if (!node.isConnected) return;
    if (p.guess) puzzle(node, c, d, (host) => buildCard(host, c, d));
    else buildCard(node, c, d);
  } catch (e) {
    node.replaceChildren(
      el("p", "This chart could not load."),
      button("Retry", () => fill(node, c)),
      link(
        "Open the archive",
        "?drawer=" +
          encodeURIComponent(c.k) +
          "&id=" +
          encodeURIComponent(c.id) +
          "#explore",
      ),
    );
    console.warn(e);
  }
}
function more(focus = false) {
  const first = shown;
  for (const c of order.slice(shown, shown + batch)) {
    const a = el("article", null, "printCard");
    a.dataset.slug = c.slug;
    a.append(el("p", "Loading chart…", "ink"));
    grid.append(a);
    shown++;
    fill(a, c);
  }
  $("loadMore").hidden = shown >= order.length;
  $("loadMore").textContent =
    "Show " + Math.min(batch, order.length - shown) + " more ↓";
  if (focus && grid.children[first]) {
    const n = grid.children[first];
    n.tabIndex = -1;
    n.focus();
    n.scrollIntoView({ block: "start" });
  }
  history.replaceState({ seed, shown, offset }, "");
}
function url() {
  const q = new URLSearchParams();
  for (const [key, v] of Object.entries(p)) if (v) q.set(key, v);
  if (offset) {
    q.set("seed", seed);
    q.set("skip", offset);
  }
  return location.pathname + (q.size ? "?" + q : "");
}
function render(restore = batch) {
  observer?.disconnect();
  const matched = match(cards, p, saved);
  const deck = mix(matched, seed);
  if (offset >= deck.length) offset = 0;
  order = deck.slice(offset).concat(deck.slice(0, offset));
  const pin = order.findIndex((c) => c.slug === p.card);
  if (pin > 0) order.unshift(...order.splice(pin, 1));
  grid.replaceChildren();
  shown = 0;
  const count = order.length.toLocaleString("en-CA"),
    collections = new Set(order.map((c) => c.k)).size;
  const group = order[0]?.group.name;
  $("tally").textContent =
    (p.card && pin < 0 ? "That chart is unavailable here. " : "") +
    count +
    (p.guess ? " mysteries" : order.length === 1 ? " chart" : " charts") +
    (p.group && group
      ? " · " + group
      : " · " +
        collections +
        (collections === 1 ? " collection" : " collections"));
  $("tally").append(
    el(
      "span",
      p.guess
        ? " · Guess before you reveal"
        : " · Point, tap or slide to read a date",
      "howTo",
    ),
  );
  $("extra").setAttribute(
    "aria-expanded",
    String(
      Boolean(p.period || p.shelf) ||
        $("extra").getAttribute("aria-expanded") === "true",
    ),
  );
  $("blind").setAttribute("aria-pressed", String(!!p.guess));
  $("blind").textContent = p.guess ? "✓ Guess first" : "Guess first";
  $("clearWall").hidden = !Object.values(p).some(Boolean);
  $("shuffle").disabled = order.length < 2;
  const archive =
    "?view=archive&search=" + encodeURIComponent(p.q || "") + "#find";
  $("archiveSearch").href = archive;
  if (!order.length) {
    const empty = el("div", null, "ink");
    empty.append(
      el(
        "h2",
        p.shelf === "saved"
          ? "No saved charts match yet"
          : "No charts match this combination",
      ),
      el(
        "p",
        p.guess
          ? "Guess first works with continuous histories of at least eight readings. Try turning it off or broadening the subject."
          : p.shelf === "saved"
            ? "Choose ☆ Save under a chart to keep it in this browser."
            : "Try a shorter search or open the full archive for single readings and other records.",
      ),
      link("Clear filters", "./"),
      " · ",
      link("Try the full archive", archive),
    );
    grid.append(empty);
  }
  do {
    more();
  } while (shown < Math.min(restore, order.length));
  // A few screens load naturally. Then let the reader reach the footer.
  if ("IntersectionObserver" in window) {
    observer = new IntersectionObserver(
      (entries) => {
        if (
          entries.some((e) => e.isIntersecting) &&
          shown < 24 &&
          shown < order.length
        )
          more();
      },
      { rootMargin: "450px" },
    );
    observer.observe($("loadMore"));
  }
}
function change(push = true) {
  history[push ? "pushState" : "replaceState"]({ seed, offset }, "", url());
  render();
}
function restore() {
  const q = new URLSearchParams(location.search);
  p = Object.fromEntries(
    ["q", "topic", "period", "shelf", "group", "card", "at", "guess"].map(
      (k) => [k, q.get(k) || ""],
    ),
  );
  for (const id of ["q", "topic", "period", "shelf"]) $(id).value = p[id];
  seed =
    history.state?.seed ??
    (q.has("seed") ? Number(q.get("seed")) >>> 0 : random());
  offset = Math.max(0, Math.trunc(Number(q.get("skip")) || 0));
  render(history.state?.shown || batch);
}
async function start() {
  const [index, quiz] = await Promise.all([
    get("./feed/index.json"),
    get("./endings.json").catch(() => []),
  ]);
  cards = prepare(index);
  rounds = quiz;
  for (const t of [...new Set(cards.map((c) => c.group.topic))].sort())
    $("topic").add(new Option(t, t));
  $("extra").onclick = () =>
    $("extra").setAttribute(
      "aria-expanded",
      String($("extra").getAttribute("aria-expanded") !== "true"),
    );
  $("wallFilters").hidden = false;
  $("wallFilters").onsubmit = (e) => e.preventDefault();
  $("loadMore").onclick = () => more(true);
  for (const id of ["q", "topic", "period", "shelf"])
    $(id).addEventListener(id === "q" ? "input" : "change", () => {
      p[id] = $(id).value;
      p.card = p.at = "";
      if (id === "topic" || id === "q") p.group = "";
      offset = 0;
      change(id !== "q");
    });
  $("blind").onclick = () => {
    p.guess = p.guess ? "" : "1";
    p.card = p.at = "";
    offset = 0;
    change();
  };
  $("shuffle").onclick = () => {
    const first = order[0].slug;
    p.card = p.at = "";
    offset =
      (offset + Math.min(shown, Math.max(1, order.length - 1))) % order.length;
    if (!offset) seed = random();
    if (mix(match(cards, p, saved), seed)[offset]?.slug === first)
      offset = (offset + 1) % order.length;
    change();
  };
  window.addEventListener("popstate", restore);
  restore();
  document.documentElement.classList.remove("conceal");
}
start().catch(() => {
  $("tally").textContent =
    "The interactive charts could not load. Try reloading or open the full archive.";
  document.documentElement.classList.remove("conceal");
});
