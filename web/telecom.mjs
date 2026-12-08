import { $, el, fmt, get, link, svg } from "./shared.mjs";
import { mobileLead, segments } from "./year-model.mjs";

const tracks = [
  ["mobile", "Mobile voice", "#00756e", "●", ""],
  ["phones", "Fixed telephone", "#8b409e", "◆", "10 4"],
  ["broadband", "Fixed broadband", "#a14a05", "■", "2 4"],
];
const params = new URLSearchParams(location.search),
  menu = $("economy"),
  slider = $("line-slider"),
  plot = $("line-plot");
let ticket = 0,
  meta;
const detail = (code, key, y) =>
  "../?" +
  new URLSearchParams({
    drawer: key,
    id: code,
    from: y + "-01",
    to: y + "-01",
  }) +
  "#explore";
const caption = (year, r) =>
  year + " · " + fmt(r.mobile) + " mobile and " + fmt(r.phones) + " fixed";
async function load(at, changed) {
  const serial = ++ticket,
    code = menu.value,
    name = menu.selectedOptions[0].text;
  $("line-results").hidden = $("jump").hidden = true;
  $("line-share").removeAttribute("href");
  $("lead").textContent = "Opening " + name + "…";
  try {
    const rows = await get(
      "../data/telecom/" + encodeURIComponent(code) + ".json",
    );
    if (serial !== ticket) return;
    const dates = Object.keys(rows).map(Number),
      a = Math.min(...dates),
      b = Math.max(...dates),
      lead = mobileLead(rows);
    $("lead").textContent = !lead
      ? name +
        " has no saved year with a higher mobile count and both figures available."
      : name +
        " · " +
        (lead.adjacent
          ? "Mobile moved ahead between " +
            (lead.year - 1) +
            " and " +
            lead.year +
            ". " +
            caption(lead.year - 1, rows[lead.year - 1]) +
            ". "
          : "The first recorded mobile lead was in " +
            lead.year +
            ". There is no complete pair for the previous year. ") +
        caption(lead.year, rows[lead.year]) +
        ".";
    const top = Math.max(
      20,
      Math.ceil(Math.max(...Object.values(rows).flatMap(Object.values)) / 20) *
        20,
    );
    const X = (y) => 60 + ((y - a) / Math.max(1, b - a)) * 625,
      Y = (v) => 240 - (210 * v) / top;
    plot.replaceChildren();
    for (const v of [0, top / 4, top / 2, (3 * top) / 4, top]) {
      plot.append(
        svg("line", { x1: 60, x2: 685, y1: Y(v), y2: Y(v), stroke: "#c9dcd9" }),
        svg("text", { x: 49, y: Y(v) + 6, "text-anchor": "end" }, String(v)),
      );
    }
    for (const y of new Set([a, Math.round((a + b) / 2), b]))
      plot.append(
        svg("text", { x: X(y), y: 270, "text-anchor": "middle" }, String(y)),
      );
    for (const [k, , colour, , dash] of tracks) {
      for (const part of segments(rows, k)) {
        if (part.length === 1) {
          plot.append(
            svg("circle", {
              cx: X(part[0][0]),
              cy: Y(part[0][1]),
              r: 4,
              fill: colour,
            }),
          );
          continue;
        }
        plot.append(
          svg("polyline", {
            points: part.map(([y, v]) => X(y) + "," + Y(v)).join(" "),
            fill: "none",
            stroke: colour,
            "stroke-width": 3.5,
            "stroke-dasharray": dash || "none",
            "stroke-linecap": "round",
            "stroke-linejoin": "round",
          }),
        );
      }
    }
    const cursor = svg("g");
    plot.append(cursor);
    const table = $("line-table"),
      head = el("tr");
    table.replaceChildren(head);
    head.append(el("th", "Year"), ...tracks.map(([, n]) => el("th", n)));
    for (let y = a; y <= b; y++) {
      const tr = el("tr");
      tr.append(el("th", y));
      for (const [key] of tracks) {
        const v = rows[y]?.[key],
          td = el("td");
        td.append(v == null ? "—" : link(fmt(v), detail(code, key, y)));
        tr.append(td);
      }
      table.append(tr);
    }
    $("line-sources").replaceChildren("World Bank series for " + code + " · ");
    tracks.forEach(([k, n], i) =>
      $("line-sources").append(
        i ? " · " : "",
        link(
          n +
            " (" +
            meta[k].indicator +
            ", checked " +
            meta[k].checked.slice(0, 10) +
            ")",
          meta[k].url,
        ),
      ),
    );
    function show(commit = true) {
      const y = Number(slider.value);
      $("line-year").textContent = y;
      slider.setAttribute("aria-valuetext", String(y));
      cursor.replaceChildren(
        svg("line", {
          x1: X(y),
          x2: X(y),
          y1: 20,
          y2: 240,
          stroke: "#273e48",
          "stroke-width": 1.8,
        }),
      );
      const values = $("line-values");
      values.replaceChildren();
      for (const [k, n, colour, symbol] of tracks) {
        const v = rows[y]?.[k],
          box = el("div");
        box.style.color = colour;
        box.append(
          el("span", symbol + " " + n),
          el("small", String(y)),
          v == null
            ? el("strong", "No reading")
            : link(fmt(v), detail(code, k, y)),
        );
        values.append(box);
        if (v == null) continue;
        const x = X(y),
          cy = Y(v),
          attrs = { fill: colour, stroke: "#fff", "stroke-width": 2 };
        cursor.append(
          k === "mobile"
            ? svg("circle", { cx: x, cy, r: 7, ...attrs })
            : k === "phones"
              ? svg("path", {
                  d: "M" + x + " " + (cy - 9) + " l9 9 -9 9 -9 -9 Z",
                  ...attrs,
                })
              : svg("rect", {
                  x: x - 6,
                  y: cy - 6,
                  width: 12,
                  height: 12,
                  ...attrs,
                }),
        );
      }
      plot.setAttribute(
        "aria-label",
        name +
          " · subscriptions per 100 people, " +
          a +
          " to " +
          b +
          ". Selected year " +
          y +
          ". All values are in the table below.",
      );
      const u = new URL(location.href);
      u.searchParams.set("place", code);
      u.searchParams.set("at", y);
      u.hash = "phones";
      if (commit) history.replaceState(null, "", u);
      $("line-share").href =
        "?" + new URLSearchParams({ place: code, at: y }) + "#phones";
    }
    slider.min = a;
    slider.max = b;
    slider.value =
      at && Number.isInteger(+at) && +at >= a && +at <= b
        ? at
        : (lead?.year ?? b);
    slider.oninput = () => show();
    $("jump").hidden = !lead;
    $("jump").onclick = () => {
      slider.value = lead.year;
      show();
      slider.focus({ preventScroll: true });
    };
    plot.onclick = (e) => {
      const x = new DOMPoint(e.clientX, e.clientY).matrixTransform(
        plot.getScreenCTM().inverse(),
      ).x;
      slider.value = a + Math.round(((x - 60) / 625) * (b - a));
      show();
    };
    $("line-results").hidden = false;
    show(changed);
  } catch {
    if (serial === ticket)
      $("lead").textContent =
        "This place could not load. Choose another place or reload to retry.";
  }
}
async function start() {
  const [names, status] = await Promise.all([
    get("../data/telecom/index.json"),
    get("../data/status.json"),
  ]);
  meta = status.drawers;
  for (const [code, name] of Object.entries(names).sort((a, b) =>
    a[1].localeCompare(b[1]),
  ))
    menu.add(new Option(name + " (" + code + ")", code));
  const place = params.get("place");
  menu.value = Object.hasOwn(names, place) ? place : "CAN";
  menu.onchange = () => load(null, true);
  await load(params.get("at"), false);
}
start().catch(() => {
  $("lead").textContent =
    "The telephone index could not load. Reload to try again.";
});
