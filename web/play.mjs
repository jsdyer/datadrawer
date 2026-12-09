import { $, el, get, link, fmt } from "./shared.mjs";
import { prepare, match, dateText } from "./mix.mjs";
import { destinations } from "./tools.mjs";
import {
  random,
  shuffle,
  deal,
  neighbours,
  split,
  bounds,
  stroke,
  error,
  pattern,
} from "./play-model.mjs";
const box = $("stage"),
  next = $("advance"),
  params = new URLSearchParams(location.search);
const day = new Date().toISOString().slice(0, 10),
  modes = ["daily", "draw", "first", "mystery", "shapes"];
const mode = modes.includes(params.get("mode")) ? params.get("mode") : "daily",
  daily = mode === "daily";
const btn = (label, click, cls) => {
  const b = el("button", label, cls);
  b.type = "button";
  b.onclick = click;
  return b;
};
const div = (cls, ...children) => {
  const e = el("div", null, cls);
  e.append(...children);
  return e;
};
const url = (m, c) => "?" + new URLSearchParams({ mode: m, card: c.slug });
const chart = (c) => "../?card=" + encodeURIComponent(c.slug);
const date = (c, t) => dateText(t, c.group.rate);
const svg = (tag, attrs = {}, text) => {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text != null) e.textContent = text;
  return e;
};
const limit = (x, a, b) => Math.max(a, Math.min(b, x));
const mint = "#0b6660",
  rust = "#b23b1c";
let cards,
  shapes,
  round = 0,
  version = 0,
  last = "",
  pool = [],
  dailyCards = [],
  recap = [];
const peak = (c) => shapes[c.slug][1];
const load = (c) => get("../feed/" + c.slug + ".json");
const label = (c) => c.group.name + " · " + c.title;
function graph(
  desc,
  series,
  left = "",
  right = "",
  range = null,
  marker = null,
  compact = false,
) {
  const w = compact ? 360 : window.innerWidth < 540 ? 400 : 600,
    h = compact ? 152 : 252,
    L = range ? 83 : 16,
    R = w - 20,
    T = 20,
    B = h - 36;
  const [lo, hi] = range || [0, 255],
    x = (i, n) => L + (i * (R - L)) / (n - 1),
    y = (v) => B - ((v - lo) * (B - T)) / (hi - lo);
  const g = svg("svg", {
    viewBox: "0 0 " + w + " " + h,
    role: "img",
    "aria-label": desc,
  });
  const text = (x, y, t, anchor = "start") =>
    g.append(
      svg(
        "text",
        {
          x,
          y,
          "text-anchor": anchor,
          fill: "#213d49",
          "font-size": compact ? 15 : 18,
        },
        t,
      ),
    );
  for (let i = 0; i <= 4; i++) {
    const v = lo + ((hi - lo) * i) / 4;
    g.append(
      svg("path", { d: "M" + L + " " + y(v) + "H" + R, stroke: "#c7d8d1" }),
    );
    if (range)
      text(L - 8, y(v) + 5, Number(v.toPrecision(3)).toString(), "end");
  }
  if (marker != null) {
    const xx = L + (R - L) * marker;
    g.append(
      svg("rect", {
        x: xx,
        y: T,
        width: R - xx,
        height: B - T,
        fill: "#f8c466",
        opacity: 0.18,
      }),
      svg("path", {
        d: "M" + xx + " " + T + "V" + B,
        stroke: "#856733",
        "stroke-dasharray": "4 4",
      }),
    );
  }
  for (const { v, colour = mint, dash = false } of series) {
    const d = v
      .map((n, i) =>
        n == null
          ? ""
          : (i && v[i - 1] != null ? "L" : "M") + x(i, v.length) + " " + y(n),
      )
      .join("");
    g.append(
      svg("path", {
        d,
        stroke: colour,
        fill: "none",
        "stroke-width": compact ? 3 : 3.6,
        "stroke-linejoin": "round",
        "stroke-linecap": "round",
        "stroke-dasharray": dash ? "7 6" : "none",
      }),
    );
  }
  text(L, h - 9, left);
  text(R, h - 9, right, "end");
  return { g, L, R, T, B, w, h };
}
function mini(c, dates = true) {
  const [v] = shapes[c.slug];
  return graph(
    dates ? label(c) : "Relative shape from first to last reading",
    [{ v }],
    dates ? date(c, c.start) : "Start",
    dates ? date(c, c.end) : "End",
    null,
    null,
    true,
  ).g;
}
function table(c, d, pred = []) {
  const details = el("details"),
    t = el("table");
  details.append(
    el("summary", "Read every value · " + d.unit),
    div("scroll", t),
  );
  const row = (values, tag) => {
    const r = el("tr");
    for (const v of values) r.append(el(tag, v));
    t.append(r);
  };
  row(["Period", "Recorded", ...(pred.length ? ["Your line"] : [])], "th");
  d.points.forEach(([p, v], i) =>
    row(
      [
        date(c, p),
        fmt(v),
        ...(pred.length ? [pred[i] == null ? "" : fmt(pred[i])] : []),
      ],
      "td",
    ),
  );
  return details;
}
function evidence(c, d, pred = []) {
  const links = div(
    "links",
    link("Explore chart", chart(c)),
    link("Full record", "../" + d.record),
  );
  for (const x of destinations(c.k, c.id, "", peak(c)).slice(0, 2))
    links.append(link(x.title, x.path));
  const src = el("p", null, "source");
  src.append(
    link(c.group.publisher, c.group.url),
    " · ",
    link(c.group.terms || "Reuse terms", c.group.licence),
    " · " + c.group.credit,
  );
  return div(
    "result",
    el("small", c.group.name, "kicker"),
    el("h3", d.title),
    el(
      "p",
      (d.name === d.title ? "" : d.name + " · ") + d.unit + " · " + d.range,
    ),
    el("p", d.fact),
    el("p", d.note),
    links,
    table(c, d, pred),
    src,
    div(
      "links",
      link("Similar shapes", url("shapes", c)),
      link("Draw this one", url("draw", c)),
    ),
  );
}
function finish(c, message, ...results) {
  const answer = div("answer", el("strong", message));
  answer.tabIndex = -1;
  box.append(answer, ...results);
  recap.push({ c, message });
  advance();
  const jump = btn(next.querySelector("button").textContent, () =>
    next.querySelector("button").click(),
  );
  answer.append(div("choices", jump, link("Explore this chart", chart(c))));
  answer.focus({ preventScroll: true });
  answer.scrollIntoView({ block: "nearest" });
}
function advance() {
  next.replaceChildren(
    btn(
      daily
        ? round === 4
          ? "See your five"
          : "Next chart →"
        : "Another chart →",
      () => {
        round++;
        if (daily && round === 5) summary();
        else run();
      },
      "primary",
    ),
    link("Browse all charts", "../"),
  );
}
function summary() {
  $("progress").textContent = "Daily five · " + day + " · Complete";
  $("share").hidden = true;
  box.replaceChildren(el("h2", "Your five discoveries"));
  for (const { c, message } of recap)
    box.append(
      div(
        "result",
        link(label(c), chart(c)),
        el("p", message),
        link("Find a similar shape", url("shapes", c)),
      ),
    );
  next.replaceChildren(
    link("Keep drawing", "?mode=draw"),
    link("More mysteries", "?mode=mystery"),
    link("Replay these five", "./"),
  );
  box.scrollIntoView({ block: "start" });
}
function mystery(c, d) {
  const r = random("mystery" + c.slug),
    options = div("options"),
    hint = el("p"),
    values = d.points.map((p) => p[1]);
  const peakAt = values.indexOf(Math.max(...values)),
    lowAt = values.indexOf(Math.min(...values));
  const description =
    "The line reaches its lowest reading in " +
    date(c, d.points[lowAt][0]) +
    " and its first high in " +
    date(c, peak(c)) +
    ". It ends " +
    (values.at(-1) > values[0]
      ? "above"
      : values.at(-1) < values[0]
        ? "below"
        : "at") +
    " its starting value.";
  const alt = el("details");
  alt.append(el("summary", "Describe the line"), description);
  const choices = shuffle(
    [
      c,
      ...deal(
        cards.filter((x) => x.k !== c.k && x.group.name !== c.group.name),
        c.slug,
      ).slice(0, 3),
    ],
    r,
  );
  const clue = btn("Give me a clue", () => {
    hint.textContent = c.group.topic + " · " + d.unit;
    clue.disabled = true;
  });
  box.append(
    el("h2", "What made this shape?"),
    el("p", "The dates are real. The scale and subject are hidden."),
    graph(
      description,
      [
        {
          v: values.map(
            (v) =>
              (255 * (v - values[lowAt])) / (values[peakAt] - values[lowAt]),
          ),
        },
      ],
      date(c, c.start),
      date(c, c.end),
    ).g,
    options,
    div("choices", clue, hint),
    alt,
  );
  const answer = (x) => {
    const low = values[lowAt],
      high = values[peakAt],
      pad = (high - low) * 0.06;
    box.querySelector("h2").textContent = c.group.name;
    box.querySelector("h2 + p").textContent = d.name + " · " + d.unit;
    box
      .querySelector("svg")
      .replaceWith(
        graph(description, [{ v: values }], date(c, c.start), date(c, c.end), [
          low - pad,
          high + pad,
        ]).g,
      );
    options.remove();
    clue.remove();
    hint.remove();
    finish(
      c,
      (x === c
        ? "You got it. "
        : x
          ? "You picked " + x.group.name + ". "
          : "") +
        "This is " +
        c.group.name +
        ".",
      evidence(c, d),
    );
  };
  for (const x of choices) options.append(btn(x.group.name, () => answer(x)));
  options.append(btn("Just reveal it", () => answer(null)));
}
async function first(c, token) {
  const others = cards.filter(
    (x) => x.k !== c.k && x.group.rate === c.group.rate && peak(x) !== peak(c),
  );
  const b = deal(others, "first" + c.slug)[0];
  if (!b) throw Error("No pair");
  const pair = [c, b],
    data = await Promise.all(pair.map(load));
  if (version !== token) return;
  const panels = div("duo"),
    opts = div("choices");
  box.append(
    el("h2", "Which reached its high first?"),
    el(
      "p",
      "Each line spans its own dates and scale. Pick the earlier of the two record highs. Ties within a line use the first high.",
    ),
    panels,
    opts,
  );
  const winner = peak(c) < peak(b) ? c : b;
  function reveal(pick) {
    opts.remove();
    panels.replaceChildren();
    pair.forEach((x, i) =>
      panels.append(
        div(
          "",
          el("strong", x.group.name + " · " + data[i].name),
          mini(x),
          el(
            "p",
            date(x, peak(x)) +
              " · " +
              fmt(Math.max(...data[i].points.map((p) => p[1]))) +
              " " +
              data[i].unit,
          ),
        ),
      ),
    );
    finish(
      c,
      (pick === winner
        ? "You got it. "
        : pick
          ? "The other one came first. "
          : "") +
        data[pair.indexOf(winner)].name +
        " peaked first in its displayed record, in " +
        date(winner, peak(winner)) +
        ".",
      ...pair.map((x, i) => evidence(x, data[i])),
    );
  }
  pair.forEach((x, i) => {
    panels.append(
      div(
        "",
        el(
          "strong",
          (i ? "B · " : "A · ") + x.group.name + " · " + data[i].name,
        ),
        mini(x, false),
      ),
    );
    opts.append(btn(i ? "B came first" : "A came first", () => reveal(x)));
  });
  opts.append(btn("Show the dates", () => reveal(null)));
}
function overlay(all, data) {
  const section = div("overlay"),
    pick = el("select"),
    choice = el("label", "Lay another line over the first"),
    slider = el("input"),
    position = el("label", "Move through both records"),
    frame = div(""),
    left = el("p"),
    right = el("p", null, "drawKey");
  slider.type = "range";
  slider.min = 0;
  slider.max = 1000;
  slider.value = 500;
  all
    .slice(1)
    .forEach((x, j) =>
      pick.add(
        new Option(
          j + 1 + " · " + x.group.name + " · " + data[j + 1].name,
          j + 1,
        ),
      ),
    );
  choice.append(pick);
  position.append(slider);
  section.append(
    choice,
    frame,
    position,
    left,
    right,
    el(
      "small",
      "Each line uses its own dates and low-to-high range. The marker reads the closest actual observation on each line.",
    ),
  );
  let guide, L, R;
  function read() {
    const f = slider.value / 1000,
      x = L + f * (R - L);
    guide.setAttribute("x1", x);
    guide.setAttribute("x2", x);
    for (const [index, out, prefix] of [
      [0, left, "Solid"],
      [Number(pick.value), right, "Dashed"],
    ]) {
      const d = data[index],
        c = all[index],
        p = d.points[Math.round(f * (d.points.length - 1))];
      out.textContent =
        prefix +
        " · " +
        c.group.name +
        " · " +
        d.name +
        " · " +
        date(c, p[0]) +
        " · " +
        fmt(p[1]) +
        " " +
        d.unit;
    }
    slider.setAttribute(
      "aria-valuetext",
      left.textContent + ". " + right.textContent,
    );
  }
  function paint() {
    const n = Number(pick.value);
    const lines = [0, n].map((j, i) => {
      const v = data[j].points.map((p) => p[1]),
        lo = Math.min(...v),
        span = Math.max(...v) - lo;
      return {
        v: v.map((x) => (255 * (x - lo)) / span),
        colour: i ? rust : mint,
        dash: !!i,
      };
    });
    const g = graph(
      "Solid " +
        label(all[0]) +
        ". Dashed " +
        label(all[n]) +
        ". Both scaled from their own minimum to maximum.",
      lines,
      "Start",
      "End",
    );
    L = g.L;
    R = g.R;
    guide = svg("line", {
      y1: g.T,
      y2: g.B,
      stroke: "#243748",
      "stroke-width": 2,
    });
    g.g.append(guide);
    frame.replaceChildren(g.g);
    function inspect(e) {
      const x = new DOMPoint(e.clientX, e.clientY).matrixTransform(
        g.g.getScreenCTM().inverse(),
      ).x;
      slider.value = Math.round(1000 * limit((x - L) / (R - L), 0, 1));
      read();
    }
    g.g.onpointerdown = (e) => {
      g.g.setPointerCapture(e.pointerId);
      inspect(e);
    };
    g.g.onpointermove = (e) => {
      if (g.g.hasPointerCapture(e.pointerId) || e.pointerType === "mouse")
        inspect(e);
    };
    read();
  }
  slider.oninput = read;
  pick.onchange = paint;
  paint();
  return section;
}

async function similar(c, token) {
  const near = neighbours(c, cards, shapes),
    all = [c, ...near],
    data = await Promise.all(all.map(load));
  if (token !== version) return;
  box.append(
    el("h2", "Where else does this shape turn up?"),
    el(
      "p",
      "Each line stretches from its first to last reading and from its own low to high. Dates, units and causes can differ. These are visual matches.",
    ),
  );
  if (all.length > 1) box.append(overlay(all, data));
  const grid = div("duo");
  all.forEach((x, i) => {
    const d = data[i],
      src = link(x.group.publisher, x.group.url);
    const tile = div(
      "result",
      el("span", i ? "Match " + i : "Starting chart", "kicker"),
      el("h3", x.group.name + " · " + d.name),
      mini(x),
      el("p", d.unit),
      el("p", d.fact),
      src,
      div(
        "links",
        link("Explore chart", chart(x)),
        link(
          i ? "Follow this shape" : "Draw the ending",
          url(i ? "shapes" : "draw", x),
        ),
      ),
    );
    const detail = el("details");
    detail.append(
      el("summary", "Source and context"),
      d.note + " " + x.group.credit + " ",
      link(x.group.terms, x.group.licence),
    );
    tile.append(detail);
    if (i) grid.append(tile);
    else box.append(tile);
  });
  box.append(grid);
  advance();
}
function draw(c, d) {
  const values = d.points.map((p) => p[1]),
    n = values.length,
    cut = split(n),
    known = values.slice(0, cut),
    initial = values[cut - 1],
    dateAt = (i) => date(c, d.points[i][0]);
  const pred = values.map((v, i) => (i < cut - 1 ? null : initial)),
    stops = [
      cut - 1,
      ...[1, 2, 3].map((i) => cut - 1 + Math.round(((n - cut) * i) / 3)),
    ];
  let [lo, hi] = bounds(known),
    active = null,
    done = false;
  const frame = div(""),
    controls = div(""),
    handles = div("handles"),
    readout = el("p"),
    key = el("p", "Orange dashes are your guess.", "drawKey");
  const instructions = el(
    "p",
    "Draw in the shaded part, or move the three sliders. The scale starts from the visible history. Widen it if you expect a bigger change.",
  );
  const history = el("details"),
    list = el("ol");
  history.append(
    el("summary", "Read the visible history"),
    div("scroll", list),
  );
  known.forEach((v, i) => list.append(el("li", dateAt(i) + " · " + fmt(v))));
  box.append(
    el("h2", "Draw the missing ending"),
    el("p", c.group.name + " · " + d.name + " · " + d.unit),
    el(
      "strong",
      dateAt(cut - 1) + " · " + fmt(initial) + " was the last visible reading.",
    ),
    instructions,
    frame,
    key,
    controls,
    history,
  );
  let geom;
  const inputs = stops.slice(1).map((j, i) => {
    const l = el("label"),
      out = el("output"),
      s = el("input");
    s.type = "range";
    s.step = "any";
    s.setAttribute("aria-label", "Guess for " + dateAt(j));
    l.append(div("", dateAt(j) + " ", out), s);
    handles.append(l);
    s.oninput = () => {
      pred[j] = +s.value;
      for (const k of [i, i + 1])
        if (stops[k + 1] != null)
          stroke(
            pred,
            stops[k],
            pred[stops[k]],
            stops[k + 1],
            pred[stops[k + 1]],
          );
      paint();
    };
    return { j, s, out };
  });
  function paint() {
    const actual = values.map((v, i) => (done || i < cut ? v : null));
    geom = graph(
      "Recorded history through " +
        dateAt(done ? n - 1 : cut - 1) +
        ". Orange dashes show your prediction.",
      [{ v: actual }, { v: pred, colour: rust, dash: true }],
      dateAt(0),
      dateAt(n - 1),
      [lo, hi],
      (cut - 1) / (n - 1),
    );
    geom.g.classList.toggle("sketch", !done);
    frame.replaceChildren(geom.g);
    for (const { j, s, out } of inputs) {
      s.min = lo;
      s.max = hi;
      s.value = pred[j];
      out.textContent = fmt(pred[j]);
      s.setAttribute("aria-valuetext", fmt(pred[j]) + " " + d.unit);
    }
  }
  function move(e) {
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(
      geom.g.getScreenCTM().inverse(),
    );
    const { L, R, T, B } = geom,
      j = limit(Math.round(((p.x - L) / (R - L)) * (n - 1)), cut, n - 1),
      v = hi - limit((p.y - T) / (B - T), 0, 1) * (hi - lo);
    const [i, y] = active || [cut - 1, initial];
    stroke(pred, i, y, j, v);
    if (j >= i) pred.fill(v, j + 1);
    active = [j, v];
    readout.textContent = dateAt(j) + " · " + fmt(v);
    paint();
  }
  frame.onpointerdown = (e) => {
    if (done) return;
    frame.setPointerCapture(e.pointerId);
    active = null;
    move(e);
  };
  frame.onpointermove = (e) => {
    if (!done && frame.hasPointerCapture(e.pointerId)) move(e);
  };
  const reveal = () => {
    done = true;
    controls.remove();
    instructions.remove();
    history.remove();
    lo = Math.min(lo, ...values);
    hi = Math.max(hi, ...values);
    paint();
    key.textContent =
      "Solid green shows the record. Orange dashes show your line.";
    const actual = values.slice(cut),
      miss = error(actual, pred.slice(cut)),
      flat = error(
        actual,
        actual.map(() => initial),
      );
    finish(
      c,
      "You ended at " +
        fmt(pred.at(-1)) +
        ". The record ended at " +
        fmt(values.at(-1)) +
        " " +
        d.unit +
        " in " +
        dateAt(n - 1) +
        ". Across " +
        actual.length +
        " hidden readings your average absolute miss was " +
        fmt(miss) +
        ". A flat line would miss by " +
        fmt(flat) +
        " on average.",
      evidence(c, d, pred),
    );
  };
  controls.append(
    handles,
    readout,
    div(
      "choices",
      btn("Reveal the line", reveal, "primary"),
      btn("Widen scale", () => {
        const span = hi - lo;
        lo -= span / 2;
        hi += span / 2;
        paint();
      }),
      btn("Reset drawing", () => {
        [lo, hi] = bounds(known);
        pred.fill(initial, cut);
        readout.textContent = "";
        paint();
      }),
    ),
  );
  paint();
}
function fail() {
  box.setAttribute("aria-busy", "false");
  box.replaceChildren(
    el(
      "p",
      "This round could not load. Try another chart or reload the latest collection.",
    ),
    btn("Try another", () => {
      round++;
      run();
    }),
    link("Browse charts", "../"),
  );
}
async function run() {
  const token = ++version,
    m = daily ? pattern[round] : mode;
  next.replaceChildren();
  box.replaceChildren();
  box.setAttribute("aria-busy", "true");
  $("notice").textContent = "";
  $("share").hidden = true;
  const direct =
    round === 0 && !daily
      ? cards.find((x) => x.slug === params.get("card"))
      : null;
  if (!daily && !direct && !pool.length) {
    box.textContent =
      "No playable charts here. Try a shorter search or another subject.";
    box.setAttribute("aria-busy", "false");
    return;
  }
  const available =
    pool.length > 1 ? pool.filter((x) => x.slug !== last) : pool;
  const c = daily
    ? dailyCards[round]
    : direct || deal(available, String(Math.random()))[0];
  if (!c) return fail();
  last = c.slug;
  $("progress").textContent = daily
    ? day + " UTC · " + (round + 1) + " of 5"
    : pool.length.toLocaleString("en-CA") +
      " playable charts in this selection";
  const share = new URL(url(m, c), location.href);
  $("share").href = share;
  $("share").hidden = false;
  if (!daily) {
    const u = new URL(share);
    if ($("search").value) u.searchParams.set("q", $("search").value);
    if ($("topic").value) u.searchParams.set("topic", $("topic").value);
    history.replaceState(null, "", u);
  }
  box.append(
    el(
      "div",
      {
        mystery: "Mystery chart",
        draw: "Your prediction",
        first: "Two histories",
        shapes: "Follow the line",
      }[m],
      "kicker",
    ),
  );
  if (round) $("progress").scrollIntoView({ block: "start" });
  try {
    if (m === "shapes") await similar(c, token);
    else if (m === "first") await first(c, token);
    else {
      const d = await load(c);
      if (version !== token) return;
      (m === "draw" ? draw : mystery)(c, d);
    }
    if (version === token) box.setAttribute("aria-busy", "false");
  } catch {
    if (version === token) fail();
  }
}
async function start() {
  document
    .querySelector('[data-mode="' + mode + '"]')
    .setAttribute("aria-current", "page");
  const [index, s] = await Promise.all([
    get("../feed/index.json"),
    get("../feed/shapes.json"),
  ]);
  shapes = s;
  cards = prepare(index).filter((c) => c.game && s[c.slug]);
  dailyCards = deal(cards, day).slice(0, 5);
  const topic = $("topic"),
    search = $("search");
  topic.add(new Option("All subjects", ""));
  for (const t of [...new Set(cards.map((c) => c.group.topic))].sort())
    topic.add(new Option(t, t));
  topic.value = params.get("topic") || "";
  search.value = params.get("q") || "";
  function filter() {
    pool = match(cards, { q: search.value, topic: topic.value }, new Set());
  }
  $("filters").hidden = daily;
  $("filters").onsubmit = (e) => {
    e.preventDefault();
    round++;
    filter();
    run();
  };
  filter();
  run();
}
start().catch(fail);
