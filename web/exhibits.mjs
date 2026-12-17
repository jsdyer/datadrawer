// Charts where the horizontal axis is a time of day or a location.
// Both entry points load the exact same saved edition and keep selections local.
import { destinations } from "./tools.mjs";
import { el, get, link } from "./shared.mjs";
const fmt = (v, n = 1) =>
  v.toLocaleString("en-CA", { maximumFractionDigits: n });
const months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const hour = (i) =>
  (Math.floor(i / 12) % 12 || 12) +
  ":" +
  String((i % 12) * 5).padStart(2, "0") +
  (i < 144 ? " am" : " pm");
const num = (s, def, min, max) =>
  s !== "" && Number.isInteger(+s) && +s >= min && +s <= max ? +s : def;
function btn(label, fn) {
  const b = el("button", label);
  b.type = "button";
  b.onclick = fn;
  return b;
}
function field(host, label, input) {
  const wrap = el("label", label + " ");
  wrap.append(input);
  host.append(wrap);
  return input;
}
function pick(host, label, options, initial, fn) {
  const s = el("select");
  for (const v of options) s.add(new Option(v, v));
  if (options.includes(initial)) s.value = initial;
  s.onchange = fn;
  return field(host, label, s);
}
function range(host, label, min, max, v, fn) {
  const s = el("input");
  s.type = "range";
  s.min = min;
  s.max = max;
  s.value = v;
  s.oninput = fn;
  return field(host, label, s);
}
function line(host, tag = "p", cls = "") {
  const n = el(tag, null, cls);
  host.append(n);
  return n;
}
function canvas(host, w, h) {
  const c = line(host, "canvas");
  c.width = w;
  c.height = h;
  c.setAttribute("aria-hidden", "true");
  return c.getContext("2d");
}
function animate(host, step, signal) {
  let timer;
  function stop() {
    clearInterval(timer);
    timer = null;
    b.textContent = "Play";
  }
  const b = btn("Play", () => {
    if (timer) return stop();
    b.textContent = "Pause";
    timer = setInterval(() => {
      if (
        !host.isConnected ||
        document.hidden ||
        signal?.aborted ||
        host.getBoundingClientRect().bottom < 0 ||
        host.getBoundingClientRect().top > innerHeight
      )
        return stop();
      step();
    }, 450);
  });
  host.append(b);
  signal?.addEventListener("abort", stop, { once: true });
}
export function interval([v, lo, hi]) {
  if (v === null) return "No published estimate";
  if (v === "0s") return "Small enough to round to zero";
  const bounds =
    lo <= v && v <= hi
      ? "95% interval " + fmt(lo) + "% to " + fmt(hi) + "%"
      : "Published interval does not bracket this estimate. Check the table.";
  return fmt(v) + "% · " + bounds;
}
function dayclock(host, data, state, change, signal) {
  host.append(
    el(
      "small",
      "Statistics Canada asked people aged 15 and up in the ten provinces about one day in 2022–23. Compare the estimated share doing the selected activity.",
    ),
  );
  const keys = Object.keys(data),
    all = "Total, 15 years and over, all persons";
  const group = pick(
    host,
    "People",
    keys,
    keys.includes(state[0]) ? state[0] : all,
    update,
  );
  group.options[keys.indexOf(all)].textContent = "Everyone aged 15 and up";
  const activities = Object.keys(data[all]);
  const activity = pick(
    host,
    "Activity",
    activities,
    activities.includes(state[1]) ? state[1] : "Sleep",
    update,
  );
  const title = line(host, "strong", "exBig");
  const time = range(
    host,
    "Time of day",
    0,
    287,
    num(state[2], 84, 0, 287),
    update,
  );
  const controls = line(host, "div", "exButtons");
  animate(
    controls,
    () => {
      time.value = (+time.value + 3) % 288;
      update();
    },
    signal,
  );
  for (const [name, i] of [
    ["Morning", 84],
    ["Noon", 144],
    ["Evening", 216],
    ["Midnight", 0],
  ])
    controls.append(
      btn(name, () => {
        time.value = i;
        update();
      }),
    );
  const pair = line(host, "div", "exPair");
  const panels = ["Weekdays", "Weekends"].map((day) => {
    const side = line(pair, "div");
    side.append(el("b", day));
    return {
      value: line(side, "strong"),
      ctx: canvas(side, 500, 320),
      note: line(side, "small"),
    };
  });
  host.append(
    el(
      "p",
      "Each panel shows 1,000 imaginary people. Coloured dots estimate how many reported this activity. Move in five-minute steps or play a day in quarter hours.",
    ),
  );
  const summary = line(host, "small");
  const clocks = link("Compare the clocks or guess the weekend share →", "./");
  host.append(clocks);
  function update() {
    const i = +time.value;
    const query = new URLSearchParams({people:group.value, activity:activity.value, slot:String(i)});
    clocks.href = new URL("./life-in-minutes/?" + query, import.meta.url).href;
    title.textContent = hour(i);
    time.setAttribute("aria-valuetext", hour(i));
    const days = data[group.value][activity.value];
    const values = days.map((day) => day[i][0]);
    panels.forEach(({ ctx, value, note }, j) => {
      const v = values[j],
        known = typeof v === "number",
        n = known ? Math.round(10 * v) : 0;
      value.textContent = known
        ? fmt(n, 0) + " in 1,000"
        : v === "0s"
          ? "Rounds to zero"
          : "Unavailable";
      note.textContent = interval(days[j][i]);
      ctx.clearRect(0, 0, 500, 320);
      if (!known) return;
      for (let k = 0; k < 1000; k++) {
        ctx.fillStyle = k < n ? (j ? "#a34513" : "#006e73") : "#d4dfe0";
        ctx.beginPath();
        ctx.arc(6 + (k % 40) * 12.5, 7 + Math.floor(k / 40) * 12.5, 4.8, 0, 7);
        ctx.fill();
      }
    });
    const diff = values[1] - values[0];
    summary.textContent = values.every((v) => typeof v === "number")
      ? Math.abs(diff) < 0.05
        ? "The displayed rates match."
        : "The weekend estimate is " +
          fmt(Math.abs(diff)) +
          " percentage points " +
          (diff > 0 ? "higher." : "lower.") +
          " This is a descriptive comparison."
      : "A missing estimate leaves its panel blank.";
    change([group.value, activity.value, time.value]);
  }
  update();
}
export function displacement(point, years) {
  return {
    up: (point.up * years) / 10,
    horizontal: (point.horizontal * years) / 10,
  };
}
function landmotion(host, data, state, change) {
  host.append(
    el(
      "small",
      "This model keeps the local rate constant. Move the years slider to see how small yearly movements add up.",
    ),
  );
  const towns = Object.keys(data);
  const place = pick(
    host,
    "Location",
    towns,
    towns.includes(state[0]) ? state[0] : "Churchill",
    update,
  );
  const duration = line(host, "strong", "exBig");
  const years = range(
    host,
    "Years at the same rate",
    0,
    100,
    num(state[1], 40, 0, 100),
    update,
  );
  const out = line(host, "p"),
    ctx = canvas(host, 620, 290),
    detail = line(host, "small"),
    src = line(host, "p");
  function update() {
    const pt = data[place.value],
      v = displacement(pt, +years.value);
    const max = Math.max(
      1,
      ...Object.values(data).flatMap((x) => [
        Math.abs(x.up) * 10,
        x.horizontal * 10,
      ]),
    );
    duration.textContent = years.value + " years in " + place.value;
    out.textContent =
      fmt(Math.abs(v.up)) +
      " cm vertically" +
      (v.up === 0 ? "" : v.up > 0 ? " up" : " down") +
      " and " +
      fmt(v.horizontal) +
      " cm horizontally.";
    ctx.clearRect(0, 0, 620, 290);
    ctx.fillStyle = "#22374c";
    ctx.font = "22px system-ui";
    ctx.fillText("Vertical change", 16, 30);
    ctx.fillText("Horizontal distance", 16, 166);
    for (const [value, y, col] of [
      [v.up, 83, "#9e421e"],
      [v.horizontal, 216, "#076576"],
    ]) {
      ctx.fillStyle = "#d3e2e6";
      ctx.fillRect(24, y - 22, 572, 44);
      ctx.fillStyle = col;
      ctx.fillRect(310, y - 22, (value / max) * 282, 44);
      ctx.fillStyle = "#203944";
      ctx.fillRect(309, y - 29, 2, 58);
      ctx.fillText("0", 301, y + 53);
      ctx.fillText(fmt(max) + " cm", 492, y + 53);
      if (y === 83) ctx.fillText("−" + fmt(max) + " cm", 24, y + 53);
    }
    detail.textContent =
      pt.lat +
      "°, " +
      pt.lon +
      "° · Model rates in millimetres per year. Vertical " +
      fmt(pt.up, 2) +
      ", horizontal speed " +
      fmt(pt.horizontal, 2) +
      ". The bars keep the same scale across places.";
    src.replaceChildren(
      link("Check these coordinates in the TRX response", pt.url),
    );
    change([place.value, years.value]);
  }
  update();
}
export function distances(coords) {
  let total = 0;
  return coords.map(([x, y], i) => {
    if (i) {
      const [a, b] = coords[i - 1],
        rad = Math.PI / 180;
      total +=
        12742 *
        Math.asin(
          Math.sqrt(
            Math.sin(((y - b) * rad) / 2) ** 2 +
              Math.cos(y * rad) *
                Math.cos(b * rad) *
                Math.sin(((x - a) * rad) / 2) ** 2,
          ),
        );
    }
    return total;
  });
}
function terrainlines(host, data, state, change) {
  const area = pick(host, "Cross section", Object.keys(data), state[0], update);
  const ctx = canvas(host, 660, 310),
    read = line(host, "strong");
  const at = range(
    host,
    "Position along the line",
    0,
    60,
    num(state[1], 30, 0, 60),
    update,
  );
  const summary = line(host, "p"),
    source = line(host, "p");
  function update() {
    const { coords, heights, url } = data[area.value],
      km = distances(coords),
      i = +at.value,
      z = heights[i];
    const vals = heights.filter((v) => v !== null),
      high = Math.max(...vals),
      low = Math.min(0, ...vals),
      span = Math.max(1, high - low);
    const x = (j) => 60 + j * 9.6,
      y = (v) => 258 - (220 * (v - low)) / span;
    ctx.clearRect(0, 0, 660, 310);
    ctx.font = "18px system-ui";
    ctx.fillStyle = "#153044";
    ctx.fillText(fmt(high, 0) + " m", 4, 23);
    ctx.fillText(fmt(low, 0) + " m", 4, 258);
    ctx.fillText("Start", 60, 296);
    ctx.fillText(fmt(km[60]) + " km", 543, 296);
    for (let j = 1; j < heights.length; j++) {
      if (heights[j] == null || heights[j - 1] == null) continue;
      ctx.beginPath();
      ctx.moveTo(x(j - 1), y(heights[j - 1]));
      ctx.lineTo(x(j), y(heights[j]));
      ctx.lineTo(x(j), 258);
      ctx.lineTo(x(j - 1), 258);
      ctx.closePath();
      ctx.fillStyle = "#b3d9cb";
      ctx.fill();
      ctx.beginPath();
      ctx.moveTo(x(j - 1), y(heights[j - 1]));
      ctx.lineTo(x(j), y(heights[j]));
      ctx.strokeStyle = "#00575d";
      ctx.lineWidth = 4;
      ctx.stroke();
    }
    ctx.fillStyle = "#a34513";
    ctx.fillRect(x(i) - 1, 28, 3, 237);
    if (z !== null) {
      ctx.beginPath();
      ctx.arc(x(i), y(z), 8, 0, 7);
      ctx.fill();
    }
    read.textContent =
      fmt(km[i]) +
      " km along · " +
      (z === null ? "No elevation" : fmt(z) + " m") +
      " · " +
      coords[i].join(", ") +
      " (longitude, latitude)";
    at.setAttribute("aria-valuetext", read.textContent);
    summary.textContent =
      "Highest sampled point " +
      fmt(high) +
      " m. The vertical scale changes with each cross section. Gaps have no reading.";
    source.replaceChildren(link("Check all 61 points at NRCan", url));
    change([area.value, at.value]);
  }
  ctx.canvas.onclick = (e) => {
    at.value = Math.round(
      ((e.offsetX * 660) / ctx.canvas.clientWidth - 60) / 9.6,
    );
    update();
  };
  update();
}
const tilts = [
  "Vertical, south",
  "Latitude tilt, south",
  "15° steeper, south",
  "15° flatter, south",
  "Two-axis tracking",
  "Horizontal",
];
export function solarValues(row, mode, kw) {
  return row.map((m) => m[mode] * kw);
}
function solarplaces(host, data, state, change) {
  const names = Object.keys(data);
  host.append(
    el(
      "small",
      names.length.toLocaleString("en-CA") +
        " entries in NRCan’s solar model. Type to narrow the first 100 matches. Compare monthly production in the order selected.",
    ),
  );
  const towns = ["Langley", "Halifax"].map((start, i) => {
    const input = el("input");
    input.type = "search";
    input.autocomplete = "off";
    input.placeholder = "Type a place";
    field(host, i ? "Compare with" : "Find a place", input);
    const select = pick(
      host,
      i ? "Second place" : "First place",
      [],
      null,
      update,
    );
    const refresh = (initial) => {
      const norm = (s) =>
        s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
      const q = norm(input.value.trim()),
        options = names.filter((n) => norm(n).includes(q));
      const visible = options.slice(0, 100);
      if (options.includes(initial) && !visible.includes(initial))
        visible.unshift(initial);
      select.replaceChildren(...visible.map((n) => new Option(n, n)));
      if (options.includes(initial)) select.value = initial;
    };
    refresh(
      names.includes(state[i])
        ? state[i]
        : names.find((n) => n.startsWith(start + " · ")),
    );
    input.oninput = () => {
      refresh();
      update();
    };
    return select;
  });
  const tilt = pick(
    host,
    "Panel angle",
    tilts,
    tilts[+state[2]] || tilts[1],
    update,
  );
  const kw = range(
    host,
    "Installed capacity in kilowatts",
    1,
    20,
    num(state[3], 5, 1, 20),
    update,
  );
  const title = line(host, "strong"),
    annual = line(host, "p"),
    chart = line(host, "div", "exSun");
  function update() {
    chart.replaceChildren();
    if (towns.some((s) => !s.value)) {
      title.textContent = "No matching place. Try part of the name.";
      annual.textContent = "";
      return;
    }
    const v = towns.map((s) =>
        solarValues(data[s.value], tilt.selectedIndex, +kw.value),
      ),
      max = Math.max(1, ...v.flatMap((a) => a.slice(0, 12)));
    title.textContent = kw.value + " kW system · modelled kWh";
    annual.textContent =
      towns
        .map(
          (s, i) =>
            s.value.split(" · ")[0] +
            " · " +
            fmt(v[i][12], 0) +
            " kWh per year",
        )
        .join(". ") + ".";
    months.forEach((month, j) => {
      const row = line(chart, "div");
      row.append(el("b", month));
      const bars = line(row, "div");
      v.forEach((a, i) => {
        const bar = line(bars, "i");
        bar.style.width = (100 * a[j]) / max + "%";
        bar.title = towns[i].value + " · " + fmt(a[j]) + " kWh";
      });
      row.append(el("span", fmt(v[0][j], 0) + " / " + fmt(v[1][j], 0)));
    });
    change([
      ...towns.map((s) => s.value),
      String(tilt.selectedIndex),
      kw.value,
    ]);
  }
  update();
}
function telescopeweek(host, data, state, change) {
  const weeks = Object.keys(data).sort(),
    week = pick(host, "Week starting in UTC", weeks, state[0], update);
  const title = line(host, "strong"),
    grid = line(host, "div", "exWeek"),
    read = line(host, "p");
  const at = range(
    host,
    "Inspect one of the 168 hours",
    0,
    167,
    num(state[1], 5, 0, 167),
    update,
  );
  const ids = line(host, "details"),
    src = line(host, "p");
  function update() {
    const { bins, count, url } = data[week.value],
      n = +at.value;
    const counts = bins.map((group) => Object.values(group).flat().length),
      max = Math.max(1, ...counts);
    title.textContent =
      fmt(count, 0) +
      " distinct observation IDs. Darker squares have more starts. Each row is one day, midnight to midnight UTC.";
    grid.replaceChildren();
    const stamp = (i) =>
      new Date(Date.parse(week.value) + i * 3600000)
        .toISOString()
        .slice(0, 13)
        .replace("T", " ") + ":00 UTC";
    for (let i = 0; i < 168; i++) {
      const cell = line(grid, "i");
      cell.style.backgroundColor =
        "rgba(0,78,103," + (0.06 + (0.94 * counts[i]) / max) + ")";
      cell.classList.toggle("exMark", i === n);
      cell.title = stamp(i) + " · " + counts[i];
      cell.onclick = () => {
        at.value = i;
        update();
      };
    }
    const samples = Object.entries(bins[n]);
    read.textContent =
      stamp(n) +
      " · " +
      (counts[n]
        ? samples.map(([k, v]) => k + " × " + v.length).join(", ")
        : "No matching starts");
    at.setAttribute("aria-valuetext", read.textContent);
    ids.replaceChildren(
      el("summary", "Observation IDs for this hour (" + counts[n] + ")"),
      el("p", Object.values(bins[n]).flat().join(", ") || "None"),
    );
    src.replaceChildren(link("Open the CADC query for this week (CSV)", url));
    change([week.value, at.value]);
  }
  update();
}
// The examples cover small areas. Scale longitude at the mean latitude for
// the drawing, and measure on a sphere independently of the drawing scale.
const radians = Math.PI / 180;
export function groundMetres([,, x, y], [,, u, v]) {
  const a = Math.sin((v - y) * radians / 2) ** 2 +
    Math.cos(y * radians) * Math.cos(v * radians) * Math.sin((u - x) * radians / 2) ** 2;
  return 12742000 * Math.asin(Math.min(1, Math.sqrt(a)));
}

function mapanchors(host, maps, state, change) {
  const names = Object.keys(maps);
  const map = pick(host, "Old map", names, names[num(state[0], 0, 0, names.length - 1)], () => setup([]));
  line(host).textContent = "Each dot is the same landmark in both pictures. The left follows the paper. On the right, north points up. Pick two dots and watch the direction from A to B change.";
  const controls = line(host, "div", "exButtons");
  const ctx = canvas(host, 960, 500);
  const read = line(host, "p");
  read.setAttribute("aria-live", "polite");
  const detail = line(host, "p");
  const links = line(host);
  let positions, a, b, next;
  function setup(initial) {
    const {points, page, library, data} = maps[map.value];
    const options = points.map((_, i) => String(i + 1));
    controls.replaceChildren();
    a = pick(controls, "Point A", options, initial[1], () => draw(a));
    b = pick(controls, "Point B", options, initial[2] || options.at(-1), () => draw(b));
    links.replaceChildren(link("See the map at " + library, page), " · ", link("Allmaps coordinates", data));
    next = a;
    draw(a);
  }
  function draw(changed) {
    const {points} = maps[map.value];
    if (a.value === b.value) {
      (changed === a ? b : a).selectedIndex = (changed.selectedIndex + 1) % points.length;
    }
    const i = a.selectedIndex, j = b.selectedIndex;
    const p = points[i], q = points[j];
    const c = Math.cos(radians * points.reduce((s, v) => s + v[3], 0) / points.length);
    ctx.fillStyle = "#102b40";
    ctx.fillRect(0, 0, 960, 500);
    positions = [];
    for (const side of [0, 1]) {
      const xy = points.map(([x,y,lon,lat]) => side ? [lon*c, -lat] : [x,y]);
      const xs = xy.map(v => v[0]), ys = xy.map(v => v[1]);
      const dx = Math.max(...xs) - Math.min(...xs), dy = Math.max(...ys) - Math.min(...ys);
      const scale = Math.min(370/dx, 330/dy);
      const dots = xy.map(([x,y]) => [
        side*480 + 240 + (x - Math.min(...xs) - dx/2)*scale,
        275 + (y - Math.min(...ys) - dy/2)*scale,
      ]);
      ctx.textAlign = "center";
      ctx.fillStyle = "#fff";
      ctx.font = "bold 41px sans-serif";
      ctx.fillText(side ? "North up ↑" : "On the sheet", side*480 + 240, 52);
      ctx.strokeStyle = "#7ddadd";
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(...dots[i]);
      ctx.lineTo(...dots[j]);
      ctx.stroke();
      dots.forEach(([x,y], index) => {
        positions.push({x,y,index});
        ctx.fillStyle = "#99dfe8";
        ctx.beginPath();
        ctx.arc(x,y,10,0,2*Math.PI);
        ctx.fill();
      });
      for (const index of [i,j]) {
        const [x,y] = dots[index];
        ctx.fillStyle = index === i ? "#ffcb70" : "#ffffff";
        ctx.beginPath();
        ctx.arc(x,y,14,0,2*Math.PI);
        ctx.fill();
        const label = index === i ? "A" : "B";
        const above = index === i ? y <= dots[j][1] : y < dots[i][1];
        const yText = y + (above ? -18 : 51);
        ctx.strokeStyle = "#102b40";
        ctx.strokeText(label,x,yText);
        ctx.fillText(label,x,yText);
      }
    }
    read.textContent = fmt(Math.hypot(p[0]-q[0],p[1]-q[1]),0) + " pixels apart on the scan · about " +
      fmt(groundMetres(p,q),0) + " metres apart on Earth in a straight line.";
    const direction = q[3] === p[3] ? "A and B are equally far north" : (q[3] > p[3] ? "B" : "A") + " is farther north";
    const coords = ([,,lon,lat]) => lat + ", " + lon;
    detail.textContent = direction + ". A (latitude, longitude) " + coords(p) + " · B " + coords(q) + ". Pick points above or tap dots to move A and B in turn.";
    change([names.indexOf(map.value),a.value,b.value]);
  }
  ctx.canvas.onclick = (event) => {
    const rect = ctx.canvas.getBoundingClientRect();
    const x = (event.clientX-rect.left)*960/rect.width, y = (event.clientY-rect.top)*500/rect.height;
    const distance = v => Math.hypot(v.x-x,v.y-y);
    const hit = positions.reduce((best,v) => distance(v) < distance(best) ? v : best);
    if (distance(hit) > 48) return;
    next.selectedIndex = hit.index;
    draw(next);
    next = next === a ? b : a;
  };
  setup(state);
}

function groupedInventory(panel, profile, [initial], remember, signal, period, id) {
  const config = {
    chinmuseums: { first: "Canada", pick: "Province or territory", capture: "CHIN's 2022–2023 study",
      total: (n, key) => fmt(n) + " institutions reviewed · " + key, source: "Open the CHIN source file" },
    chinclasses: { first: "English", pick: "Category label language", capture: "Nomenclature vocabulary",
      total: (n, key, item) => fmt(n) + " distinct classes across " + Object.keys(item.counts).length + " top categories",
      source: "Open the SPARQL results" },
    asrssamples: { first: "Bird or Animal Strike Reports", pick: "ASRS report set", capture: "Selected NASA database reports",
      total: (n, key, item) => fmt(n) + " selected reports by reported event year · NASA updated this set on " + item.updated,
      source: "Open the NASA report set (PDF)" },
    tcvehiclefile: { first: "Product category", pick: "Group recall campaigns by", capture: "Transport Canada 60-day file",
      total: (n, key, item) => fmt(n) + " distinct recall campaigns · updates in this file from " + item.first_update + " to " + item.last_update,
      source: "Open the Transport Canada source file" },
  }[id];
  const options = Object.keys(profile).sort((a, b) => a.localeCompare(b));
  panel.append(el("p", config.capture + " · captured " + period + " UTC"));
  const choice = pick(panel, config.pick, options, options.includes(initial) ? initial : config.first,
    () => { draw(); remember([choice.value]); });
  choice.setAttribute("aria-label", config.pick);
  if (id === "chinmuseums") {
    const provinces = { AB:"Alberta", BC:"British Columbia", MB:"Manitoba", NB:"New Brunswick",
      NL:"Newfoundland and Labrador", NS:"Nova Scotia", NT:"Northwest Territories", NU:"Nunavut",
      ON:"Ontario", PE:"Prince Edward Island", QC:"Quebec", SK:"Saskatchewan", YT:"Yukon" };
    for (const option of choice.options) option.text = provinces[option.value] || option.value;
  }
  const result = line(panel, "div", "exRouteing");
  result.setAttribute("aria-live", "polite");
  function draw() {
    const item = profile[choice.value];
    result.replaceChildren(el("p", config.total(item.total, choice.selectedOptions[0].text, item)));
    const list = el("ul");
    for (const [name, value] of Object.entries(item.counts).sort((a,b) => b[1]-a[1] || a[0].localeCompare(b[0]))) {
      const li = el("li"), meter = el("meter");
      meter.max = item.total;
      meter.value = value;
      meter.setAttribute("aria-hidden", "true");
      li.append(el("span", name), meter, el("strong", fmt(value)));
      list.append(li);
    }
    result.append(list, link(config.source, item.source));
  }
  draw();
}

function ukrouteing(panel, layers, [initial], remember, signal, period) {
  panel.append(el("p", "Inventory captured " + period + " UTC"));
  const all = "All layers";
  const select = pick(panel, "Chart layer", [all, ...Object.keys(layers)], initial, () => {
    draw();
    remember([select.value]);
  });
  const result = line(panel, "div", "exRouteing");
  result.setAttribute("aria-live", "polite");
  function draw() {
    const layer = layers[select.value];
    const counts = layer ? Object.entries(layer.types) : Object.entries(layers).map(([name, d]) => [name, d.count]);
    const total = counts.reduce((n, [, value]) => n + value, 0);
    const largest = Math.max(1, ...counts.map(([, value]) => value));
    result.replaceChildren(el("p", fmt(total) + " features · " + select.value));
    const list = el("ul");
    for (const [name, value] of counts.sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))) {
      const li = el("li"), bar = el("meter");
      bar.max = largest;
      bar.value = value;
      bar.setAttribute("aria-hidden", "true");
      li.append(el("span", name), bar, el("strong", fmt(value)));
      list.append(li);
    }
    result.append(list);
    if (layer) result.append(link("Open the UKHO layer count", layer.source));
  }
  draw();
}

export async function exhibit(host, d, g, signal, initial, onChange) {
  if (!document.querySelector("link[data-exhibits]")) {
    const css = el("link");
    css.rel = "stylesheet";
    css.dataset.exhibits = "";
    css.href = new URL("./exhibits.css", import.meta.url);
    document.head.append(css);
  }
  const url = new URL(
    "./data/" +
      encodeURIComponent(d.exhibit) +
      "/" +
      encodeURIComponent(d.archive),
    import.meta.url,
  ).href;
  const edition = (await get(url, { signal })).find(
    (v) => v.period === d.period && v.hash === d.hash,
  );
  if (!edition) throw Error("Selected edition missing");
  if (signal?.aborted) return;
  const panel = el("section", null, "exPanel"),
    footer = el("div", null, "exFoot");
  host.append(panel, footer);
  if (g.incomplete)
    panel.append(
      el(
        "strong",
        "The latest check was incomplete. Showing the last saved edition.",
      ),
    );
  const render = {
    chinmuseums: groupedInventory,
    chinclasses: groupedInventory,
    tcvehiclefile: groupedInventory,
    asrssamples: groupedInventory,
    ukrouteing,
    dayclock,
    solarplaces,
    landmotion,
    terrainlines,
    mapanchors,
    telescopeweek,
  }[d.exhibit];
  render(
    panel,
    edition.rows[0].profile,
    (initial || "").split("~"),
    (parts) => onChange(parts.join("~")),
    signal,
    d.period,
    d.exhibit,
  );
  footer.append(
    el("p", g.notes),
    link(g.publisher, g.url),
    " · ",
    link("Saved numbers", url),
  );
  if (d.feed) footer.append(" · ", link("Publisher download", d.feed));
  footer.append(
    el("small", g.credit + " Checked " + g.checked.slice(0, 10) + " UTC. "),
    link(g.terms, g.licence),
  );
  const more = line(footer, "div", "exButtons");
  for (const { title, path } of destinations(d.exhibit, "coverage"))
    more.append(link(title + " →", path));
}
