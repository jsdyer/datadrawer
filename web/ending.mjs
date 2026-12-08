// Shared with the CoolCode homepage. Only a question ID travels in a shared link.
const make = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text != null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
const link = (label, url) => {
  const a = make("a", label);
  a.href = url;
  return a;
};
const svg = (name, attrs, text) => {
  const e = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text) e.textContent = text;
  return e;
};
const fmt = (n) => n.toLocaleString("en-CA", { maximumFractionDigits: 1 });
function play(host, rounds) {
  const local = !!host.dataset.base,
    p = new URLSearchParams(location.search);
  const title = make("h2", "Guess the ending"),
    picker = make("select"),
    choose = make("label", "Choose a chart"),
    next = make("button", "Next chart →"),
    head = make("div", null, "end-head"),
    body = make("div");
  for (const r of rounds) picker.add(new Option(r.title, r.slug));
  choose.append(picker);
  head.append(title, choose, next);
  host.replaceChildren(head, body);
  picker.value = rounds.some((r) => r.slug === p.get("play"))
    ? p.get("play")
    : rounds[local ? 0 : Math.floor(Date.now() / 86400000) % rounds.length]
        .slug;
  function draw(move) {
    const r = rounds[picker.selectedIndex],
      points = r.samples.map(([year, v]) => [year, v / r.scale]),
      first = points[0][0],
      anchor = points.find(([y]) => y === r.cut)[1],
      actual = points.at(-1)[1];
    const shared =
      "/datadrawer/yearbook/?play=" + encodeURIComponent(r.slug) + "#guess";
    if (local && move) {
      const u = new URL(location.href);
      u.searchParams.set("play", r.slug);
      u.hash = "guess";
      history.replaceState(null, "", u);
    }
    const grid = make("div", null, "end-grid"),
      plot = make("div", null, "end-plot"),
      panel = make("div", null, "end-panel"),
      q = make("h3", r.question);
    q.tabIndex = -1;
    const read = (n) => fmt(n) + (r.unit === "%" ? "%" : " " + r.unit);
    const input = make("input");
    input.type = "range";
    input.min = 0;
    input.max = r.top;
    input.step = r.step;
    input.value = Math.round(anchor / r.step) * r.step;
    const value = make("strong"),
      label = make("label", "Your " + r.end + " estimate · ");
    label.append(value, input);
    const show = make("button", "Reveal the chart", "end-reveal"),
      feedback = make("div"),
      notes = make("details"),
      table = make("table");
    feedback.setAttribute("role", "status");
    const summary = make("summary", "Read the plotted numbers");
    notes.append(summary, table);
    const chart = svg("svg", { viewBox: "0 0 460 214", role: "img" }),
      legend = make("div", null, "end-legend");
    const credits = make("small");
    credits.append(
      link(r.publisher, r.source),
      " · ",
      link(r.terms, r.licence),
      " · Checked " + r.checked.slice(0, 10) + " · Series " + r.id,
    );
    const links = make("div", null, "end-links");
    links.append(
      link("Share this question", shared),
      link("Open full chart", r.record),
    );
    const result = make("div", null, "end-result");
    plot.append(
      make("div", r.title + " · " + r.unit, "end-unit"),
      chart,
      legend,
      result,
      notes,
    );
    panel.append(
      q,
      make(
        "p",
        "In " +
          r.cut +
          " the figure was " +
          read(anchor) +
          ". Move the slider or tap the graph to place your guess.",
      ),
      label,
      show,
      feedback,
      links,
    );
    grid.append(plot, panel);
    body.replaceChildren(grid, credits);
    let revealed = false;
    const X = (t) => 62 + ((t - first) / (r.end - first)) * 366,
      Y = (v) => 176 - (154 * v) / r.top;
    function paint() {
      const guess = Number(input.value);
      value.textContent = read(guess);
      input.setAttribute("aria-valuetext", read(guess));
      chart.setAttribute(
        "aria-label",
        r.title +
          " from " +
          first +
          " to " +
          (revealed ? r.end : r.cut) +
          ". Your guess is " +
          read(guess) +
          (revealed ? ". Recorded value " + read(actual) : "") +
          ". A table follows.",
      );
      chart.replaceChildren();
      const labelAt = (x, y, text, anchor = "middle", fill = "#d2e6e6") =>
        chart.append(
          svg(
            "text",
            { x, y, "text-anchor": anchor, fill, "font-size": 15 },
            text,
          ),
        );
      for (const v of [0, r.top / 2, r.top]) {
        chart.append(
          svg("line", {
            x1: 62,
            x2: 428,
            y1: Y(v),
            y2: Y(v),
            stroke: "#46626b",
          }),
        );
        labelAt(55, Y(v) + 5, fmt(v), "end");
      }
      labelAt(X(first), 201, String(first));
      labelAt(X(r.end), 201, String(r.end));
      if (X(r.cut) > 118 && X(r.cut) < 370)
        labelAt(X(r.cut), 201, String(r.cut));
      chart.append(
        svg("line", {
          x1: X(r.cut),
          x2: X(r.cut),
          y1: 16,
          y2: 178,
          stroke: "#b9cccc",
          "stroke-dasharray": "2 5",
        }),
      );
      const shown = points.filter(([y]) => revealed || y <= r.cut);
      chart.append(
        svg("polyline", {
          points: shown.map(([y, v]) => X(y) + "," + Y(v)).join(" "),
          stroke: "#7de3cc",
          "stroke-width": 3.4,
          "stroke-linejoin": "round",
          fill: "none",
        }),
      );
      for (const [y, v] of shown)
        chart.append(
          svg("circle", {
            cx: X(y),
            cy: Y(v),
            r: y === r.cut || y === r.end ? 5 : 2.7,
            fill: "#7de3cc",
          }),
        );
      chart.append(
        svg("line", {
          x1: X(r.cut),
          y1: Y(anchor),
          x2: X(r.end),
          y2: Y(guess),
          stroke: "#ffbe64",
          "stroke-width": 2.8,
          "stroke-dasharray": "7 6",
        }),
        svg("path", {
          d: "M428 " + (Y(guess) - 8) + " l8 8 -8 8 -8 -8 Z",
          fill: "#ffbe64",
          "fill-opacity": revealed ? 0.2 : 1,
          stroke: "#ffbe64",
          "stroke-width": 2,
        }),
      );
      legend.replaceChildren(
        make("span", "● Recorded through " + (revealed ? r.end : r.cut)),
        make("span", "◆ Your guess · " + fmt(guess)),
      );
    }
    function numbers() {
      const h = make("tr");
      h.append(make("th", "Year"), make("th", r.unit));
      table.replaceChildren(h);
      for (const [y, v] of points)
        if (revealed || y <= r.cut) {
          const tr = make("tr");
          tr.append(make("td", y), make("td", fmt(v)));
          table.append(tr);
        }
    }
    input.oninput = paint;
    chart.onclick = (e) => {
      if (revealed) return;
      const pt = new DOMPoint(e.clientX, e.clientY).matrixTransform(
        chart.getScreenCTM().inverse(),
      );
      input.value = ((176 - pt.y) * r.top) / 154;
      paint();
    };
    show.onclick = () => {
      if (revealed) {
        draw(false);
        body.querySelector("input").focus();
        return;
      }
      revealed = true;
      input.disabled = true;
      show.textContent = "Try again";
      const diff = Number(input.value) - actual,
        unit = r.unit === "%" ? "percentage points" : r.unit;
      const close = Math.abs(diff) <= r.step / 2 + 1e-9;
      feedback.append(
        make(
          "strong",
          close
            ? "Within half a slider step of the recorded value."
            : "Your guess was " +
                fmt(Math.abs(diff)) +
                " " +
                unit +
                (diff > 0 ? " high." : " low."),
        ),
        make("p", r.fact),
        make("p", r.note),
      );
      result.textContent = r.end + " recorded value · " + read(actual);
      const another = make("button", "Next question →");
      another.onclick = () => {
        next.click();
        host.scrollIntoView({ block: "start" });
      };
      feedback.append(another);
      links.prepend(
        link("Check the evidence", "/facts/data-drawer/#drawer-" + r.slug),
      );
      panel.querySelector("p").textContent =
        "The solid line now includes the recorded ending. The dashed line shows your guess.";
      paint();
      numbers();
    };
    paint();
    numbers();
    if (move && document.activeElement !== picker)
      q.focus({ preventScroll: true });
  }
  picker.onchange = () => draw(true);
  next.onclick = () => {
    picker.selectedIndex = (picker.selectedIndex + 1) % rounds.length;
    draw(true);
  };
  draw(false);
}
for (const host of document.querySelectorAll("[data-ending]")) {
  async function start() {
    try {
      const response = await fetch(
        host.dataset.file || host.dataset.base + "endings.json",
      );
      if (!response.ok) throw Error();
      play(host, await response.json());
    } catch {
      host.append(
        make(
          "p",
          "The game could not load. The chart and question links are still available.",
        ),
      );
    }
  }
  if (!host.dataset.base && "IntersectionObserver" in window) {
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          observer.disconnect();
          start();
        }
      },
      { rootMargin: "450px" },
    );
    observer.observe(host);
  } else start();
}
