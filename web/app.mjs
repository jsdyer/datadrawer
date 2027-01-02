import { totals, totalsCSV } from "./nz-decades.mjs";
import { receiptLink } from "./cpi-receipt.mjs";
import { exhibits as exhibitLinks } from "./routes.mjs";
import { calendar, setupTrails } from "./trails.mjs";
import { destinations, visitMeasures } from "./tools.mjs";
import { updates, credit, verification } from "./updates.mjs";
import { discover, monthFor, yearOnly } from "./discover.mjs";
import {
  $,
  el,
  link,
  get,
  select,
  query,
  state,
  fail,
  status,
  stamp,
  fmt,
  fold,
  download,
  svg,
} from "./shared.mjs";
import { latest, match, delta, changed, csv, stationStanding } from "./model.mjs";
async function start() {
  setupTrails();
  const reveal = () => {
    if (location.hash === "#before") $("before").open = true;
  };
  reveal();
  window.addEventListener("hashchange", reveal);
  const s = await get("./data/status.json"),
    p = query();
  // The question archive is optional. A missed download must not block ordinary charts.
  let games = [];
  function questions() {
    const terms = fold($("search").value)
        .split(/[^a-z0-9]+/)
        .filter(Boolean),
      scope = $("scope").value,
      box = $("askDrawer");
    box.replaceChildren();
    if (terms.length || scope) {
      for (const r of games) {
        if (scope && scope !== r.k) continue;
        const text = fold(
          [
            r.title,
            r.question,
            r.fact,
            r.publisher,
            s.drawers[r.k]?.keywords,
          ].join(" "),
        );
        if (!terms.every((t) => text.includes(t))) continue;
        box.append(link(r.question, "./yearbook/?play=" + r.slug + "#guess"));
        if (box.children.length === 2) break;
      }
    }
    box.hidden = !box.childElementCount;
    if (!box.hidden) box.prepend(el("strong", "Try a question"));
  }
  document.addEventListener("drawersearch", questions);
  $("scope").addEventListener("change", questions);
  document.addEventListener("chartchange", () => {
    questions();
    moreYears();
  });
  get("./endings.json")
    .then((rows) => {
      games = rows;
      questions();
      moreYears();
    })
    .catch(() => {});
  function moreYears() {
    const box = $("moreYears"),
      u = new URLSearchParams(location.search),
      key = u.get("drawer"),
      m = s.drawers[key];
    box.replaceChildren();
    box.hidden = true;
    if (m?.period !== "year" || key === "nzdecades" || m.categorical || !u.get("from") || !u.get("to"))
      return;
    const dates = new URLSearchParams({
      first: u.get("from").slice(0, 4),
      last: u.get("to").slice(0, 4),
    });
    box.append(
      link("What else changed in these years?", "./yearbook/?" + dates),
    );
    if (["mobile", "phones", "broadband"].includes(key))
      box.append(
        link(
          "Compare mobile, landlines and broadband",
          "./yearbook/?" +
            new URLSearchParams({
              place: u.get("id"),
              at: u.get("to").slice(0, 4),
            }) +
            "#phones",
        ),
      );
    const r = games.find((r) => r.k === key && r.id === u.get("id"));
    if (r)
      box.append(
        link(
          "Guess the ending · " + r.title,
          "./yearbook/?play=" + r.slug + "#guess",
        ),
        link("Read the finding", "/facts/data-drawer/#drawer-" + r.slug),
      );
    box.hidden = false;
  }
  status(s);
  updates(s);
  const order = [
    ...new Set([
      "jobbank",
      "licences",
      "provincialland",
      "parkingspaces",
      "checkpointtime",
      "dropday",
      "webeditions",
      ...Object.keys(s.drawers),
    ]),
  ].filter((k) => s.drawers[k]?.periods);
  let k,
    d,
    base,
    index,
    editions = [],
    names = new Map(),
    serial = 0,
    limit = 35,
    displayed = [],
    points = [],
    xs = [],
    selected;
  const cache = new Map();
  const date = (t) => k === "thaidebt" ? t.slice(0, 4) + " Q" + Math.ceil(Number(t.slice(5, 7)) / 3)
    : k === "nzdecades" ? t.slice(0, 4) + "s" : yearOnly(k, d) ? t.slice(0, 4) : stamp(t);
  const defaultExportNotes = $("exportNotes").textContent;
  const value = (r) =>
    !r
      ? "No row"
      : r.value == null
        ? "Unavailable"
        : k === "checkpointtime" || d.categorical
          ? r.detail
          : fmt(r.value) + " " + (r.unit || d.unit);
  const source = (e, r) => r?.source || e.source;
  const row = (e, id) => e.map.get(id);
  for (const id of order) {
    const b = el("button");
    b.value = id;
    const v = s.drawers[id];
    b.append(
      el("b"),
      v.name,
      el(
        "small",
        fmt(v.periods) +
          " " +
          (v.periods === 1 ? "date" : "dates") +
          " · " +
          (id === "nzdecades" ? v.last.slice(0, 4) + "s" :
            yearOnly(id, v) ? v.last.slice(0, 4) : v.last.slice(0, 10)),
      ),
    );
    b.onclick = () => open(id).catch(fail);
    $("drawers").append(b);
  }
  async function open(id, opt = new URLSearchParams()) {
    const token = ++serial;
    k = id;
    d = s.drawers[id];
    base = "./data/" + id + "/";
    $("results").hidden = true;
    $("message").textContent = "Reading the archive…";
    $("share").removeAttribute("href");
    $("zoom").checked = opt.get("zoom") === "1";
    $("q").value = "";
    $("filter").value = "";
    for (const b of $("drawers").children)
      b.setAttribute("aria-pressed", b.value === id);
    $("question").textContent = d.question;
    $("json").textContent = k === "nzdecades" ? "Series JSON" : "Selected edition JSON";
    $("exportNotes").textContent = k === "nzdecades"
      ? "CSV and JSON include all 17 decades for the selected category and the last successful DigitalNZ check. See the source links beside the readings."
      : defaultExportNotes;
    $("cadence").textContent = d.cadence;
    $("intro").textContent =
      date(d.first) +
      " to " +
      date(d.last) +
      " · " +
      fmt(d.rows) +
      " saved rows across " +
      fmt(d.periods) +
      " dates · " +
      d.publisher;
    $("notes").textContent = d.notes;
    if (d.exhibit) $("notes").prepend(link("Open the interactive view →", "?card=" + d.exhibit), " · This archive lists capture dates. ");
    $("credit").replaceChildren(
      link(d.publisher, d.url),
      " · ",
      link(d.terms, d.licence),
    );
    if (d.attribution || d.stat_product)
      $("credit").append(el("p", credit(k, d)));
    if (
      d.related &&
      !destinations(k, "").some((t) => t.path.split(/[?#]/)[0] === d.related)
    )
      $("credit").append(" · ", link("Related CoolCode tool", d.related));
    $("health").replaceChildren(
      "Last successful check ",
      ...verification(d).childNodes,
    );
    if (k === "thaidebt") {
      $("health").append(" · ", link("How the bank calculates the ratios", d.reference));
      if (d.maintenance_until)
        $("health").append(" · ", link("Scheduled API maintenance", "https://www.bot.or.th/en/maintenance-notice.html"));
    }
    const schedules = el("a", "All schedules and sources");
    schedules.href = "#updates";
    $("health").append(" · ", schedules);
    $("health").append(
      " · ",
      link("Follow this collection (RSS)", "./changes/" + k + ".xml"),
    );
    const data = await get(base + "index.json");
    if (token !== serial) return;
    index = data.latest;
    const months = [...new Set(Object.keys(index).map((t) => t.slice(0, 7)))]
      .sort()
      .reverse();
    const frequent = d.last.includes("T") && d.minutes === 0;
    $("window").hidden = !frequent || months.length < 2;
    select(
      "month",
      frequent
        ? [...months.map((m) => [m, m]), ["all", "All saved months"]]
        : [["all", "All dates"]],
      frequent ? monthFor(Object.keys(index), opt) : "all",
    );
    await load(opt);
  }
  async function load(opt = new URLSearchParams()) {
    const token = ++serial,
      m = $("month").value;
    $("results").hidden = true;
    $("message").textContent = "Opening saved dates…";
    const paths = [
      ...new Set(
        Object.entries(index)
          .filter(([t]) => m === "all" || t.startsWith(m))
          .map(([, x]) => base + x.file),
      ),
    ];
    const chunks = await Promise.all(
      paths.map((f) => {
        if (!cache.has(f)) cache.set(f, get(f));
        return cache.get(f);
      }),
    );
    if (token !== serial) return;
    editions = latest(chunks.flat(), index).map((e) => ({
      ...e,
      map: new Map(e.rows.map((r) => [r.id, r])),
    }));
    if (!editions.length) throw Error("Missing selected editions");
    names = new Map();
    const hasValue = new Set();
    for (const e of editions) for (const r of e.rows) {
      names.set(r.id, r);
      if (r.value != null) hasValue.add(r.id);
    }
    // An archived gap still belongs in the download. A market with no
    // usable rent pair in any year cannot produce a chart, even on its own.
    if (k === "carents") {
      for (const key of names.keys()) if (!hasValue.has(key)) names.delete(key);
    }
    const opts = editions.map((e) => [e.period, date(e.period)]);
    const end = editions.at(-1).period;
    const annual =
      k === "jobbank" ? Number(end.slice(0, 4)) - 1 + end.slice(4) : "";
    const thaiPair = k === "thaidebt" && !opt.has("id") && !opt.has("compare");
    select(
      "a",
      opts,
      opt.get("from") || (thaiPair && !opt.has("to") && editions.at(-2)?.period) || (index[annual] ? annual : editions[0].period),
    );
    select("b", opts, opt.get("to") || end);
    $("archive").replaceChildren(
      link("All dates and edition hashes", base + "index.json"),
      " · ",
      link("Source notes", base + "about.json"),
      " · ",
      link(
        "Browse archive files",
        "https://github.com/jsdyer/datadrawer/tree/main/web/data/" + k,
      ),
    );
    series(
      opt.get("id"),
      thaiPair ? "income" : opt.get("compare"),
      !thaiPair && !opt.has("from") && !opt.has("to"),
    );
  }
  function fitDates() {
    if (d.adapter !== "historical" && !d.complete_history) return;
    const valid = editions.filter(
      (e) => row(e, $("series").value)?.value != null,
    );
    if (valid.length) {
      $("a").value = valid[0].period;
      $("b").value = valid.at(-1).period;
    }
  }
  function series(id, comparison = $("other").value, fit = true) {
    const matches = [...names.values()]
      .filter((r) => match(r, $("q").value))
      .sort((a, b) => a.name.localeCompare(b.name));
    const preferred =
      matches.find((x) => x.id === d.default) ||
      matches.find((x) => match(x, d.default) && x.value != null);
    select(
      "series",
      matches.map((r) => [r.id, r.name]),
      matches.some((r) => r.id === id) ? id : preferred?.id,
    );
    if (fit) fitDates();
    partners(comparison);
    draw();
  }
  function partners(wanted) {
    const primary = names.get($("series").value);
    const options = primary && k !== "nzdecades"
      ? [...names.values()]
          .filter(
            (r) =>
              r.id !== primary.id &&
              (r.unit || d.unit) === (primary.unit || d.unit),
          )
          .sort((a, b) => a.name.localeCompare(b.name))
          .map((r) => [r.id, r.name])
      : [];
    select("other", [["", "Just this record"], ...options], wanted);
    $("pair").hidden =
      options.length === 0 || editions.length === 1 || k === "boc";
    if ($("pair").hidden) $("other").value = "";
  }
  function deeper(edition) {
    const tools = destinations(
      k,
      $("series").value,
      $("other").value,
      edition.period,
    );
    $("deeper").hidden = !tools.length;
    if (visitMeasures[k]) {
      const visits = [$("series").value, $("other").value]
        .filter(Boolean)
        .map((id) => {
          const visit = row(edition, id);
          const tool = destinations(k, id, "", edition.period)[0];
          if (!visit)
            return {
              ...tool,
              path: "/govtrackercensus/",
              description:
                names.get(id).name +
                " has no visit on this date. Browse the census.",
            };
          return {
            ...tool,
            description:
              names.get(id).name +
              " · " +
              date(edition.period) +
              ". " +
              (visit.value == null
                ? "See why this visit was incomplete."
                : "Inspect the requests and cookies from this visit."),
          };
        });
      tools.splice(0, 1, ...visits);
    }
    $("toolLinks").replaceChildren(
      ...tools.map((t) => {
        const a = link("", t.path);
        a.append(el("strong", t.title + " →"), el("span", t.description));
        return a;
      }),
    );
  }
  function draw() {
    const id = $("series").value,
      a = editions[$("a").selectedIndex],
      b = editions[$("b").selectedIndex];
    $("results").hidden = true;
    $("share").removeAttribute("href");
    if (k === "medtitles" || k === "scititles") {
      const indexName = k === "medtitles" ? "PubMed" : "SciX";
      const phrases = [id, $("other").value]
        .filter(Boolean)
        .map((x) => "“" + names.get(x).name.toLowerCase() + "”");
      $("question").textContent = phrases.length
        ? "How often did " + indexName + " titles mention " + phrases.join(" versus ") + "?"
        : d.name;
    }
    if (!id || !a || !b || a.period > b.period) {
      $("message").textContent = !id
        ? "No matches. Try a shorter name."
        : "Choose a start date on or before the end date.";
      return;
    }
    state({
      drawer: k,
      zoom: $("zoom").checked ? "1" : "",
      search: $("search").value,
      scope:
        $("scope").value ||
        ($("scope").options.length === 1 ? p.get("scope") : ""),
      compare: $("other").value,
      id,
      from: a.period,
      to: b.period,
      month:
        $("month").value === "all" && $("window").hidden
          ? ""
          : $("month").value,
    });
    document.dispatchEvent(new Event("chartchange"));
    $("results").hidden = false;
    const exhibits = $("exhibitLinks");
    exhibits.replaceChildren(...exhibitLinks(k, id, b.period, a.period).map(([label, path]) => link(label, path)));
    const receipt = receiptLink(k, id, b.period, b.map.get(id)?.vector, b.observed, {from:a.period});
    if (receipt) exhibits.prepend(link(...receipt));
    exhibits.hidden = !exhibits.childElementCount;
    $("message").textContent =
      editions.length === 1
        ? "First saved date. Browse the records now. A time comparison will appear after another date is available."
        : "";
    const box = $("calendar");
    calendar(
      k === "particles" ? editions : null,
      id,
      (t) => {
        $("b").value = t;
        if ($("a").value > t) $("a").value = t;
        draw();
        box.scrollIntoView({ block: "nearest" });
      },
      b.period,
    );
    const measures = $("measures");
    measures.hidden = !visitMeasures[k];
    measures.replaceChildren();
    if (visitMeasures[k]) {
      measures.append(el("strong", "Same websites"));
      for (const [key, title] of Object.entries(visitMeasures)) {
        if (!s.drawers[key]?.periods) continue;
        const button = el("button", title);
        button.setAttribute("aria-pressed", String(key === k));
        button.onclick = () => {
          const params = new URLSearchParams(location.search);
          params.set("drawer", key);
          open(key, params).catch(fail);
        };
        measures.append(button);
      }
    }
    deeper(b);
    const other = $("other").value;
    const label = (key) =>
      names.get(key).name +
      (k === "move" && !key.endsWith("-in") && !key.endsWith("-out")
        ? " · net moves"
        : "");
    $("seriesName").textContent = other ? d.name : d.name + " · " + label(id);
    $("figures").replaceChildren();
    function change(key) {
      if (a === b || d.categorical) return "";
      const diff = delta(row(a, key), row(b, key));
      if (diff == null)
        return "Change unavailable because an endpoint is missing or the units differ.";
      const unit = (row(b, key).unit || d.unit).startsWith("%")
        ? "percentage points"
        : row(b, key).unit || d.unit;
      return (
        (k === "checkpointtime" ? "Change in upper bound" : "Change") +
        " · " +
        (diff > 0 ? "+" : "") +
        fmt(diff) +
        " " +
        unit
      );
    }
    function reading(e, key, compact) {
      const r = row(e, key),
        box = el("div");
      box.append(
        el("div", date(e.period)),
        el("div", value(r), compact ? "pairedValue" : "big"),
      );
      if (r && k !== "checkpointtime" && !d.categorical && !compact)
        box.append(el("p", r.detail));
      const links = el(compact ? "details" : "div");
      if (compact) {
        links.append(el("summary", "Source and details"));
        if (r) links.append(el("p", r.detail));
      }
      links.append(
        link("Source ↗", source(e, r)),
        " · ",
        k === "nzdecades"
          ? link("Saved counts", "./revisions/?" + new URLSearchParams({drawer: k, period: e.period, id: key}))
          : link("Saved file", "./data/" + k + "/" + index[e.period].file),
        el("p", "Read " + stamp(r?.read_at || e.observed), "fine"),
      );
      box.append(links);
      return box;
    }
    const endpoints = a === b ? [b] : [a, b];
    if (other) {
      for (const key of [id, other]) {
        const box = el("section", null, "paired");
        box.append(
          el("h3", label(key)),
          ...endpoints.map((e) => reading(e, key, true)),
        );
        if (a !== b) box.append(el("strong", change(key)));
        $("figures").append(box);
      }
      $("delta").textContent =
        a === b
          ? ""
          : "Each change is the later value minus the earlier value for that record.";
    } else {
      $("figures").append(...endpoints.map((e) => reading(e, id, false)));
      $("delta").textContent = change(id);
    }
    if (k === "thaidebt" && other && a !== b) {
      const left = delta(row(a, id), row(b, id));
      const right = delta(row(a, other), row(b, other));
      $("delta").textContent = left * right < 0
        ? "The ratios moved in opposite directions. Compare how the same debt looks against output and against household income."
        : "Both percentages compare total debt with a full year of output or income. Neither measures monthly payments.";
    }
    points = editions.map((e) => ({
      e,
      r: row(e, id),
      other: other ? row(e, other) : null,
    }));
    $("legend").replaceChildren(
      el(
        "span",
        label(id) + " · " + (names.get(id).unit || d.unit),
        "primaryLine",
      ),
    );
    if (other) $("legend").append(el("span", label(other), "otherLine"));
    stationContext(b, id);
    bars(b, id);
    chart(b);
    limit = 35;
    table();
    if (k === "nzdecades") {
      const data = points.map(({e, r}) => [e.period, r.value]);
      $("json").onclick = () => download(k + "-" + id + ".json",
        JSON.stringify(totals(id, data, d.checked), null, 2), "application/json");
      $("csv").onclick = () => download(k + "-" + id + ".csv", totalsCSV(id, data, d.checked), "text/csv");
      return;
    }
    $("json").onclick = () => {
      const { map, ...data } = b;
      download(
        k + "-" + b.period.replaceAll(":", "") + ".json",
        JSON.stringify(
          { collection: d, attribution: credit(k, d), edition: data },
          null,
          2,
        ),
        "application/json",
      );
    };
    $("csv").onclick = () =>
      download(
        k + "-series.csv",
        csv([
          [
            "period",
            "id",
            "name",
            "value",
            "unit",
            "detail",
            "observed_utc",
            "source",
            "publisher",
            "attribution",
            "terms",
            "licence_url",
          ],
          ...[$("series").value, $("other").value]
            .filter(Boolean)
            .flatMap((key) =>
              points.map(({ e }) => {
                const r = row(e, key);
                return [
                  yearOnly(k, d) ? e.period.slice(0, 4) : e.period,
                  key,
                  r?.name,
                  r?.value,
                  r?.unit || d.unit,
                  r?.detail,
                  r?.read_at || e.observed,
                  source(e, r),
                  d.publisher,
                  credit(k, d),
                  d.terms,
                  d.licence,
                ];
              }),
            ),
        ]),
        "text/csv",
      );
  }
  function stationContext(b, id) {
    const box = $("stationStanding");
    box.replaceChildren();
    const result = k === "cstation" && stationStanding(b.rows, id);
    box.hidden = !result;
    if (!result) return;
    const {station, rank, count, total, tied, pair, combined, gap} = result;
    const share = (100 * station.value / total).toFixed(1);
    box.append(
      el("h3", station.name + " · " + date(b.period)),
      el("p", (tied ? "Tied for rank " : "Rank ") + rank + " of " + count +
        " stations · " + share + "% of " + fmt(total) + " recorded boardings."),
    );
    if (pair) {
      const scale = Math.max(station.value, combined, 1);
      for (const [title, value] of [[station.name, station.value],
        [pair.map(r => r.name).join(" + "), combined]]) {
        const line = el("div", null, "stationLine");
        line.append(el("span", title), el("strong", fmt(value)));
        line.style.setProperty("--portion", (100 * value / scale) + "%");
        box.append(line);
      }
      box.append(el("p", gap === 0
        ? station.name + " matched the next two stations combined."
        : station.name + " recorded " + fmt(Math.abs(gap)) +
          (gap > 0 ? " more" : " fewer") + " boardings than the next two stations combined."));
    }
    const note = el("p", "A rider who boards twice counts twice. ", "fine");
    note.append(link("Calgary Transit station counts ↗", d.url));
    box.append(note);
  }
  function bars(b, id) {
    const box = $("bars");
    box.replaceChildren();
    if (editions.length > 1) return;
    const unit = row(b, id)?.unit || d.unit;
    const items = b.rows
      .filter(
        (r) =>
          r.value != null &&
          (r.unit || d.unit) === unit &&
          !(k === "dropday" && r.id === "all") &&
          match(r, $("q").value),
      )
      .sort((a, b) => b.value - a.value);
    if (!items.length) return;
    box.append(
      el("h3", "Largest reported values · " + unit),
      el(
        "p",
        "Up to ten records on " +
          date(b.period) +
          ". Select one to inspect it.",
      ),
    );
    for (const r of items.slice(0, 10)) {
      const btn = el("button", r.name + " · " + fmt(r.value));
      btn.className = "bar";
      btn.style.setProperty(
        "--width",
        (100 * r.value) / (items[0].value || 1) + "%",
      );
      btn.onclick = () => series(r.id);
      box.append(btn);
    }
  }
  function chart(b) {
    const all = points;
    displayed = $("zoom").checked
      ? all.slice($("a").selectedIndex, $("b").selectedIndex + 1)
      : all;

    const chart = $("chart");
    chart.replaceChildren();
    const vals = displayed
      .flatMap((x) => [x.r?.value, x.other?.value])
      .filter((v) => v != null);
    $("zoomLabel").hidden = all.length < 2;
    $("plot").hidden = all.length < 2 || !vals.length;
    if ($("plot").hidden) return;
    chart.setAttribute(
      "aria-label",
      [
        $("legend").textContent,
        date(displayed[0].e.period) + " to " + date(displayed.at(-1).e.period),
        "Use the date slider for exact readings",
      ].join(". "),
    );
    if (d.categorical) {
      const counts = displayed.filter((x) => x.r?.value != null);
      const shadows = counts.filter((x) => x.r.value === 1).length;
      $("legend").replaceChildren(
        el(
          "span",
          shadows +
            " long winters · " +
            (counts.length - shadows) +
            " early springs predicted in the displayed years",
        ),
      );
    }
    const bottom = Math.min(0, ...vals),
      top = d.categorical ? 1 : Math.max(bottom === 0 ? 0.000001 : 0, ...vals),
      time = displayed.map((x) => Date.parse(x.e.period));
    xs = time.map(
      (t) => 90 + (720 * (t - time[0])) / Math.max(1, time.at(-1) - time[0]),
    );
    const y = (v) => 205 - (175 * (v - bottom)) / (top - bottom);
    for (const n of [bottom, (top + bottom) / 2, top]) {
      chart.append(
        svg("line", {
          x1: 90,
          x2: 810,
          y1: y(n),
          y2: y(n),
          stroke: "#88a6ac",
          "stroke-opacity": 0.5,
        }),
        svg(
          "text",
          {
            x: 83,
            y: y(n) + 6,
            fill: "white",
            "text-anchor": "end",
            "font-size": 18,
          },
          d.categorical
            ? n === 1
              ? "Long"
              : n === 0
                ? "Early"
                : ""
            : Math.abs(n) >= 100000
              ? new Intl.NumberFormat("en-CA", {
                  notation: "compact",
                  maximumFractionDigits: 2,
                }).format(n)
              : fmt(n),
        ),
      );
    }
    if (bottom < 0 && top > 0)
      chart.append(
        svg("line", {
          x1: 90,
          x2: 810,
          y1: y(0),
          y2: y(0),
          stroke: "white",
          "stroke-dasharray": "5 4",
        }),
      );
    const step =
      d.interval_months || { year: 12, quarter: 3, month: 1 }[d.period];
    const monthNumber = (t) =>
      Number(t.slice(0, 4)) * 12 + Number(t.slice(5, 7));
    const gap = (i) =>
      i > 0 &&
      step &&
      monthNumber(displayed[i].e.period) -
        monthNumber(displayed[i - 1].e.period) >
        step;
    let path = "",
      pen = false;
    displayed.forEach(({ r }, i) => {
      if (r?.value == null) {
        pen = false;
        return;
      }
      if (gap(i) || d.categorical) pen = false;
      path += (pen ? "L" : "M") + xs[i] + "," + y(r.value);
      pen = true;
      chart.append(
        svg("circle", {
          cx: xs[i],
          cy: y(r.value),
          r: d.categorical ? 8 : displayed.length > 100 ? 2 : 4,
          fill: d.categorical && !r.value ? "#88e6ed" : "#ffc370",
        }),
      );
    });
    chart.append(
      svg("path", {
        d: path,
        stroke: "#ffc370",
        "stroke-width": 3,
        fill: "none",
      }),
    );
    if ($("other").value) {
      let stroke = "",
        connected = false;
      displayed.forEach(({ other }, i) => {
        if (other?.value == null) {
          connected = false;
          return;
        }
        const v = y(other.value);
        if (gap(i)) connected = false;
        stroke += (connected ? "L" : "M") + xs[i] + "," + v;
        connected = true;
        chart.append(
          svg("circle", { cx: xs[i], cy: v, r: 2, fill: "#88e6ed" }),
        );
      });
      chart.append(
        svg("path", {
          d: stroke,
          stroke: "#88e6ed",
          "stroke-width": 2.5,
          "stroke-dasharray": "7 4",
          fill: "none",
        }),
      );
    }
    // Mark the actual comparison endpoints even when they fall inside a long series.
    for (const i of new Set([
      displayed.findIndex((x) => x.e.period === $("a").value),
      displayed.findIndex((x) => x.e === b),
    ])) {
      if (i < 0) continue;
      for (const r of [displayed[i].r, displayed[i].other]) {
        if (r?.value == null) continue;
        chart.append(
          svg("ellipse", {
            cx: xs[i],
            cy: y(r.value),
            rx: 9,
            ry: 9,
            stroke: "white",
            "stroke-width": 2,
            fill: "none",
          }),
        );
      }
    }
    if (displayed.length > 8 && time.at(-1) - time[0] > 6 * 365 * 86400000) {
      for (const fraction of [0.25, 0.5, 0.75]) {
        const i = Math.round((displayed.length - 1) * fraction);
        if (xs[i] > 235 && xs[i] < 665)
          chart.append(
            svg(
              "text",
              {
                x: xs[i],
                y: 240,
                fill: "#c1d8de",
                "font-size": 18,
                "text-anchor": "middle",
              },
              displayed[i].e.period.slice(0, 4),
            ),
          );
      }
    }
    for (const i of new Set([0, displayed.length - 1]))
      chart.append(
        svg(
          "text",
          {
            x: xs[i],
            y: 240,
            fill: "white",
            "font-size": 19,
            "text-anchor": i ? "end" : "start",
          },
          date(displayed[i].e.period),
        ),
      );
    chart.append(
      svg("line", {
        id: "guide",
        y1: 15,
        y2: 210,
        stroke: "white",
        "stroke-dasharray": "5 4",
        "stroke-width": 2,
      }),
    );
    $("cursor").max = displayed.length - 1;
    inspect(displayed.findIndex((x) => x.e === b));
  }
  function inspect(i) {
    if (!displayed[i] || !$("guide")) return;
    selected = i;
    $("cursor").value = i;
    const { e, r, other } = displayed[i];
    if (
      visitMeasures[k] ||
      ["tapes", "radar", "mergers", "streets", "medtitles", "scititles", "routetables", "localmovements", "canolashare", "cordisstarts", "uslobbyreports"].includes(k)
    )
      deeper(e);
    $("guide").setAttribute("x1", xs[i]);
    $("guide").setAttribute("x2", xs[i]);
    const use = el("button", "Compare to this date");
    use.onclick = () => {
      $("b").value = e.period;
      if ($("a").value > e.period) $("a").value = editions[0].period;
      draw();
    };
    $("point").replaceChildren(
      date(e.period) +
        " · " +
        value(r) +
        (r && !d.categorical && r.detail ? " · " + r.detail : "") +
        " · ",
      link("Source", source(e, r)),
      " ",
      use,
    );
    if ($("other").value) {
      $("point").append(
        el("br"),
        names.get($("other").value).name + " · " + value(other) + " · ",
        link("Source", source(e, other)),
      );
    }
  }
  function table() {
    const a = editions[$("a").selectedIndex],
      b = editions[$("b").selectedIndex];
    if (!a || !b) return;
    $("left").hidden = a === b;
    $("left").textContent = date(a.period);
    $("right").textContent = date(b.period);
    $("rows").replaceChildren();
    const ids = [...new Set([...b.map.keys(), ...a.map.keys()])].filter(
      (id) =>
        (match(row(b, id) || row(a, id), $("q").value) ||
          (row(a, id) && match(row(a, id), $("q").value))) &&
        (!$("filter").value || changed(row(a, id), row(b, id))),
    );
    $("caption").textContent =
      fmt(ids.length) +
      " matching records. Choose a name to follow it across the saved dates. Totals can overlap their components.";
    for (const id of ids.slice(0, limit)) {
      const x = row(a, id),
        y = row(b, id),
        tr = el("tr"),
        td = el("td"),
        btn = el("button", (y || x).name);
      btn.onclick = () => {
        $("q").value = "";
        series(id);
        $("series").focus();
      };
      td.append(btn);
      tr.append(td);
      for (const [e, r] of a === b
        ? [[b, y]]
        : [
            [a, x],
            [b, y],
          ]) {
        const cell = el("td");
        cell.append(r ? link(value(r), source(e, r)) : "No row");
        tr.append(cell);
      }
      tr.append(el("td", y?.detail || "—"));
      $("rows").append(tr);
    }
    $("more").hidden = ids.length <= limit;
  }
  $("chart").onpointermove = $("chart").onclick = (e) => {
    const x = new DOMPoint(e.clientX, e.clientY).matrixTransform(
      $("chart").getScreenCTM().inverse(),
    ).x;
    const n = xs.reduce(
      (best, v, i) => (Math.abs(v - x) < Math.abs(xs[best] - x) ? i : best),
      0,
    );
    if (n !== selected) inspect(n);
  };
  $("zoom").onchange = draw;
  $("cursor").oninput = () => inspect(+$("cursor").value);
  $("more").onclick = () => {
    limit += 50;
    table();
  };
  $("filter").onchange = () => {
    limit = 35;
    table();
  };
  $("q").oninput = () => series($("series").value);
  $("month").onchange = () =>
    load(
      new URLSearchParams({ id: $("series").value, compare: $("other").value }),
    ).catch(fail);
  $("series").onchange = () => {
    fitDates();
    partners($("other").value);
    draw();
  };
  for (const id of ["a", "b", "other"]) $(id).onchange = draw;
  $("search").value = p.get("search") || "";
  discover(s.drawers, (id, opt) => open(id, opt).catch(fail)).catch(() => {
    $("found").textContent =
      "Chart search is unavailable. Browse all collections below.";
  });
  await open(order.includes(p.get("drawer")) ? p.get("drawer") : order[0], p);
  if (location.hash === "#calendar" && !$("calendar").hidden)
    $("calendar").scrollIntoView();
}
start().catch(fail);
