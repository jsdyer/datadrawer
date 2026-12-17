import {
  byActivity,
  category,
  compare,
  duration,
  hour,
  intervalStatus,
  levels,
  readings,
} from "./model.mjs";

const $ = (id) => document.getElementById(id);
const text = (id, value) => {
  $(id).textContent = value;
};
const query = new URLSearchParams(location.search);
const view = ["minutes", "alone"].includes(query.get("view"))
  ? query.get("view")
  : "clock";
const key = { clock: "dayclock", minutes: "dayminutes", alone: "socialtime" }[
  view
];
const people = {
  "Total, 15 years and over, all persons": "Everyone aged 15+",
  "Total, 15 years and over": "Ages 15+",
  "Total, weekdays and weekends": "All days",
  "Total, all persons": "All genders",
};
function fill(id, values, selected, onChange) {
  const menu = $(id);
  menu.replaceChildren();
  for (const value of new Set(values))
    menu.add(new Option(people[value] || value, value));
  if (values.includes(selected)) menu.value = selected;
  menu.onchange = onChange;
}
function share(params, drawer) {
  $("share").href = "?" + new URLSearchParams(params);
  $("drawer").href =
    "../?" + new URLSearchParams(drawer) + (drawer.drawer ? "#explore" : "");
}
function download(rows) {
  const csv = rows
    .map((row) =>
      row
        .map((v) => '"' + String(v ?? "").replaceAll('"', '""') + '"')
        .join(","),
    )
    .join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([csv], { type: "text/csv;charset=utf-8" }),
  );
  a.download = key + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}
const describe = {
  Sleep: "Sleep includes relaxing, bed rest and insomnia.",
  "Personal care and eating":
    "Includes personal hygiene, eating and drinking, and breaks from work or study.",
  "Personal care":
    "Includes personal hygiene and care received from another household member.",
  Eating: "Includes eating, drinking and breaks from work or study.",
  Transportation:
    "Covers all modes of travel, including walking, cycling, driving and taking transit.",
  "Paid work, studying or learning":
    "Includes job searches, school and homework. Breaks are counted separately.",
  "Unpaid domestic and care work":
    "Includes housework, shopping and care for family or household members.",
  "Unpaid care": "Covers care for household or family members of any age.",
  "Unpaid domestic work":
    "Includes housework and shopping for the household or family.",
  "Socializing and leisure":
    "Includes communication, sport, hobbies, technology use and watching TV.",
  Socializing:
    "Includes both in-person conversations and communication through technology.",
  "Active leisure":
    "Includes sports, technology use, hobbies and activities like visiting a museum.",
  "Passive leisure":
    "Includes reading, watching videos or TV, and listening to music or radio.",
  "Other activities":
    "Includes community events, volunteering, help for other households and unknown activities.",
};

// The hands read time on a 12-hour face. The outer arc, independent of the
// hands, encodes the published share of people.
function dial(id) {
  const host = $(id);
  const ticks = Array.from(
    { length: 60 },
    (_, i) =>
      '<path d="M0 -65V-' +
      (i % 5 ? 62 : 57) +
      '" transform="rotate(' +
      6 * i +
      ')" stroke-width="' +
      (i % 5 ? 1 : 2) +
      '"/>',
  ).join("");
  host.innerHTML =
    '<svg viewBox="-84 -84 168 168" aria-hidden="true" stroke="currentColor" fill="none">' +
    '<circle r="75" stroke="#ffffff21" stroke-width="9"/>' +
    '<circle class="share" r="75" stroke-width="9" pathLength="100" transform="rotate(-90)"/>' +
    '<g opacity=".7">' +
    ticks +
    '</g><g stroke-linecap="round">' +
    '<path d="M0 4V-32" stroke-width="6"/><path d="M0 6V-50" stroke-width="3"/></g>' +
    '<circle r="5" fill="white"/></svg>';
  const hands = host.querySelectorAll("g:last-of-type path");
  const arc = host.querySelector(".share");
  return (slot, value) => {
    hands[0].setAttribute("transform", "rotate(" + slot * 2.5 + ")");
    hands[1].setAttribute("transform", "rotate(" + slot * 30 + ")");
    arc.setAttribute(
      "stroke-dasharray",
      (Number.isFinite(value) ? value : 0) + " 100",
    );
  };
}

function traces(days) {
  const maximum = Math.max(
    5,
    5 *
      Math.ceil(
        Math.max(
          ...days
            .flat()
            .map((r) => r[0])
            .filter(Number.isFinite),
        ) / 5,
      ),
  );
  const paths = days.map((day, i) => {
    let path = "",
      command = "M";
    day.forEach(([v], slot) => {
      if (!Number.isFinite(v)) {
        command = "M";
        return;
      }
      path +=
        command +
        ((864 * slot) / 287).toFixed(1) +
        " " +
        (89 - (84 * v) / maximum).toFixed(2);
      command = "L";
    });
    return (
      '<path d="' +
      path +
      '" stroke="' +
      (i ? "#ffc56f" : "#62edda") +
      '" stroke-width="2.8" fill="none"/>'
    );
  });
  $("chart").innerHTML =
    '<path stroke="#ffffff35" d="M0 5H864M0 47H864M0 89H864"/>' +
    paths.join("") +
    '<path id="needle" d="M0 0V94" stroke="white" stroke-width="2"/>';
  text(
    "scale",
    "Scale 0–" +
      maximum +
      "% · Gaps mark unavailable or rounded-to-zero shares.",
  );
}

function clocks(record) {
  const data = record.rows[0].profile;
  const faces = [dial("dial0"), dial("dial1")];
  let days,
    available,
    timer,
    guessing = false;
  let slot =
    /^\d{1,3}$/.test(query.get("slot")) && +query.get("slot") < 288
      ? +query.get("slot")
      : 96;
  function stop() {
    clearInterval(timer);
    timer = null;
    text("play", "Play day");
  }
  function draw(i, guess) {
    slot = (i + 288) % 288;
    const activity = $("activity").value;
    const group = $("people").value;
    const data = days.map((day) => day[slot]);
    const [a, b] = data.map((row) => row[0]);
    text("face", hour(slot));
    text("interval", "through " + hour(slot, 4));
    text("question", activity + " · " + (people[group] || group));
    text("meaning", "2022–23 Time Use Survey · " + describe[activity]);
    $("game-panel").hidden = !guessing;
    $("timeline").hidden =
      $("scale").hidden =
      $("play").parentElement.hidden =
        guessing;
    $("prev").disabled = $("next").disabled = guessing;
    text("game", guessing ? "Cancel guess" : "Guess the weekend");
    $("range").value = slot;
    $("range").setAttribute("aria-valuetext", hour(slot));
    $("needle").setAttribute(
      "transform",
      "translate(" + (864 * slot) / 287 + " 0)",
    );
    data.forEach(([value, low, high], day) => {
      const hidden = guessing && day === 1;
      const known = Number.isFinite(value);
      faces[day](slot, hidden ? null : value);
      $("v" + day).classList.toggle("missing", !hidden && !known);
      text(
        "v" + day,
        hidden
          ? "?"
          : known
            ? value + "%"
            : value === "0s"
              ? "Rounds to zero"
              : "Unavailable",
      );
      const status = intervalStatus([value, low, high]);
      text(
        "ci" + day,
        hidden
          ? "Your guess"
          : !known
            ? ""
            : status || "95% range " + low + "–" + high + "%",
      );
    });
    const diff = Math.round((b - a) * 10) / 10;
    const unit = (n) => (n === 1 ? " percentage point" : " percentage points");
    let summary = ![a, b].every(Number.isFinite)
      ? "We need both percentages to compare. Try another time or pick “Largest gap”."
      : diff === 0
        ? "Both survey estimates are the same."
        : "The weekend estimate is " +
          Math.abs(diff) +
          unit(Math.abs(diff)) +
          (diff > 0 ? " higher." : " lower.");
    if (Number.isFinite(guess)) {
      const error = Math.abs(Math.round((guess - b) * 10) / 10);
      summary =
        "You guessed " +
        guess +
        "%. " +
        (error ? "Off by " + error + unit(error) + "." : "Exactly right!") +
        " " +
        summary;
    }
    text("diff", guessing ? "" : summary);
    const drawer = {
      card: "canada-day",
      at: [group, activity, slot].join("~"),
    };
    share({ people: group, activity, slot }, drawer);
    $("dots").href = $("drawer").href;
    $("drawer").textContent = "See this as 1,000 dots →";
  }
  function reset() {
    stop();
    guessing = false;
    const activities = data[$("people").value];
    const options = Object.keys(activities).filter(
      (a) => compare(activities[a]).paired.length,
    );
    const requested = $("activity").value || query.get("activity");
    fill("activity", options, requested, reset);
    $("fallback").hidden =
      !Object.hasOwn(activities, requested) || options.includes(requested);
    if (!$("fallback").hidden) {
      text(
        "fallback",
        requested +
          " has no published weekday and weekend pairs for this group. Showing " +
          $("activity").value +
          " instead.",
      );
    }
    days = activities[$("activity").value];
    available = compare(days);
    traces(days);
    draw(slot);
  }
  function surprise() {
    stop();
    const choices = available.paired.filter((i) => i !== slot);
    draw(choices[Math.floor(Math.random() * choices.length)] ?? slot);
  }
  fill("people", Object.keys(data), query.get("people"), reset);
  reset();
  $("range").oninput = (e) => {
    stop();
    draw(+e.target.value);
  };
  $("prev").onclick = () => {
    stop();
    draw(slot - 1);
  };
  $("next").onclick = () => {
    stop();
    draw(slot + 1);
  };
  $("biggest").onclick = () => {
    stop();
    draw(available.largest);
  };
  $("surprise").onclick = surprise;
  $("play").onclick = () => {
    if (timer) return stop();
    if (slot === 287) draw(0);
    text("play", "Pause");
    timer = setInterval(() => {
      draw(slot + 1);
      if (slot === 287) stop();
    }, 150);
  };
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stop();
  });
  $("guess").oninput = () => text("pick", $("guess").value + "%");
  $("game").onclick = () => {
    if (guessing) {
      guessing = false;
      draw(slot);
      return;
    }
    guessing = true;
    $("guess").value = 50;
    $("guess").oninput();
    surprise();
    $("guess").focus();
  };
  $("reveal").onclick = () => {
    guessing = false;
    draw(slot, +$("guess").value);
    $("diff").focus();
  };
  const exportCell = (cell) => {
    const status = intervalStatus(cell);
    return [
      Number.isFinite(cell[0]) ? cell[0] : null,
      status ? null : cell[1],
      status ? null : cell[2],
      status,
    ];
  };
  $("csv").onclick = () =>
    download([
      [
        "Table",
        "Survey",
        "Group",
        "Activity",
        "Start (HH:mm)",
        "Weekday %",
        "Low 95",
        "High 95",
        "Weekday status",
        "Weekend %",
        "Low 95",
        "High 95",
        "Weekend status",
      ],
      ...days[0].map((a, i) => [
        "45-10-0105-01",
        "2022–23",
        $("people").value,
        $("activity").value,
        String(Math.floor(i / 12)).padStart(2, "0") +
          ":" +
          String(5 * (i % 12)).padStart(2, "0"),
        ...exportCell(a),
        ...exportCell(days[1][i]),
      ]),
    ]);
}

const simple = {
  12: "Household work",
  13: "Care of children under 18",
  14: "Care of adults",
  17: "Other unpaid help and volunteering",
  18: "Civic, religious or community events",
  22: "Arts, hobbies, leisure or writing",
  25: "Reading, music or radio",
};
const flags = {
  E: "Use with caution",
  F: "Too unreliable to publish",
  x: "Suppressed",
  "..": "Unavailable",
  "0s": "Rounded to zero",
};
const status = (row) => flags[row.flag] || "";
function bars(rows, chosen, onChoose) {
  const social = view === "alone";
  const host = $(social ? "history" : "rank");
  const max = Math.max(1, ...rows.map((r) => r.value));
  const buttons = rows.map((row) => {
    const button = document.createElement("button");
    const label = document.createElement("span");
    const bar = document.createElement("i");
    const fill = document.createElement("span");
    const number = document.createElement("strong");
    label.textContent = social
      ? row.year
      : simple[category(row)] || row.activity;
    number.textContent =
      (row.flag === "0s" ? "≈0m" : duration(row.value)) +
      (row.flag === "E" ? " E" : "");
    fill.style.width = (100 * (row.value ?? 0)) / max + "%";
    bar.append(fill);
    button.append(label, bar, number);
    button.onclick = () => {
      buttons.forEach((b) =>
        b.setAttribute("aria-pressed", String(b === button)),
      );
      const main = row.value === null ? null : row.value + " minutes per day";
      const ci = [row.lo, row.hi].every(Number.isFinite)
        ? "95% confidence interval " + row.lo + "–" + row.hi + " min"
        : "";
      text(
        social ? "point" : "reading",
        [row.year, row.name, main, ci, status(row), row.vector]
          .filter(Boolean)
          .join(" · "),
      );
      onChoose(row);
    };
    return button;
  });
  host.replaceChildren(...buttons);
  buttons[Math.max(0, rows.indexOf(chosen))].onclick();
  const fields = [
    "year",
    "geo",
    "age",
    ...(social ? ["day"] : ["gender", "activity"]),
    "value",
    "lo",
    "hi",
    "flag",
    "vector",
  ];
  $("csv").onclick = () =>
    download([
      [
        "Table",
        ...fields.slice(0, -5),
        "Minutes per day",
        "Low 95 min",
        "High 95 min",
        "Status",
        "Vector",
      ],
      ...rows.map((r) => [
        social ? "45-10-0110-01" : "45-10-0104-01",
        ...fields.map((field) => r[field]),
      ]),
    ]);
}
function measures(records, meta) {
  const social = view === "alone";
  const all = records.flatMap((record) =>
    record.rows.map((row) => ({ ...row, year: record.period.slice(0, 4) })),
  );
  const first =
    all.find((r) => r.id === query.get("id")) ||
    all.find((r) => r.id === meta.default);
  let selected = social
    ? query.get("year") || all.at(-1).year
    : category(first);
  const menus = social
    ? { where: "geo", years: "age", day: "day" }
    : { region: "geo", age: "age", gender: "gender" };
  for (const [id, field] of Object.entries(menus)) {
    const values = [...new Set(all.map((r) => r[field]))];
    const rank = (v) => (v.startsWith("Total,") || v === "Canada" ? 0 : 1);
    values.sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
    fill(id, values, first[field], update);
  }
  if (!social) {
    for (const [code, parts] of Object.entries(levels)) {
      if (code === "all") continue;
      $("level").add(
        new Option(all.find((r) => category(r) === +code).activity, code),
      );
      if (parts.includes(selected)) $("level").value = code;
    }
    $("level").onchange = update;
  }
  function update() {
    const choice = Object.fromEntries(
      Object.entries(menus).map(([id, field]) => [field, $(id).value]),
    );
    if (!social) {
      const rows = byActivity(all, choice, $("level").value);
      bars(
        rows,
        rows.find((r) => category(r) === selected),
        (row) => {
          selected = category(row);
          share({ view, id: row.id }, { drawer: key, id: row.id });
        },
      );
      return;
    }
    const rows = all.filter(
      (r) =>
        r.geo === choice.geo && r.age === choice.age && r.day === choice.day,
    );
    if (
      rows.length !== records.length ||
      new Set(rows.map((r) => r.id)).size !== 1
    )
      throw Error("Survey coverage changed");
    const start = rows[0],
      end = rows.at(-1);
    const diff = end.value - start.value;
    const message = ![start.value, end.value].every(Number.isFinite)
      ? "A full comparison is unavailable."
      : diff === 0
        ? "The two published averages are equal."
        : Math.abs(diff) +
          " minutes " +
          (diff > 0 ? "more" : "less") +
          " alone per day.";
    text(
      "trajectory",
      start.year +
        " to " +
        end.year +
        " · " +
        message +
        ([start, end].some((r) => r.flag === "E") ? " Use with caution." : ""),
    );
    bars(rows, rows.find((r) => r.year === selected) || end, (row) => {
      selected = row.year;
      share(
        { view, id: row.id, year: row.year },
        { drawer: key, id: row.id, to: row.year + "-01" },
      );
    });
  }
  update();
}
async function start() {
  $("show-" + view).setAttribute("aria-current", "page");
  if (view !== "clock") {
    document.title =
      $("show-" + view).textContent +
      " in Canada | Life in Minutes · Data Drawer";
    text(
      "intro",
      view === "minutes"
        ? "Compare daily routines by age, gender and region. Pick an activity group to see the time spent on its parts."
        : "How much of the day did people spend by themselves? Compare weekdays and weekends across seven Canadian surveys.",
    );
  }
  const load = async (file) => {
    const response = await fetch("../data/" + key + "/" + file);
    if (!response.ok) throw Error("Archive request failed");
    return response.json();
  };
  const [meta, index] = await Promise.all([
    load("about.json"),
    load("index.json"),
  ]);
  const periods = Object.keys(index.latest).sort();
  const active =
    view === "clock"
      ? { [periods.at(-1)]: index.latest[periods.at(-1)] }
      : index.latest;
  const names = [...new Set(Object.values(active).map((r) => r.file))];
  const files = Object.fromEntries(
    await Promise.all(names.map(async (file) => [file, await load(file)])),
  );
  const records = readings(active, files);
  if (records.length < meta.minimum_periods)
    throw Error("Incomplete survey coverage");
  if (view === "clock") clocks(records[0]);
  else measures(records, meta);
  $("official").href = meta.url;
  $("zip").href = meta.feed;
  const source =
    meta.attribution ||
    "Adapted from Statistics Canada, " +
      meta.stat_product +
      ". This does not constitute an endorsement by Statistics Canada of this product.";
  text(
    "credit",
    source +
      " Checked " +
      index.checked.slice(0, 10) +
      "." +
      (index.errors?.length
        ? " The latest refresh reported a problem. Showing saved readings."
        : ""),
  );
  $("loading").hidden = true;
  $(view).hidden = $("sources").hidden = false;
}
start().catch((error) => {
  console.error(error);
  text(
    "loading",
    "We couldn’t verify the saved survey records. Reload to try again or return to Data Drawer.",
  );
});
