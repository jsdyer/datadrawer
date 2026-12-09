import { el, link, svg, fmt } from "./shared.mjs";
import { dateText } from "./mix.mjs";

// The hidden observations do not set the scale, the initial guess or the prompt.
export function puzzle(article, c, d, reveal) {
  const axis = (v) =>
    v.toLocaleString("en-CA", {
      notation: "compact",
      maximumSignificantDigits: 4,
    });
  const end = d.points.length - 1,
    cut = Math.floor(end * 0.72),
    past = d.points.slice(0, cut + 1),
    values = past.map((p) => p[1]),
    last = values.at(-1);
  const range = Math.max(
    Math.max(...values) - Math.min(...values),
    Math.abs(last) * 0.2,
    1e-6,
  );
  const step = Math.pow(10, Math.floor(Math.log10(range)) - 2);
  const min = Math.floor((Math.min(...values) - range) / step) * step,
    max = Math.ceil((Math.max(...values) + range) / step) * step;
  const date = (i) => dateText(d.points[i][0], c.group.rate);
  const head = el("div", null, "ink"),
    question = el("h2", "What was the value in " + date(end) + "?");
  head.append(
    el("div", c.group.name + " · " + d.name, "caption"),
    question,
    el("div", d.unit + " · Last clue, " + date(cut) + "  /  " + fmt(last)),
  );
  const plot = svg("svg", {
    viewBox: "0 0 540 260",
    role: "img",
    class: "puzzlePlot",
  });
  const body = el("div", null, "ink"),
    label = el("label", "Your guess"),
    num = el("input"),
    slider = el("input"),
    show = el("button", "Reveal the ending", "primary"),
    form = el("form", null, "makeGuess");
  num.type = "number";
  num.step = "any";
  num.required = true;
  num.value = last;
  label.append(num);
  slider.type = "range";
  slider.setAttribute("aria-label", "Adjust your guess");
  slider.min = min;
  slider.max = max;
  slider.step = step;
  slider.value = last;
  form.append(label, show, slider);
  const hints = el("details"),
    list = el("ol");
  hints.append(el("summary", "Read the clues"), list);
  for (let i = 0; i <= cut; i++)
    list.append(el("li", date(i) + " · " + fmt(values[i])));
  body.append(
    form,
    el(
      "small",
      "Tap the graph, move the slider or type a number. The dashed line leads to your guess. The ending comes from the latest saved data.",
    ),
    hints,
    link("Share this challenge", "?guess=1&card=" + encodeURIComponent(c.slug)),
  );
  article.replaceChildren(head, plot, body);
  let tap;
  function paint(answer = false) {
    const guess = Number(num.value);
    if (!Number.isFinite(guess)) return;
    const shown = answer ? d.points : past,
      ys = shown.map((p) => p[1]);
    const lo = Math.min(...ys, guess) - range * 0.1,
      hi = Math.max(...ys, guess) + range * 0.1;
    const x = (i) => 110 + (405 * i) / end,
      y = (v) => 203 - (167 * (v - lo)) / (hi - lo);
    tap = answer
      ? null
      : (e) => {
          const pt = new DOMPoint(e.clientX, e.clientY).matrixTransform(
            plot.getScreenCTM().inverse(),
          );
          num.value = Number(
            (
              Math.round((lo + ((203 - pt.y) * (hi - lo)) / 167) / step) * step
            ).toPrecision(12),
          );
          slider.value = num.value;
          paint();
        };
    plot.onclick = tap;
    const txt = (x, y, t, anchor = "start", fill = "#fff") =>
      svg("text", { x, y, "text-anchor": anchor, fill, "font-size": 17 }, t);
    plot.replaceChildren(
      txt(96, 36, axis(hi), "end"),
      txt(96, 207, axis(lo), "end"),
      txt(110, 240, date(0)),
      txt(515, 240, date(end), "end"),
    );
    plot.append(
      svg("path", { d: "M110 23 V215 H515", fill: "none", stroke: "#698492" }),
      svg("path", {
        d: "M" + x(cut) + " 22V215",
        stroke: "#698492",
        "stroke-dasharray": "3 5",
      }),
    );
    plot.append(
      svg("polyline", {
        points: shown.map((p, i) => x(i) + "," + y(p[1])).join(" "),
        fill: "none",
        stroke: "#85f1d2",
        "stroke-width": 3,
      }),
    );
    plot.append(
      svg("line", {
        x1: x(cut),
        y1: y(last),
        x2: x(end),
        y2: y(guess),
        stroke: "#ffbd62",
        "stroke-width": 3,
        "stroke-dasharray": "7 5",
      }),
      svg("circle", { cx: x(end), cy: y(guess), r: 5, fill: "#ffbd62" }),
    );
    if (answer)
      plot.append(
        svg("circle", { cx: x(end), cy: y(ys.at(-1)), r: 5, fill: "#85f1d2" }),
      );
    plot.setAttribute(
      "aria-label",
      "Recorded through " +
        date(answer ? end : cut) +
        ". Your estimate is " +
        fmt(guess) +
        ".",
    );
  }
  slider.oninput = () => {
    num.value = Number(slider.value).toPrecision(12) * 1;
    paint();
  };
  num.oninput = () => {
    slider.value = num.value;
    paint();
  };
  form.onsubmit = (e) => {
    e.preventDefault();
    const actual = d.points[end][1],
      diff = Number(num.value) - actual;
    paint(true);
    const result = el("div", null, "ink answer");
    const h = el("h2", date(end) + "  ·  " + fmt(actual) + " " + d.unit);
    h.tabIndex = -1;
    const margin =
      fmt(Math.abs(diff)) +
      (d.unit.startsWith("%") ? " percentage points" : "");
    result.append(
      h,
      el(
        "p",
        diff === 0
          ? "Exactly right."
          : "You guessed " +
              fmt(+num.value) +
              ". The recorded value was " +
              margin +
              (diff > 0 ? " lower." : " higher."),
      ),
      el(
        "small",
        "The solid mint line shows the recorded ending. Your guess is dashed in gold.",
      ),
    );
    const retry = el("button", "Try again");
    retry.onclick = () => {
      puzzle(article, c, d, reveal);
      article.querySelector("input").focus();
    };
    result.append(retry);
    const next = el("button", "Next mystery ↓");
    next.onclick = () => {
      const target = article.nextElementSibling;
      if (target) {
        target.tabIndex = -1;
        target.focus();
        target.scrollIntoView();
      } else document.getElementById("loadMore").click();
    };
    if (
      article.nextElementSibling ||
      !document.getElementById("loadMore").hidden
    )
      result.append(next);
    body.replaceWith(result);
    const full = el("div");
    article.append(full);
    reveal(full);
    h.focus({ preventScroll: true });
    if (h.getBoundingClientRect().bottom > innerHeight)
      h.scrollIntoView({ block: "center" });
  };
  paint();
}
