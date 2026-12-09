// These panels use the same public images or saved rows as the supplying tool.
// A missing neighbour must never prevent the local chart from working.
import { el, link, get, fmt } from "./shared.mjs";

function action(text, click) {
  const b = el("button", text);
  b.type = "button";
  b.onclick = click;
  return b;
}

function radar(d, inspect) {
  const panel = el("div", null, "passView");
  const photo = el("div", null, "passPhoto"),
    caption = el("div", null, "passCaption");
  const stamp = el("strong"),
    read = el("p"),
    controls = el("div", null, "passButtons");
  let current = -1;
  const back = action("Earlier", () => inspect(current - 1)),
    next = action("Later", () => inspect(current + 1));
  controls.append(back, next);
  caption.append(
    el("small", "RED RIVER · MANITOBA"),
    stamp,
    read,
    controls,
    el(
      "small",
      "Dark patches have weak radar returns. Water, soil and ice can all affect the signal.",
    ),
    el(
      "small",
      "Contains modified Copernicus Sentinel data (2022). Image from Radar Scenes.",
    ),
  );
  panel.append(photo, caption);
  return {
    panel,
    update(i) {
      current = i;
      const [day, value] = d.points[i];
      stamp.textContent = day;
      read.textContent =
        fmt(value) + "% of valid radar pixels had weak returns.";
      back.disabled = i === 0;
      next.disabled = i === d.points.length - 1;
      const im = el("img");
      im.alt = "Sentinel-1 radar view south of Winnipeg on " + day;
      im.onerror = () => {
        if (current === i)
          photo.replaceChildren(
            el(
              "p",
              "Image unavailable for this pass. The measurements are below.",
            ),
          );
      };
      im.src = "/radarscenes/data/" + encodeURIComponent(day) + ".png";
      photo.replaceChildren(im);
    },
  };
}

let maps;
async function night(panel, id, slug) {
  // City Glow uses distinct maps and regional averages. Never pick its
  // default map for a row without a corresponding place.
  const data = await (maps ??= get("/cityglow/maps/index.json").catch((e) => {
    maps = null;
    throw e;
  }));
  const place = data.places.find((p) => p.area === id && p.slug === slug);
  if (!place || !/^[-a-z0-9]+$/.test(place.slug)) return;
  const box = el("div", null, "nightPair"),
    slider = el("input");
  slider.type = "range";
  slider.min = 0;
  slider.max = 100;
  slider.value = 50;
  slider.setAttribute(
    "aria-label",
    "Reveal the 2012 night map over the 2016 map",
  );
  const sources = el("details");
  sources.append(
    el("summary", "NASA imagery and original tiles"),
    el(
      "p",
      "City Glow adapted Joshua Stevens’s NASA Earth Observatory night maps, using Suomi NPP VIIRS data from Miguel Román at NASA GSFC. NASA EOSDIS GIBS supplied the tiles.",
    ),
    link(
      "How NASA made these composites",
      "https://earthobservatory.nasa.gov/features/NightLights",
    ),
  );
  const images = [];
  for (const year of [2016, 2012]) {
    const im = el("img");
    im.alt = place.title + " at night · " + year + " composite";
    im.src = "/cityglow/maps/" + place.slug + "-" + year + ".webp";
    images.push(im);
    box.append(im);
    const row = el("p", year + " tiles ");
    for (const [y, x] of place.tiles) {
      const url = data.url
        .replace("{year}", year)
        .replace("{y}", y)
        .replace("{x}", x);
      row.append(link(y + "/" + x, url), " ");
    }
    sources.append(row);
  }
  function slide() {
    box.style.setProperty("--split", slider.value + "%");
    slider.setAttribute(
      "aria-valuetext",
      slider.value + "% of the view shows 2012. The rest shows 2016.",
    );
  }
  slider.oninput = slide;
  slide();
  await Promise.all(images.map((i) => i.decode()));
  const dates = el("div", null, "mapYears");
  dates.append(
    el("b", "2012"),
    el("span", "Slide to compare"),
    el("b", "2016"),
  );
  panel.append(
    el("strong", place.title + " at night"),
    box,
    dates,
    slider,
    el(
      "small",
      "NASA composites from many nights. Processing differs between years. The chart below uses a separate annual measure for the wider region.",
    ),
    sources,
  );
  panel.hidden = false;
}

export function companionView(c, d, inspect, tool, editionFor) {
  if (c.k === "radar") return radar(d, inspect);
  if (c.k === "glow") {
    const panel = el("div", null, "nightView");
    panel.hidden = true;
    const slug = new URLSearchParams(tool.path.split("#")[1]).get("city");
    night(panel, c.id, slug).catch(() => {
      panel.hidden = true;
    });
    return { panel };
  }
  if (!["petlicences", "grocer"].includes(c.k)) return null;
  const panel = el("div", null, "sameYear");
  let serial = 0,
    timer;
  return {
    panel,
    below: true,
    update(i) {
      const token = ++serial;
      clearTimeout(timer);
      panel.replaceChildren();
      timer = setTimeout(async () => {
        if (!panel.isConnected) return;
        try {
          const { edition } = await editionFor(i);
          if (token !== serial) return;
          const year = edition.period.slice(0, 4);
          if (c.k === "grocer") {
            const slip = el("div", null, "priceSlip");
            slip.append(
              el("strong", "At the grocer · " + year),
              el(
                "small",
                "Urban averages in Canadian cents. Open an item for the scanned page.",
              ),
            );
            for (const r of edition.rows) {
              if (r.value == null) continue;
              const line = link(
                r.name.split(" · ")[0] + " · " + r.unit.split(" per ")[1],
                r.source,
              );
              line.append(el("b", fmt(r.value) + "¢"));
              slip.append(line);
            }
            panel.append(slip);
          } else {
            const animals = new Set(
              [c.id, d.other].filter(Boolean).map((id) => id.split("|")[0]),
            );
            const scale = Math.max(
              ...edition.rows
                .filter((r) => animals.has(r.id.split("|")[0]))
                .map((r) => r.value),
            );
            panel.append(
              el(
                "strong",
                "Most common names on Toronto pet licences · " + year,
              ),
            );
            const lists = el("div", null, "rankLists");
            for (const animal of animals) {
              const rows = edition.rows
                .filter((r) => r.id.startsWith(animal + "|"))
                .sort((a, b) => b.value - a.value);
              if (!rows.length) continue;
              const list = el("div");
              const top = rows.filter(
                (r) => r.value >= rows[Math.min(4, rows.length - 1)].value,
              );
              list.append(el("b", animal === "cat" ? "Cats" : "Dogs"));
              for (const r of top) {
                const bar = el("div", null, "nameBar");
                const width = el("span");
                width.style.width = (100 * r.value) / scale + "%";
                const mark = el("span", r.name.split(" · ")[0]);
                bar.append(mark, width, el("b", fmt(r.value)));
                list.append(bar);
              }
              list.append(
                link(
                  "Toronto " + animal + " records for " + year,
                  rows[0].source,
                ),
              );
              lists.append(list);
            }
            panel.append(lists);
          }
        } catch {
          if (token === serial) panel.replaceChildren();
        }
      }, 100);
    },
  };
}
