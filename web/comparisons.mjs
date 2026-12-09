// These controls read the same retained release as the point above them.
import { el, link } from "./shared.mjs";
const fmt = (v, n = 1) =>
  v.toLocaleString("en-CA", { maximumFractionDigits: n });
function add(p, tag, text, cls) {
  const n = el(tag, text, cls);
  p.append(n);
  return n;
}
function button(p, label, fn) {
  const b = add(p, "button", label);
  b.type = "button";
  b.onclick = fn;
  return b;
}
function slider(p, name, min, max, v, fn) {
  const s = add(add(p, "label", name + " "), "input");
  s.type = "range";
  s.min = min;
  s.max = max;
  s.value = v;
  s.oninput = fn;
  return s;
}
export function revision(a, b) {
  const n = Math.round((b - a) * 10) / 10;
  return !n
    ? "Unchanged at this precision"
    : fmt(Math.abs(n)) +
        " percentage point" +
        (Math.abs(n) === 1 ? "" : "s") +
        (n > 0 ? " higher" : " lower") +
        " than the first estimate";
}
export function releases(p, d) {
  const title = add(p, "strong"),
    text = add(p, "p");
  let path;
  const sliderEl = slider(p, "Move through releases", 1, 1, 1, update);
  const row = add(p, "div", null, "pfOptions");
  button(row, "First release", () => {
    sliderEl.value = 1;
    update();
  });
  button(row, "Latest available", () => {
    sliderEl.value = path.length;
    update();
  });
  const list = add(p, "div", null, "pfReleases");
  add(
    p,
    "small",
    "Real GDP measures economic output after adjusting for price changes. Each row estimates growth from the preceding quarter. Negative values mean output shrank. Pick another quarter in the main chart.",
  );
  function update() {
    const i = +sliderEl.value - 1,
      [date, v] = path[i];
    text.textContent =
      date +
      " · " +
      v.toFixed(1) +
      "% growth. " +
      (i ? revision(path[0][1], v) + "." : "First release.");
    sliderEl.setAttribute("aria-valuetext", text.textContent);
    Array.from(list.children).forEach((b, j) =>
      b.setAttribute("aria-pressed", String(i === j)),
    );
  }
  return (i) => {
    path = d.profiles[i];
    const t = d.points[i][0];
    title.textContent =
      t.slice(0, 4) +
      " Q" +
      Math.ceil(+t.slice(5, 7) / 3) +
      " · " +
      path.length +
      (path.length === 1
        ? " release so far"
        : " releases for the same quarter");
    sliderEl.max = path.length;
    sliderEl.value = path.length;
    sliderEl.disabled = path.length === 1;
    list.replaceChildren();
    const max = Math.max(0.1, ...path.map(([, v]) => Math.abs(v)));
    path.forEach(([date, v], j) => {
      const b = button(list, date, () => {
        sliderEl.value = j + 1;
        update();
      });
      const rail = add(b, "span"),
        bar = add(rail, "i");
      bar.style.width = Math.abs(v / max) * 50 + "%";
      bar.style.left = 50 + Math.min(0, v / max) * 50 + "%";
      if (v < 0) bar.style.background = "#b34a16";
      add(b, "b", v.toFixed(1) + "%");
    });
    update();
  };
}
export const seconds = (kb, kbps) => (kb * 1024 * 8) / (kbps * 1000);
function elapsed(s) {
  if (s < 1) return fmt(s * 1000, 0) + " ms";
  if (s < 59.5) return fmt(s) + " s";
  const n = Math.round(s);
  return (
    (n >= 3600 ? Math.floor(n / 3600) + " h " : "") +
    Math.floor((n % 3600) / 60) +
    " min " +
    (n % 60) +
    " s"
  );
}
export function transfer(p, d, select, card) {
  const title = add(p, "strong");
  const speed = add(add(p, "label", "Connection speed "), "select");
  for (const [v, name] of [
    [28.8, "28.8 kbps modem"],
    [53.2, "53.2 kbps dial-up"],
    [56, "56 kbps modem"],
    [1500, "1.5 Mbps DSL"],
    [25000, "25 Mbps"],
    [1000000, "1 Gbps fibre"],
    [3000000, "3 Gbps fibre"],
  ])
    speed.add(new Option(name, v));
  speed.value = "53.2";
  speed.onchange = update;
  let index;
  const list = add(p, "div", null, "pfTimes"),
    fig = add(p, "p");
  add(
    p,
    "small",
    "About 10%, 50% and 90% of tested pages transferred at most the sizes shown. Times assume a steady connection, 1,024 bytes per KB and no waiting or overhead. Actual pages need time to request files and render. The separate medians describe different distributions.",
  );
  p.append(
    link(
      "See HTTP Archive’s page weight report",
      "https://httparchive.org/reports/page-weight",
    ),
  );
  function update() {
    const m = d.profiles[index],
      sizes = m.bytesTotal;
    title.textContent =
      d.points[index][0] +
      " · " +
      (card.id.endsWith("-mobile") ? "mobile" : "desktop") +
      " · time to transfer the whole page";
    list.replaceChildren();
    sizes.forEach((v, i) => {
      const r = add(
        list,
        "div",
        ["Light · 10th", "Middle · 50th", "Heavy · 90th"][i] +
          " · " +
          fmt(v, 0) +
          " KB",
      );
      add(r, "b", elapsed(seconds(v, +speed.value)));
      const bar = add(r, "i");
      bar.style.width = (100 * v) / Math.max(1, sizes[2]) + "%";
    });
    fig.textContent =
      "Other medians in this crawl · " +
      fmt(m.reqTotal[1]) +
      " requests, " +
      fmt(m.bytesImg[1]) +
      " KB of images and " +
      fmt(m.bytesJs[1]) +
      " KB of JavaScript.";
  }
  return (i) => {
    index = i;
    update();
  };
}
export function centre([w, s, e, n], x, y) {
  return [w + ((x + 0.5) * (e - w)) / 96, n - ((y + 0.5) * (n - s)) / 96];
}
export function fields(p, d, select) {
  const bytes = d.profiles.map((v) => atob(v.grid));
  const title = add(p, "strong");
  add(
    p,
    "small",
    "We start near the centre at an example with changing colours when available. Tap the map or use the sliders to follow one location. North is up. The ring marks your selection. A change can also reflect a classification error.",
  );
  const wrap = add(p, "div", null, "pfMap"),
    map = add(wrap, "canvas"),
    marker = add(wrap, "i");
  map.width = map.height = 96;
  map.setAttribute("aria-hidden", "true");
  const ctx = map.getContext("2d");
  const x = slider(p, "West to east", 1, 96, 48, inspect),
    y = slider(p, "North to south", 1, 96, 48, inspect);
  const read = add(p, "p"),
    history = add(p, "div", null, "pfHistory"),
    caption = add(p, "p"),
    legend = add(p, "details");
  add(legend, "summary", "All map colours and sample counts");
  const entries = add(legend, "div");
  let index;
  // Start on an illustrative sample with the target class and a change.
  // Keep that position when switching years. Avoid implying it is typical.
  function example() {
    let best = Infinity;
    for (let j = 0; j < 9216; j++) {
      const codes = new Set(bytes.map((s) => s.charCodeAt(j)));
      if (codes.size < 2 || !codes.has(d.profiles[0].code)) continue;
      const dist = Math.hypot((j % 96) - 48, Math.floor(j / 96) - 48);
      if (dist < best) {
        best = dist;
        x.value = 1 + (j % 96);
        y.value = 1 + Math.floor(j / 96);
      }
    }
  }
  example();
  map.onclick = (e) => {
    const r = map.getBoundingClientRect();
    x.value = 1 + Math.floor(((e.clientX - r.left) * 96) / r.width);
    y.value = 1 + Math.floor(((e.clientY - r.top) * 96) / r.height);
    inspect();
  };
  function key(n, label, colour) {
    const sw = add(n, "i", null, "pfSwatch");
    sw.style.background = colour;
    n.append(label);
  }
  function inspect() {
    const a = x.value - 1,
      b = y.value - 1,
      pos = b * 96 + a;
    marker.style.left = (100 * (a + 0.5)) / 96 + "%";
    marker.style.top = (100 * (b + 0.5)) / 96 + "%";
    const [lon, lat] = centre(d.profiles[index].bounds, a, b);
    read.textContent =
      "Near " +
      lat.toFixed(4) +
      "° N, " +
      (-lon).toFixed(4) +
      "° W · selected sample by year";
    history.replaceChildren();
    d.profiles.forEach((m, i) => {
      const b = button(history, d.points[i][0].slice(0, 4) + " ", () =>
        select(i),
      );
      const [name, c] = m.classes[bytes[i].charCodeAt(pos)];
      key(b, name, c);
      b.setAttribute("aria-pressed", String(i === index));
    });
  }
  return (i) => {
    index = i;
    const m = d.profiles[i],
      [w, s, e, n] = m.bounds,
      counts = new Map();
    title.textContent = m.name + " · " + d.points[i][0].slice(0, 4);
    wrap.style.aspectRatio = String(
      ((e - w) * Math.cos(((s + n) * Math.PI) / 360)) / (n - s),
    );
    for (let j = 0; j < 9216; j++) {
      const code = bytes[i].charCodeAt(j);
      ctx.fillStyle = m.classes[code][1];
      ctx.fillRect(j % 96, Math.floor(j / 96), 1, 1);
      counts.set(code, (counts.get(code) || 0) + 1);
    }
    const [name, c] = m.classes[m.code];
    caption.replaceChildren();
    key(
      caption,
      name +
        " · " +
        fmt(counts.get(m.code) || 0, 0) +
        " of 9,216 sample points. Each square represents one sampled classification.",
    );
    entries.replaceChildren();
    for (const [code, count] of [...counts].sort((a, b) => b[1] - a[1])) {
      const [name, c] = m.classes[code];
      key(add(entries, "div"), name + " · " + fmt(count, 0), c);
    }
    entries.append(link("Agriculture Canada class list (CSV)", m.legend));
    inspect();
  };
}

export function temperatureBand([low, high]) {
  if (low === null || high === null) return 3;
  return low < 0 && high > 0 ? 1 : high <= 0 ? 0 : 2;
}
export function freezingDays(p, d) {
  const palette = ["#254d88", "#c74819", "#82c5a7", "#cccfd3"];
  const names = [
    "High at or below zero",
    "Below and above zero",
    "Low at or above zero with a positive high",
    "Missing low or high",
  ];
  const title = add(p, "strong");
  add(
    p,
    "small",
    "Each row is a month. The orange days went both below and above freezing. Pick a square or slide through the days to read the air temperatures.",
  );
  const grid = add(p, "div", null, "pfFrost");
  const at = slider(p, "Day of year", 1, 365, 1, inspect);
  const read = add(p, "strong"),
    flags = add(p, "small"),
    legend = add(p, "div");
  let series, dates;
  function inspect() {
    const i = at.value - 1,
      [lo, hi, f, g] = series[i];
    const deg = (v) => (v === null ? "missing" : v.toFixed(1) + " °C");
    read.textContent = dates[i] + " · low " + deg(lo) + " · high " + deg(hi);
    flags.textContent =
      names[temperatureBand(series[i])] +
      (f ? " · low flag " + f : "") +
      (g ? " · high flag " + g : "");
    at.setAttribute("aria-valuetext", read.textContent);
    grid.querySelector(".chosen")?.classList.remove("chosen");
    grid.querySelectorAll("i")[i].classList.add("chosen");
  }
  return (i) => {
    const year = +d.points[i][0].slice(0, 4);
    series = d.profiles[i];
    title.textContent =
      d.name +
      " · " +
      year +
      " · " +
      d.points[i][1] +
      " days on both sides of zero";
    at.max = series.length;
    dates = series.map((_, j) =>
      new Date(Date.UTC(year, 0, j + 1)).toISOString().slice(0, 10),
    );
    grid.replaceChildren();
    legend.replaceChildren();
    let month;
    const counts = palette.map(() => 0);
    series.forEach((pair, j) => {
      if (dates[j].endsWith("-01")) {
        month = add(grid, "div");
        add(
          month,
          "b",
          "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ")[
            +dates[j].slice(5, 7) - 1
          ],
        );
      }
      const band = temperatureBand(pair),
        cell = add(month, "i");
      counts[band]++;
      cell.style.background = palette[band];
      cell.title = dates[j] + " · " + names[band];
      cell.onclick = () => {
        at.value = j + 1;
        inspect();
      };
    });
    counts.forEach((v, j) => {
      const row = add(legend, "div");
      add(row, "i", null, "pfSwatch").style.background = palette[j];
      row.append(names[j] + " · " + v);
    });
    inspect();
  };
}
