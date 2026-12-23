import { receiptLink } from "./cpi-receipt.mjs";
import { exhibits as exhibitLinks } from "./routes.mjs";
import { $, el, link, get, fmt, stamp, download as saveCSV } from "./shared.mjs";
import { prepare, match, findExhibits, mix, dateText, neighbour } from "./mix.mjs";
import { destinations, glowPlace, retailSearch } from "./tools.mjs";
import { puzzle } from "./guess.mjs";
import { poster } from "./poster.mjs";

import { explore, landmarks, difference, previousYear } from "./stream.mjs";
import { mountStream } from "./scroll.mjs";
import { profileView } from "./profiles.mjs";
import { evidence } from "./trace.mjs";
import { totals } from "./nz-decades.mjs";
import { readCard, chartCSV } from "./wall-data.mjs";
import { comparePanel } from "./world.mjs";

import { attachFocus } from "./focus.mjs";
import { listRow, setupExplorer, setupMenu } from "./explorer.mjs";

let stopStream, loading, searchTimer, explorer;
const fields = ["q", "topic", "period", "shelf"];
const dateKey = "coolcode:datadrawer:bookmarks";
let bookmarks = new Map();
try {
  bookmarks = new Map(JSON.parse(localStorage.getItem(dateKey)));
} catch {}
function savedCount() {
  const n = saved.size;
  $("savedCount").textContent = n ? "Saved (" + n + ")" : "Saved";
  $("savedWall").setAttribute("aria-label", n ? n + " saved charts" : "Saved charts");
}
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
function caption(c, d, stream) {
  const g = c.group;
  const href = stream
    ? "?" +
      new URLSearchParams({
        stream: "1",
        topic: g.topic,
        ...(p.shelf === "world" ? { shelf: "world" } : {}),
        ...(p.via ? { via: p.via } : {}),
        ...(p.sources ? { sources: p.sources } : {}),
      })
    : "?group=" + encodeURIComponent(c.k);
  const sub = el("div", null, "caption");
  sub.append(
    link(stream || c.featured ? g.topic : g.name, href),
    el("span", d.range),
  );
  return sub;
}
function buildCard(host, c, d, options = {}) {
  const stream = !!options.next,
    proof = evidence(c, d),
    jumps = el("div", null, "jumps");
  const index = Number(host.dataset.index);
  const g = c.group,
    heading = el("div", null, "ink headInk"),
    title = el("h2"),
    label = el("div", d.label, "unit");
  const sub = caption(c, d, stream);
  if (stream && !c.featured) label.textContent = g.name + " · " + d.label;
  const cardURL = stream
    ? target(c.slug) +
      "&stream=1" +
      (p.shelf === "world" ? "&shelf=world" : "") +
      (p.via ? "&via=" + encodeURIComponent(p.via) : "") +
      (p.sources === "all" ? "&sources=all" : "")
    : target(c.slug);
  title.append(link(c.title, cardURL));
  heading.append(sub, title, label);
  const nz = c.k === "nzdecades";
  if (nz) {
    const choose = el("div", null, "related");
    choose.append(link(c.id === "images" ? "Switch to Newspapers" : "Switch to Images", target(c.next)));
    heading.append(choose);
  }
  const plot = el("div", null, "picture"),
    img = el("img"),
    marker = el("span", null, "marker");
  img.width = 540;
  img.height = 260;
  img.alt =
    "Chart for " +
    d.range +
    ". Use the slider or open the list below for individual values.";
  img.src = d.svg
    ? "data:image/svg+xml;charset=utf-8," + encodeURIComponent(d.svg)
    : "./feed/" + c.slug + ".svg";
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
    const suffix =
      d.comparison && d.unit?.startsWith("%") ? "%" :
      (!c.featured || g.origin || d.profiles) && !d.legend.length && d.unit
        ? c.k === "grocer"
          ? "¢ per " + d.unit.split(" per ")[1]
          : c.k === "radar"
            ? "% of valid pixels"
            : " " + d.unit
        : "";
    let period = dateText(t, g.rate);
    if (["parkcounts", "fees"].includes(c.k)) {
      const year = +t.slice(0, 4);
      period +=
        "–" +
        String(year + 1).slice(-2) +
        (c.k === "parkcounts" ? " · April to March" : " · academic year");
      if (g.preliminary?.includes(t)) period += " · preliminary";
    }
    if (c.k === "petlicences" && +t.slice(0, 4) >= new Date().getUTCFullYear())
      period += " · year in progress";
    function flagText(key) {
      const flag = d.comparison?.flags?.[t]?.[key] ||
        (d.comparison?.provisional?.[t]?.includes(key) ? "provisional" : "");
      return flag ? " (" + flag + ")" : "";
    }
    return (
      period +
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
                : c.k === "usfood"
                  ? "US$" + v.toFixed(3) + "/lb"
                  : fmt(v) + suffix + flagText(j ? d.other : c.id)),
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
    const action =
      c.id === "added" ? "added" : c.id === "missing" ? "missing" : "listed";
    return note.replace(
      /^([0-9]{4}–[0-9]{2})\. /,
      "$1 · " + fmt(count) + " " + action + ". ",
    );
  }
  const flag = el("span", null, "marker pinned"),
    comparison = el("div", null, "difference");
  const pin = button("Pin date", () => {
    baseline = baseline === null ? selected : null;
    compare();
  });
  // The chart stays here. Optional views in The Feed follow the same date.
  const relatedLinks = el("div", null, "related chartLinks");
  const nextTool = el("div");
  const visual =
    g.publicSource &&
    {
      radar: "Satellite images",
      glow: glowPlace(c.id) && "Night maps",
      petlicences: "Name rankings",
      grocer: "Grocery receipt",
    }[c.k];
  let selected = -1,
    baseline = null;
  const comparable = c.slug !== "groundhog" && !d.other && d.points.length > 1;
  const explicit = c.slug === p.card && (p.at || p.pin);
  const bookmark = !explicit && !options.date && !p.guess && p.shelf === "saved" &&
    saved.has(c.slug) && bookmarks.get(c.slug);
  const seasonal = comparable && g.rate === "month" && !stream;
  const yearAgo = button("Compare with last year", () => {
    const i = previousYear(d.points, selected);
    if (i < 0) return;
    baseline = i;
    compare();
    pin.focus({ preventScroll: true });
  });
  function compare() {
    if (!comparable) return;
    const at = d.points[selected][0];
    const open = nextTool.querySelector("[data-receipt]");
    if (open) {
      const url = new URL(open.href);
      if (baseline === null) url.searchParams.delete("pin");
      else url.searchParams.set("pin", d.points[baseline][0]);
      open.href = url.href;
    }
    const query = "&at=" + encodeURIComponent(at) +
      (baseline === null ? "" : "&pin=" + encodeURIComponent(d.points[baseline][0]));
    permalink.href = cardURL + query;
    title.firstChild.href = permalink.href;
    savedLabel();
    flag.hidden = baseline === null || baseline === selected;
    pin.textContent = baseline === null ? "Pin date" : "Unpin";
    pin.setAttribute("aria-pressed", String(baseline !== null));
    if (seasonal) {
      const i = previousYear(d.points, selected);
      yearAgo.hidden = baseline !== null;
      yearAgo.disabled = i < 0;
      yearAgo.textContent = i < 0
        ? "No matching month a year earlier"
        : "Compare with " + new Date(d.points[i][0] + "-01T00:00:00Z")
          .toLocaleDateString("en-CA", {month:"long", year:"numeric", timeZone:"UTC"});
    }
    comparison.replaceChildren();
    if (baseline === null) return;
    const [t, base] = d.points[baseline],
      [u, value] = d.points[selected];
    flag.style.left = d.pos[baseline][0] / 5.4 + "%";
    flag.style.top = d.pos[baseline][1] / 2.6 + "%";
    comparison.append(
      link(
        "Pinned " + dateText(t, g.rate) + " · " + fmt(base),
        cardURL + "&at=" + encodeURIComponent(t),
      ),
    );
    if (baseline === selected)
      comparison.append(" · Pick another date to compare.");
    else {
      comparison.append(
        " · " + dateText(u, g.rate) + " " + difference(base, value, d.unit),
      );
    }
  }
  function inspect(i) {
    if (i === selected) return;
    selected = i;
    proof.update(i);
    pair?.update(d.points[i][0]);
    profile?.update(i);

    options.select?.(d.points[i][0]);
    for (const b of body.querySelectorAll(".jumps [data-point], .tourDates [data-point]"))
      b.setAttribute("aria-pressed", String(+b.dataset.point === i));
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
      if (doc[2]) {
        paths.append(link("First flowering dates", doc[2]), link("Full bloom dates", doc[0]));
      } else {
        paths.append(link("Source for " + dateText(t, g.rate), doc[0]));
      }
      read.textContent =
        c.k === "courses"
          ? courseReading(t, row[1], doc[1])
          : c.k === "usdebt" ? doc[1] : s + (doc[1] ? " · " + doc[1] : "");
      slider.setAttribute("aria-valuetext", read.textContent);
    }
    if (numbers) {
      const codes = d.numbers[t];
      const year = t.slice(0, 4);
      numbers.replaceChildren(
        el(
          "summary",
          "Which " + codes.length + " numbers were listed in " + year + "?",
        ),
        el(
          "p",
          "Look under Computer Science (CPSC) in the linked calendar. Each of these numbers counts once.",
        ),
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
    relatedLinks.replaceChildren();
    nextTool.replaceChildren();
    const [vector, captured] = d.receipts?.[t] || [];
    const receipt = receiptLink(c.k, c.id, t, vector, captured, {card:c.slug});
    if (receipt) {
      const open = link(...receipt);
      open.className = "handoff";
      open.dataset.receipt = "";
      nextTool.append(open);
    }
    for (const [label, path] of exhibitLinks(c.k, c.id, t))
      nextTool.append(link(nz ? "Compare saved counts" : label, path));
    if (visual || d.explore) {
      const params = new URLSearchParams({ item: "chart-" + c.slug, at: t });
      relatedLinks.append(
        link((visual || "Open") + " in The Feed →", "/feed/?" + params),
      );
    }
    for (const x of destinations(c.k, c.id, d.other || "", t)) {
      const a = link((x.supplies ? "Records via " : "") + x.title, x.path);
      a.title = x.description;
      if (!stream && x.handoff) {
        a.textContent = x.handoff;
        a.className = "handoff";
        nextTool.append(a);
      } else relatedLinks.append(a);
    }
    const one = link(
      "Inspect " + dateText(t, g.rate) + " in the archive",
      "?" +
        new URLSearchParams({
          drawer: c.k,
          id: c.id,
          ...(d.other ? { compare: d.other } : {}),
          from: t,
          to: t,
        }) +
        "#explore",
    );
    further.replaceChildren(one, related);
    if (["ustemp", "usrain"].includes(c.k))
      further.append(
        link(
          "NOAA dataset on Data.gov",
          "https://catalog.data.gov/dataset/noaa-monthly-u-s-climate-divisional-database-nclimdiv",
        ),
      );
    permalink.href = cardURL + "&at=" + encodeURIComponent(t);
    if (stream) title.firstChild.href = permalink.href;
    compare();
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
  credit.textContent =
    (g.credit !== g.publisher ? g.credit + " · " : "") +
    "Checked " +
    stamp(g.checked);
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
        list.append(
          el(
            "li",
            c.k === "courses" && note
              ? courseReading(r[0], r[1], note)
              : describe(r),
          ),
        );
      }
      table.append(list);
    }
  };
  const pub = el("small", null, "byline");
  pub.append(
    source(g),
    " · ",
    g.url === g.licence ? g.terms : link(g.terms, g.licence),
  );
  // These publishers require an explicit citation beside the chart.
  if (["uslobbyreports", "routegrowth"].includes(c.k)) {
    pub.append(el("br"), g.credit);
  }
  const actions = el("div", null, "actions"),
    permalink = link("Chart link", target(c.slug)),
    msg = el("small");
  msg.setAttribute("role", "status");
  function persist(keep) {
    if (!keep) {
      saved.delete(c.slug);
      bookmarks.delete(c.slug);
    } else {
      saved.add(c.slug);
      if (comparable) bookmarks.set(c.slug, reading());
    }
    try {
      localStorage.setItem(dateKey, JSON.stringify([...bookmarks]));
      localStorage.setItem(storage, JSON.stringify([...saved]));
      msg.textContent = keep
        ? comparable ? "Chart and selected dates saved in this browser." : "Chart saved in this browser."
        : "Removed from saved charts.";
    } catch {
      msg.textContent =
        "Storage is unavailable. Changes last only on this page.";
    }
    savedLabel();
    savedCount();
    if (!keep && p.shelf === "saved") render();
  }
  const save = button("", () => persist(!saved.has(c.slug)));
  const update = button("Update saved dates", () => persist(true));
  const reading = () => ({
    at: d.points[selected]?.[0],
    pin: baseline === null ? "" : d.points[baseline][0],
  });
  function savedLabel() {
    const current = reading(), stored = bookmarks.get(c.slug);
    update.hidden = !comparable || !saved.has(c.slug) ||
      (current.at === stored?.at && current.pin === stored?.pin);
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
      msg.textContent = baseline === null
        ? "Copied the chart and selected date."
        : "Copied the chart with both dates.";
    } catch {
      msg.replaceChildren(
        "Copy this address  ",
        link(permalink.href, permalink.href),
      );
    }
  });
  if (c.game)
    actions.append(
      link(
        "Draw the ending",
        "./play/?mode=draw&card=" + encodeURIComponent(c.slug),
      ),
    );
  const twins = link(
    "Find a similar shape",
    "./play/?mode=shapes&card=" + encodeURIComponent(c.slug),
  );
  if (c.game) actions.append(twins);
  const exportValues = button("Download CSV", () => {
    saveCSV(c.slug + ".csv", chartCSV(c, d), "text/csv;charset=utf-8");
    msg.textContent = nz ? "CSV includes the counts and dates for this category."
      : "CSV includes all plotted periods, series IDs, units and sources.";
  });
  actions.append(save, update, exportValues, download, copy, permalink);
  if (c.k === "cfsplus") {
    const devices = link("All four device types (CSV)", "./data/cfsplus/figure-17.csv");
    devices.download = "computers-for-schools.csv";
    exportValues.after(devices);
  }
  if (nz) {
    const json = button("Download JSON", () => {
      saveCSV(c.slug + ".json", JSON.stringify(totals(c.id, d.points, g.checked), null, 2), "application/json");
      msg.textContent = "JSON includes the counts and dates for this category.";
    });
    exportValues.after(json);
  }
  if (c.k === "courses")
    body.append(el("small", "Pick a school year to see what changed."));
  body.append(read, slider);
  const pair = d.comparison && comparePanel(c, d);
  if (pair) body.append(pair.panel);
  const profile = profileView(c, d, inspect);
  if (profile) body.append(profile.panel);
  if (numbers) body.append(numbers);
  if (d.note) body.append(el("p", d.note));
  if (nz) pub.append(" · Checked " + stamp(g.checked));
  if (g.incomplete)
    pub.append(
      el("strong", " · Latest check incomplete. Showing earlier records."),
    );
  if (comparable) {
    const buttons = landmarks(d.points);
    for (const [name, i] of buttons) {
      const b = button(name, () => inspect(i));
      b.dataset.point = i;
      b.title = dateText(d.points[i][0], g.rate);
      jumps.append(b);
    }
    pin.title = "Keep this reading on the chart and compare another date";
    jumps.append(pin);
    plot.append(flag);
    comparison.setAttribute("role", "status");
    slider.after(jumps, comparison);
    if (seasonal) {
      yearAgo.className = "yearAgo";
      jumps.after(yearAgo);
    }
    const pinned = (p.card === c.slug && p.pin) || bookmark?.pin;
    if (pinned) {
      const index = d.points.findIndex(r => r[0] === pinned);
      if (index >= 0) baseline = index;
      else msg.textContent = "The pinned date is unavailable. No comparison was made.";
    }
  }
  if (c.tourDates?.length) {
    const dates = el("div", null, "tourDates");
    for (const key of c.tourDates) {
      const i = d.points.findIndex(([t]) => t === key);
      if (i < 0) continue;
      const label = g.rate === "month" ? new Date(key + "-01T00:00:00Z")
        .toLocaleDateString("en-CA", {month:"short", year:"numeric", timeZone:"UTC"}) : dateText(key, g.rate);
      const jump = button(label, () => inspect(i));
      jump.dataset.point = i;
      dates.append(jump);
    }
    if (dates.childElementCount) {
      dates.prepend(el("strong", "In this tour"));
      slider.after(dates);
    }
  }
  if (stream) {
    const creditLine = el("div", null, "creditLine");
    creditLine.append("Data from ", source(g));
    if (g.incomplete) creditLine.append(" · Latest check incomplete");
    const more = el("details", null, "moreWays");
    more.append(
      el("summary", "Chart details, links & downloads"),
      relatedLinks,
      paths,
      actions,
      pub,
      detail,
      table,
    );
    // Keep the common actions within reach even when the longer notes are folded.
    const fast = el("div", null, "fast");
    fast.append(
      save,
      copy,
      link("Full chart", d.record),
      button("Next ↓", () => options.next(index + 1)),
    );
    if (c.game)
      fast.insertBefore(link("Guess", target(c.slug, true)), fast.lastChild);
    body.insertBefore(el("p", d.fact, "fact"), read);
    heading.append(creditLine);
    if (["uslobbyreports", "routegrowth"].includes(c.k))
      heading.append(el("small", g.credit));
    proof.panel.append(
      el(
        "small",
        (g.origin ? "CoolCode export checked · " : "Last successful check · ") +
          stamp(g.checked),
      ),
      el("small", g.credit),
      link(g.terms, g.licence),
    );
    body.append(proof.panel, fast, msg, more);
    if (c.slug === "groundhog")
      proof.panel.querySelector("summary").textContent =
        "Check this observation";
  } else
    body.append(
      el("p", d.fact, "fact"),
      pub,
      proof.panel,
      nextTool,
      paths,
      actions,
      msg,
      detail,
      table,
    );
  const next = !stream && neighbour(c, cards);
  if (next) {
    const follow = el("div", null, "follow");
    follow.append(
      el("span", "Related chart"),
      link(
        (next.featured ? "" : next.group.name + " · ") + next.title + " →",
        target(next.slug),
      ),
    );
    body.append(follow);
    body.append(
      link("Keep scrolling through different subjects →", "?stream=1"),
    );
  }
  const requested = options.date || (c.slug === p.card && p.at) || bookmark?.at;
  let i = d.points.findIndex((r) => r[0] === requested);
  if (requested && i < 0) {
    baseline = null;
    msg.textContent = "The requested date is unavailable. Showing the chart’s highlighted date.";
  }
  if (i < 0)
    i = Math.max(
      0,
      d.points.findIndex((r) => r[0] === d.focus),
    );
  inspect(i);
  if (!stream) detail.append(relatedLinks);
  host.replaceChildren(heading, plot, body);
}
async function fill(node, c, options = {}) {
  try {
    const d = await readCard(c, options.signal);
    if (!node.isConnected || options.signal?.aborted) return;
    if (d.exhibit) {
      const { exhibit } = await import("./exhibits.mjs");
      const head = el("div", null, "ink headInk"),
        h = el("h2"),
        body = el("div", null, "ink"),
        open = link("Link to this view", target(c.slug)),
        feed = link("Open in The Feed", "/feed/?item=chart-" + c.slug),
        scroll = link("Keep scrolling →", "?stream=1&card=" + c.slug +
          (c.group.publicSource ? "" : "&sources=all"));
      h.append(link(c.title, target(c.slug)));
      head.append(caption(c, d, !!options.next), h, el("div", c.group.name, "unit"));
      const save = button(saved.has(c.slug) ? "★ Saved" : "☆ Save", () => {
        if (saved.has(c.slug)) saved.delete(c.slug);
        else saved.add(c.slug);
        try {
          localStorage.setItem(storage, JSON.stringify([...saved]));
        } catch {
          save.title = "Saved only until you leave this page";
        }
        save.textContent = saved.has(c.slug) ? "★ Saved" : "☆ Save";
        savedCount();
        if (p.shelf === "saved") render();
      });
      await exhibit(
        body,
        d,
        c.group,
        options.signal,
        options.date || (p.card === c.slug ? p.at : ""),
        (value) => {
          open.href = target(c.slug) + "&at=" + encodeURIComponent(value);
          feed.href =
            "/feed/?item=chart-" + c.slug + "&at=" + encodeURIComponent(value);
          scroll.href = open.href + "&stream=1";
          options.select?.(value);
        },
      );
      if (!node.isConnected || options.signal?.aborted) return;
      const actions = el("div", null, "actions");
      actions.append(save, open, feed);
      if (options.next)
        actions.append(
          button("Next chart →", () => options.next(+node.dataset.index + 1)),
        );
      else actions.append(scroll);
      body.append(actions);
      node.replaceChildren(head, body);
      if (!options.next && !p.guess) attachFocus(node, c);
      return;
    }
    if (p.guess) puzzle(node, c, d, (host) => buildCard(host, c, d));
    else {
      buildCard(node, c, d, options);
      if (!options.next) attachFocus(node, c);
    }
  } catch (e) {
    if (options.signal?.aborted) return;
    node.replaceChildren(
      el("p", "Couldn’t verify this chart. Retry or reload the page to use the latest edition."),
      button("Retry", () => fill(node, c, options)),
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
  const list = grid.classList.contains("chartList");
  const size = list ? 40 : batch;
  for (const c of order.slice(shown, shown + size)) {
    if (list) {
      const route = {...p, layout:"", card:c.slug, at:"", pin:""};
      grid.append(listRow(c, url(route), () => {
        p = route;
        change();
        showResults();
      }));
      shown++;
      continue;
    }
    const a = el("article", null, "printCard");
    a.dataset.slug = c.slug;
    a.append(el("p", "Loading chart…", "ink"));
    grid.append(a);
    shown++;
    fill(a, c, {signal:loading.signal});
  }
  $("loadMore").hidden = shown >= order.length;
  $("loadMore").textContent =
    "Show " + Math.min(size, order.length - shown) + " more ↓";
  if (focus && grid.children[first]) {
    const n = grid.children[first];
    n.tabIndex = -1;
    n.focus();
    n.scrollIntoView({ block: "start" });
  }
  history.replaceState({ seed, shown, offset }, "");
}
function showResults(withFilters = false) {
  const host = p.tour ? $("tourGuide") : withFilters ? $("wallFilters") : $("wallStatus");
  host.tabIndex = -1;
  host.focus({preventScroll:true});
  host.scrollIntoView({block:"start"});
}
function url(state = p) {
  const q = new URLSearchParams();
  for (const [key, v] of Object.entries(state)) if (v) q.set(key, v);
  if (offset) {
    q.set("seed", seed);
    q.set("skip", offset);
  }
  return location.pathname + (q.size ? "?" + q : "");
}
function filters(open) {
  $("filterStream").setAttribute("aria-expanded", String(open));
  $("wallFilters").hidden = !!p.stream && !open;
}
function restart() {
  const first = order[0]?.slug;
  p.card = p.at = p.pin = "";
  offset = 0;
  seed = random();
  change();
  if (order.length > 1 && order[0].slug === first) {
    offset = 1;
    change(false);
  }
  window.scrollTo(0, 0);
  $("remix").focus({ preventScroll: true });
}
function render(restore = batch) {
  clearTimeout(searchTimer);
  searchTimer = null;
  loading?.abort();
  loading = new AbortController();
  savedCount();
  stopStream?.();
  stopStream = null;
  const stream = !!p.stream;
  $("main").classList.toggle("stream", stream);
  $("streamBar").hidden = $("streamIntro").hidden = !stream;
  $("sources").value = p.sources || "";
  // Reuse the grid's subject selector so history and keyboard selection agree.
  const topic = $("topic");
  if (stream && topic.parentElement !== $("subjectPicker"))
    $("subjectPicker").append(topic);
  else if (!stream && topic.parentElement !== $("wallFilters"))
    $("extra").before(topic);
  $("position").textContent = "";
  $("blind").hidden = stream;
  const context = Object.fromEntries(
    [...fields, "group"].filter(k => p[k]).map(k => [k,p[k]]));
  $("openStream").href = "?" + new URLSearchParams({stream:"1", ...context});
  $("clearWall").href = stream ? "?stream=1" : p.layout === "list" ? "?layout=list" : "./";
  $("exitStream").href = Object.keys(context).length ? "?" + new URLSearchParams(context) : "./";
  filters(stream && $("filterStream").getAttribute("aria-expanded") === "true");
  observer?.disconnect();
  const retail = !stream && retailSearch(p.q);
  $("relatedPrices").hidden = !retail;
  $("relatedPrices").replaceChildren(...(retail ? [link(retail.label, retail.path)] : []));
  const related = $("relatedExhibits");
  const exhibits = findExhibits(p.q);
  related.hidden = !exhibits.length;
  related.replaceChildren();
  if (exhibits.length) {
    related.append(el("strong", exhibits.length === 1 ? "Related exhibit" : "Related exhibits"));
    for (const { label, url } of exhibits) related.append(link(label + " →", url));
  }
  const stop = explorer.guide(p);
  if (!stop) p.tour = "";
  const list = !stream && !stop && !p.guess && p.layout === "list";
  grid.classList.toggle("chartList", list);
  const all = stop ? [stop] : match(cards, p.group && !stream ? {...p,group:""} : p, saved);
  const matched = p.group && !stream && !stop ? all.filter(c => c.k === p.group) : all;
  explorer.refine(p, all, list);
  const deck = stop ? [stop] : stream ? explore(matched, seed) : mix(matched, seed);
  $("quickFind").hidden = stream || !!stop || !!(p.q || p.card || p.group || p.shelf || p.guess || p.topic || p.period);
  // Open with one story from the tours. Keep the rest of the deal and every
  // filtered search, stream and shared shuffle in their usual order.
  if (!$("quickFind").hidden && !offset) {
    const pick = explorer.opening(seed);
    const slot = pick ? deck.indexOf(pick) : -1;
    if (slot > 0) deck.unshift(...deck.splice(slot, 1));
  }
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
    (p.shelf === "recent" && !stream ? "Just added · " : "") +
    (p.card && pin < 0 ? "That chart is unavailable here. " : "") +
    count +
    (p.guess ? " mysteries" : order.length === 1 ? " chart" : " charts") +
    (p.group && group
      ? " · " + group
      : " · " +
        collections +
        (collections === 1 ? " collection" : " collections"));
  // Older shared links may still restrict the charts to one supplying archive.
  if (stream)
    $("tally").append(
      p.sources === "all" ? " · All sources" : " · Public sources",
    );
  if (p.via) {
    const label =
      p.via === "tools"
        ? "Linked collections"
        : order[0]?.group.origin?.title || "Saved collection filter";
    $("tally").prepend(el("strong", label + " · "));
  }
  if (!list) $("tally").append(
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
  $("clearWall").hidden = !Object.entries(p).some(
    ([k, v]) => !["stream", "layout"].includes(k) && v,
  );
  $("remix").disabled = order.length < 2;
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
          : exhibits.length ? "No separate charts match these filters" : "No charts match this combination",
      ),
      el(
        "p",
        p.guess
          ? "Guess first works with continuous histories of at least eight readings. Try turning it off or broadening the subject."
          : p.shelf === "saved"
            ? "Choose ☆ Save under a chart to keep it in this browser."
            : "Try a shorter search or open the full archive for single readings and other records.",
      ),
      link("Clear filters", stream ? "?stream=1" : "./"),
      " · ",
      link("Try the full archive", archive),
    );
    grid.append(empty);
  }
  if (stream) {
    const label = [
      p.topic,
      p.q,
      p.group && group,
      p.period,
      p.shelf === "interactive" ? "Hands-on charts" : p.shelf === "world" ? "World tour" : p.shelf === "recent" ? "Just added" : p.shelf,
    ]
      .filter(Boolean)
      .join(" · ");
    if (label) $("tally").prepend(el("strong", label + " · "));
    if (!order.length && p.sources !== "all")
      grid.firstChild.append(el("p", "You can also try All sources above."));
    history.replaceState({ ...history.state, seed, offset }, "");
    stopStream = mountStream(order, fill, restart, history.state || {});
    return;
  }
  $("loadMore").onclick = () => more(true);
  do {
    more();
  } while (shown < Math.min(restore, order.length));
  // A few screens load naturally. Then let the reader reach the footer.
  if (!list && "IntersectionObserver" in window) {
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
    [
      ...fields,
      "layout",
      "tour",
      "group",
      "card",
      "at",
      "pin",
      "guess",
      "stream",
      "sources",
      "via",
    ].map((k) => [k, q.get(k) || ""]),
  );
  p.layout = p.layout === "list" ? "list" : "";
  p.stream = p.stream === "1" ? "1" : "";
  p.sources = p.stream && p.sources === "all" ? "all" : "";
  if (p.stream) p.guess = "";
  if (p.tour && (p.stream || p.guess || p.group || fields.some(k => p[k]))) p.tour = "";
  if (!p.stream) p.via = "";
  for (const id of fields) $(id).value = p[id];
  seed =
    history.state?.seed ??
    (q.has("seed") ? Number(q.get("seed")) >>> 0 : random());
  offset = Math.max(0, Math.trunc(Number(q.get("skip")) || 0));
  render(history.state?.shown || batch);
}
async function start() {
  setupMenu();
  const [index, quiz] = await Promise.all([
    get("./feed/index.json"),
    get("./endings.json").catch(() => []),
  ]);
  cards = prepare(index);
  rounds = quiz;
  explorer = setupExplorer(cards, (updates, fresh = false) => {
    if (fresh) p = Object.fromEntries(Object.keys(p).map(key => [key, ""]));
    Object.assign(p, updates);
    for (const id of fields) $(id).value = p[id];
    if (!("layout" in updates)) offset = 0;
    change();
    if (fresh) showResults(!p.tour);
  });
  for (const t of [...new Set(cards.map((c) => c.group.topic))].sort())
    $("topic").add(new Option(t, t));
  $("extra").onclick = () =>
    $("extra").setAttribute(
      "aria-expanded",
      String($("extra").getAttribute("aria-expanded") !== "true"),
    );
  $("filterStream").onclick = () => {
    const open = $("wallFilters").hidden || window.scrollY > 350;
    filters(open);
    window.scrollTo(0, 0);
    if (open) $("q").focus({ preventScroll: true });
  };
  $("remix").onclick = restart;
  $("sources").onchange = () => {
    p.sources = $("sources").value;
    if (
      p.sources !== "all" &&
      p.via &&
      p.via !== "tools" &&
      !cards.some((c) => c.group.publicSource && c.group.origin?.id === p.via)
    )
      p.via = "tools";
    p.card = p.at = p.pin = "";
    offset = 0;
    change();
  };
  $("wallFilters").hidden = false;
  $("wallFilters").onsubmit = (e) => {
    e.preventDefault();
    if (searchTimer) change(false);
    $("q").blur();
    if (!p.stream) showResults();
  };
  $("loadMore").onclick = () => more(true);
  for (const id of fields)
    $(id).addEventListener(id === "q" ? "input" : "change", () => {
      p.tour = "";
      p[id] = $(id).value;
      p.card = p.at = p.pin = "";
      if (id === "topic" || id === "q") p.group = "";
      offset = 0;
      // Wait for a brief typing pause before requesting the next eight charts.
      if (id === "q") {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => change(false), 150);
      } else change();
    });
  for (const shortcut of $("quickFind").querySelectorAll("button")) {
    shortcut.onclick = () => {
      $("q").value = p.q = shortcut.textContent;
      p.card = shortcut.dataset.example || "";
      p.at = p.pin = "";
      offset = 0;
      change();
      showResults(true);
    };
  }
  $("blind").onclick = () => {
    p.tour = "";
    p.guess = p.guess ? "" : "1";
    p.card = p.at = p.pin = "";
    offset = 0;
    change();
  };
  $("shuffle").onclick = () => {
    if (p.stream) return restart();
    const first = order[0].slug;
    p.card = p.at = p.pin = "";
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
