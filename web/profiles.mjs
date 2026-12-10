import { fields, releases, transfer, freezingDays } from "./comparisons.mjs";
// Data Drawer and The Feed both draw from the selected archive edition.
import { el, link } from "./shared.mjs";

const num = (v, d = 2) =>
  v.toLocaleString("en-CA", { maximumFractionDigits: d });
const months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const hour = (h) => (h % 12 || 12) + (h < 12 ? " am" : " pm");
function button(text, fn) {
  const b = el("button", text);
  b.type = "button";
  b.onclick = fn;
  return b;
}
function toggle(parent, names, change) {
  const group = el("div", null, "pfOptions");
  function set(i) {
    [...group.children].forEach((b, j) =>
      b.setAttribute("aria-pressed", String(i === j)),
    );
    change(i);
  }
  names.forEach((label, i) => group.append(button(label, () => set(i))));
  group.firstChild.setAttribute("aria-pressed", "true");
  group.lastChild.setAttribute("aria-pressed", "false");
  parent.append(group);
}
function bars(host, labels, values, format, highlight = []) {
  const max = Math.max(1, ...values);
  host.replaceChildren(
    ...labels.map((label, i) => {
      const row = el("div", null, "pfRow"),
        track = el("span"),
        fill = el("i");
      fill.style.width = (100 * values[i]) / max + "%";
      track.append(fill);
      if (highlight.includes(i)) row.classList.add("pfPick");
      row.append(el("span", label), track, el("b", format(values[i], i)));
      return row;
    }),
  );
}
export function monthValues(counts, year, daily) {
  return counts.map((v, j) =>
    daily ? v / new Date(Date.UTC(year, j + 1, 0)).getUTCDate() : v,
  );
}
function leaders(values) {
  const top = Math.max(...values);
  return values.flatMap((v, i) => (v === top ? [i] : []));
}

// Compare the full set of joint leaders, before display rounding.
export function changedMonths(points, profiles) {
  return profiles.flatMap((counts, i) => {
    const year = points[i][0].slice(0, 4);
    const raw = leaders(counts);
    const daily = leaders(monthValues(counts, +year, true));
    if (raw.join() === daily.join()) return [];
    const names = (list) => list.map((j) => months[j]).join(" and ");
    return [[i, year + " · " + names(raw) + " → " + names(daily)]];
  });
}

export function weekdayPeaks(profiles) {
  const frequencies = new Map();
  // Within one month every weekday hour has the same denominator.
  const peaks = profiles.map(([, totals]) => leaders(totals[0]));
  for (const group of peaks)
    for (const h of group) frequencies.set(h, (frequencies.get(h) || 0) + 1);
  const ranked = [...frequencies].sort((a, b) => b[1] - a[1] || a[0] - b[0]);
  const [typical, count] = ranked[0];
  return { typical, count, peaks };
}

function jumps(parent, summary, method, choices, select) {
  const details = el("details", null, "pfFind"),
    heading = el("summary", summary),
    list = el("div", null, "pfOptions");
  for (const [index, label] of choices) {
    list.append(
      button(label, () => {
        select(index);
        details.open = false;
        heading.focus();
      }),
    );
  }
  details.append(heading, el("p", method), list);
  parent.append(details);
}

function monthly(parent, d, select) {
  const title = el("strong"),
    rows = el("div"),
    note = el("p"),
    units = el("small");
  parent.append(title);
  let daily = false,
    index = 0;
  note.setAttribute("aria-live", "polite");
  toggle(parent, ["Month totals", "Per calendar day"], (v) => {
    daily = !!v;
    update(index);
  });
  const changes = changedMonths(d.points, d.profiles);
  jumps(
    parent,
    "Counting per day changes the top month in " +
      changes.length +
      " of " +
      d.points.length +
      " years",
    "For each year, compare the highest monthly count with the highest daily average. We include ties before rounding. Each arrow shows the change from monthly totals to daily averages. Pick a year and switch views.",
    changes,
    select,
  );
  parent.append(note, rows, units);
  function update(i) {
    index = i;
    const y = +d.points[i][0].slice(0, 4),
      counts = d.profiles[i];
    const values = monthValues(counts, y, daily);
    const top = Math.max(...values),
      winners = months.filter((_, j) => values[j] === top);
    title.textContent =
      "Ontario · " +
      y +
      " · " +
      (d.unit === "marriages" ? "Marriages" : "Live births");
    note.textContent =
      winners.join(" and ") +
      " had the highest " +
      (daily ? "daily average" : "monthly total") +
      ". " +
      (daily
        ? "Each month’s count is divided by its number of days."
        : "Switch to daily averages to give shorter months equal weight.");
    bars(rows, months, values, (v) => num(v, 1), leaders(values));
    units.textContent =
      (daily
        ? "Average " + d.unit + " per day"
        : "Registered " + d.unit + " by month") + ". Recent counts can change.";
  }
  return update;
}
function money(parent, d) {
  const title = el("strong"),
    rows = el("div"),
    note = el("p"),
    units = el("small");
  const labels = ["$1", "$2", "$5", "$10", "$20", "$50", "$100", "Higher"];
  parent.append(title);
  let mode = 0,
    index = 0;
  note.setAttribute("aria-live", "polite");
  toggle(parent, ["Count bills", "Count dollars"], (v) => {
    mode = v;
    update(index);
  });
  parent.append(note, rows, units);
  function update(i) {
    index = i;
    const [counts, values] = d.profiles[i],
      series = mode ? values : counts;
    title.textContent =
      "US currency · December 31, " + d.points[i][0].slice(0, 4);
    note.textContent =
      "The $100 bill made up about " +
      num((100 * counts[6]) / counts[8], 1) +
      "% of notes and " +
      num((100 * values[6]) / values[8], 1) +
      "% of their face value.";
    bars(rows, labels, series.slice(0, 8), (v) => num(v, 4), [6]);
    units.textContent =
      (mode ? "Billions of US dollars" : "Billions of notes") +
      ". Higher includes $500 to $10,000 notes. Each bar starts at zero. The Board rounds each figure separately.";
  }
  return update;
}
function bridge(parent, d, select) {
  const title = el("strong"),
    note = el("p"),
    picker = el("select"),
    label = el("label", "Inspect an hour "),
    read = el("strong"),
    key = el("small");
  for (let h = 0; h < 24; h++) picker.add(new Option(hour(h), String(h)));
  picker.value = "8";
  label.append(picker);
  parent.append(title);
  const { typical, count, peaks } = weekdayPeaks(d.profiles);
  const choices = peaks.flatMap((hours, i) =>
    hours.includes(typical)
      ? []
      : [[i, d.points[i][0] + " · " + hours.map(hour).join(" and ")]],
  );
  const example = peaks.findLastIndex((hours) => hours.includes(typical));
  choices.unshift([
    example,
    d.points[example][0] + " · " + hour(typical) + " example",
  ]);
  jumps(
    parent,
    hour(typical) +
      " was a weekday peak in " +
      count +
      " of " +
      peaks.length +
      " months",
    "We found the busiest weekday hour in each month, including ties. Try the latest month with a " +
      hour(typical) +
      " peak or pick any month when another hour beat it.",
    choices,
    (i) => {
      picker.value = String(i === example ? typical : peaks[i][0]);
      select(i);
      inspect();
    },
  );
  parent.append(note);
  const plots = ["Mon–Fri", "Sat–Sun"].map((name, j) => {
    const caption = el("b"),
      plot = el("div", null, "pfHours");
    plot.setAttribute("aria-hidden", "true");
    for (let h = 0; h < 24; h++) {
      const bar = el("i");
      bar.onclick = () => {
        picker.value = String(h);
        inspect();
      };
      plot.append(bar);
    }
    const axis = el("div", null, "pfAxis");
    for (const t of ["12 am", "6 am", "Noon", "6 pm"])
      axis.append(el("span", t));
    parent.append(caption, plot, axis);
    return { caption, plot, name };
  });
  parent.append(label, read, key);
  let averages = [];
  function inspect() {
    const h = +picker.value;
    plots.forEach(({ plot }) =>
      [...plot.children].forEach((b, j) =>
        b.classList.toggle("pfHour", h === j),
      ),
    );
    read.textContent =
      hour(h) +
      " to " +
      hour((h + 1) % 24) +
      " · " +
      num(averages[0][h], 1) +
      " on weekdays, " +
      num(averages[1][h], 1) +
      " on weekends";
  }
  read.setAttribute("aria-live", "polite");
  picker.onchange = inspect;
  return (i) => {
    const [days, totals] = d.profiles[i];
    averages = totals.map((hours, j) => hours.map((n) => n / days[j]));
    const max = Math.max(1, ...averages.flat());
    title.textContent = "A day on Fremont Bridge · " + d.points[i][0];
    note.textContent =
      "Average crossings per hour, Seattle time. Both strips use the same scale. Tap a bar or pick an hour below.";
    plots.forEach(({ caption, plot, name }, j) => {
      const peak = Math.max(...averages[j]),
        times = averages[j].flatMap((v, h) => (v === peak ? [hour(h)] : []));
      caption.textContent =
        name + " · peak " + times.join(", ") + " · " + num(peak, 1);
      [...plot.children].forEach((bar, h) => {
        bar.style.setProperty("--height", (100 * averages[j][h]) / max + "%");
        bar.title = hour(h) + " · " + num(averages[j][h], 1);
      });
    });
    key.textContent =
      "Both paths combined. Includes " +
      days[0] +
      " weekdays and " +
      days[1] +
      " weekend days with complete readings. A return trip can count twice.";
    inspect();
  };
}

// An orthographic sphere has a semicircular limb and an elliptical terminator.
// Size uses one fixed angular scale across every date. No photograph is implied.
export function sunlitPath(f) {
  if (f <= 0) return "";
  const edge = Math.abs(2 * f - 1);
  return (
    "M0 -1 A1 1 0 0 1 0 1 A" + edge + " 1 0 0 " + (f > 0.5 ? 1 : 0) + " 0 -1Z"
  );
}
function svg(tag, attrs) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
}
function disk(parent, label) {
  const col = el("div"),
    pic = svg("svg", { viewBox: "-62 -62 124 124", "aria-hidden": "true" }),
    group = svg("g", {}),
    lit = svg("path", { fill: "#fff2c6" }),
    day = el("b"),
    caption = el("span");
  group.append(
    svg("circle", {
      r: 1,
      fill: "#283854",
      stroke: "#889db9",
      "stroke-width": 0.012,
    }),
    lit,
  );
  pic.append(group);
  col.append(el("strong", label), pic, day, caption);
  parent.append(col);
  return (d, i) => {
    const [km, light, size, change] = d.profiles[i];
    const radius = size * 0.027;
    group.setAttribute(
      "transform",
      "scale(" + (change < 0 ? -radius : radius) + " " + radius + ")",
    );
    lit.setAttribute("d", sunlitPath(light / 100));
    day.textContent = d.points[i][0];
    caption.textContent = num(light) + "% lit · " + num(km) + " km";
  };
}
function moon(parent, d, select) {
  const pair = el("div", null, "pfPair"),
    active = disk(pair, "Selected day"),
    reference = disk(pair, "Far comparison"),
    source = el("p"),
    note = el("p"),
    date = el("input"),
    label = el("label", "Pick a date "),
    controls = el("div", null, "pfOptions");
  date.type = "date";
  date.min = d.points[0][0];
  date.max = d.points.at(-1)[0];
  date.onchange = () => {
    const i = d.points.findIndex(([t]) => t === date.value);
    if (i >= 0) select(i);
  };
  label.append(date);
  controls.append(
    button("Near and bright", () => select(d.near)),
    button("Far and bright", () => select(d.far)),
  );
  parent.append(
    el("strong", "The Moon on the same scale"),
    pair,
    note,
    label,
    controls,
    source,
    el(
      "small",
      "NASA calculations at 12:00 UTC from Earth’s centre. The shortcuts pick the closest and farthest samples at least 99.9% lit. These simplified disks show size and light. The tilt in your sky can differ.",
    ),
  );
  reference(d, d.far);
  return (i) => {
    const [, lit, size, change] = d.profiles[i],
      pct = 100 * (size / d.profiles[d.far][2] - 1);
    date.value = d.points[i][0];
    active(d, i);
    const year = date.value.slice(0, 4);
    if (d.pages?.[year])
      source.replaceChildren(
        link("NASA’s " + year + " Moon calculations", d.pages[year]),
      );
    const trend =
      change > 0
        ? "The lit fraction is increasing around noon UTC"
        : change < 0
          ? "The lit fraction is decreasing around noon UTC"
          : "Little change in the lit fraction around noon UTC";
    note.textContent =
      (lit === 0 ? "Dark disk" : lit === 100 ? "Full disk" : trend) +
      ". " +
      (Math.abs(pct) < 0.05
        ? "The two disks look equally wide."
        : "The selected disk looks " +
          num(Math.abs(pct), 1) +
          "% " +
          (pct > 0 ? "wider" : "narrower") +
          " than the comparison.");
  };
}
// Use counts from the exact edition behind the slider. One release can
// contribute far more pages than another, so never average percentages.
export function crawlReading(samples, id = "") {
  const selected = id ? samples.filter(([name]) => name === id) : samples;
  if (!selected.length) return null;
  const part = selected.reduce((sum, [, n]) => sum + n, 0);
  const total = selected.reduce((sum, [, , n]) => sum + n, 0);
  return {part, total, ratio: part / total};
}

function crawl(host, data, select, card) {
  const size = card.k === "websize";
  const picker = el("select");
  const field = el("label", "Look inside this year ");
  field.append(picker);
  const read = el("div");
  read.setAttribute("aria-live", "polite");
  const rate = el("select");
  host.append(field);
  if (size) {
    const speed = el("label", "Imagine opening ");
    for (const n of [1, 10, 100, 1000]) rate.add(new Option(num(n) + " per second", n));
    speed.append(rate);
    host.append(speed);
  }
  host.append(read, el("small", "The line or bars above use all included releases for each year. Change the year with the chart slider. The latest year may still be growing."));
  let samples;
  function render() {
    const {part, total, ratio} = crawlReading(samples, picker.value);
    if (size) {
      const days = ratio / Number(rate.value) / 86400;
      read.replaceChildren(
        el("strong", num(ratio, 0) + " " + data.name.toLowerCase() + (picker.value ? "" : " per crawl on average")),
        el("p", "At that speed, working around the clock would take about " +
          (days >= 365.25 ? num(days / 365.25, 1) + " years." : num(days, 1) + " days.")),
        el("small", picker.value ? "One release." : num(part, 0) + " counted across " + total + " releases. An address can appear again in a later release."),
      );
      return;
    }
    const unit = {webprotocol:"addresses", weblanguages:"page captures", webfetch:"fetch outcomes"}[card.k];
    const grid = el("div", null, "crawlDots");
    grid.setAttribute("aria-hidden", "true");
    const filled = Math.round(100 * ratio);
    for (let j = 0; j < 100; j++) grid.append(el("i", null, j < filled ? "filled" : ""));
    const approx = ratio > 0 && ratio < 0.1 ? " About 1 in " + num(1 / ratio, 0) + "." : "";
    const caption = data.name + " · " + num(100 * ratio, ratio < 0.001 ? 6 : 2) + "%";
    read.replaceChildren(el("strong", caption), grid,
      el("p", filled + " of 100 dots after rounding." + approx),
      el("small", num(part, 0) + " of " + num(total, 0) + " " + unit + ". " +
        (card.k === "weblanguages" ? "Language labels are automated guesses. " : "") +
        "This sample describes what Common Crawl encountered."));
  }
  picker.onchange = rate.onchange = render;
  return (i) => {
    samples = data.profiles[i];
    const year = data.points[i][0].slice(0, 4);
    picker.replaceChildren(new Option(year + " · all " + samples.length + " releases", ""),
      ...samples.map(([name]) => new Option(name, name)));
    render();
  };
}

// Keep the inset tied to the very same revision as the selected chart point.
function distribution(values, total) {
  const list = el("div", null, "shareRows");
  const high = Math.max(1, ...values.map(([, n]) => n));
  for (const [label, count] of values) {
    const item = el("div");
    const track = el("span", null, "shareTrack");
    const fill = el("span");
    fill.style.width = (100 * count / high) + "%";
    track.append(fill);
    item.append(el("span", label), el("b", num(count) +
      (total ? " · " + num(100 * count / total, 1) + "%" : "")), track);
    list.append(item);
  }
  return list;
}

function annualDetails(host, data, select, card) {
  const body = el("div");
  body.setAttribute("aria-live", "polite");
  host.append(body);
  return (i) => {
    const year = data.points[i][0].slice(0,4);
    const profile = data.profiles[i];
    if (card.k === "fireballs") {
      const months = profile.map((n,j) => [new Date(Date.UTC(2000,j,1)).toLocaleString("en-CA",
        {month:"long", timeZone:"UTC"}),n]);
      body.replaceChildren(el("strong", "Inside " + year + " · reports by month"),
        distribution(months), el("small", "Zero means no entry in this edition. Later months in a partial year can still be empty. Move the slider to compare another year."));
    } else if (card.k === "fcc") {
      const rows = Object.entries(profile).sort((a,b) => b[1] - a[1]);
      const total = rows.reduce((n, [,v]) => n+v, 0);
      body.replaceChildren(el("strong", "What people contacted the FCC about in " + year),
        el("p", num(total) + " submissions across the categories in the file."),
        distribution(rows,total), el("small", "Percentages use all these records. A missing category may have been unavailable that year. The current year can still change."));
    } else {
      const [filed, closed, merits, upheld, rate, relief] = profile;
      body.replaceChildren(el("strong", "Two different questions · US fiscal year " + year),
        el("p", "How often did GAO uphold a protest it decided on the merits? " +
          num(upheld) + " of " + num(merits) + " decisions (" + rate + "%)."),
        el("p", "How often did a protester get some relief? GAO reports " + relief +
          "% across closed protests. An agency can change course before GAO rules."),
        el("small", num(filed) + " cases filed and " + num(closed) +
          " closed, including cost claims and reconsiderations. Neither case total is the denominator for the two rates. Move the slider to change the fiscal year."));
    }
  };
}

export function profileView(card, data, select) {
  if (!data.profiles) return null;
  const create = {
    fireballs: annualDetails, fcc: annualDetails, gaobids: annualDetails,
    moonlight: moon,
    cropmaps: fields,
    freezing: freezingDays,
    gdprevisions: releases,
    websize: crawl, webprotocol: crawl, weblanguages: crawl, webfetch: crawl,
    webweight: transfer,
    ontariomonths: monthly,
    usnotes: money,
    fremont: bridge,
  }[card.k];
  if (!create) return null;
  const panel = el("section", null, "dateProfile pf-" + card.k);
  panel.setAttribute("aria-label", "Explore this reading");
  return { panel, update: create(panel, data, select, card) };
}
