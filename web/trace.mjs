import { el, get, link, stamp } from "./shared.mjs";
import { dateText } from "./mix.mjs";

// Read the selected archive edition only on demand. Check the plotted values
// before showing its sources in case a deployment changed during a visit.
async function reading(c, d, i, load) {
  const [t, ...values] = d.points[i];
  const base = new URL(
    "./data/" + encodeURIComponent(c.k) + "/",
    import.meta.url,
  ).href;
  const ref = (await load(base + "index.json")).latest[t];
  const path = base + encodeURIComponent(ref.file);
  const edition = (await load(path)).find(
    (x) => x.period === t && x.hash === ref.hash,
  );
  if (!edition) throw Error("Edition unavailable");
  for (const [j, key] of [c.id, d.other].entries()) {
    if (
      key &&
      (edition.rows.find((x) => x.id === key)?.value ?? null) !== values[j]
    )
      throw Error("Edition changed");
  }
  if (
    d.profiles &&
    JSON.stringify(edition.rows.find((x) => x.id === c.id)?.profile) !==
      JSON.stringify(d.profiles[i])
  )
    throw Error("Breakdown changed");
  return { edition, path, ref };
}

async function trace(c, d, i, load) {
  const [t, ...values] = d.points[i];
  const { edition, path, ref } = await reading(c, d, i, load);
  const result = el("div", null, "receipt");
  result.append(
    el("strong", "Behind the reading for " + dateText(t, c.group.rate)),
  );
  for (const [j, key] of [c.id, d.other].entries()) {
    if (!key) continue;
    const r = edition.rows.find((x) => x.id === key);
    if (values[j] == null) continue;
    const p = el("p");
    const raw = r.document || r.source || edition.source;
    const intermediate = new URL(raw, location.href).hostname === "coolcode.ca";
    p.append(
      el("b", r.name + " · " + r.value + " " + (r.unit || d.unit)),
      el("small", "Record " + key + (r.detail ? " · " + r.detail : "")),
      link(
        (intermediate ? "CoolCode input for " : "Open source for ") +
          dateText(t, c.group.rate),
        raw,
      ),
      ...(intermediate && c.group.url !== raw
        ? [" · ", link(c.group.publisher, c.group.url)]
        : []),
    );
    if (c.k === "jmasakura" && r.opening_source)
      p.append(" · ", link("First flowering dates", r.opening_source));
    if (r.second && j === 0 && ["moonlight", "usnotes"].includes(c.k))
      p.append(
        " · ",
        link(
          c.k === "moonlight"
            ? "NASA’s illustrated year"
            : "Federal Reserve face values",
          r.second,
        ),
      );
    result.append(p);
  }
  const saved = el("small", "Archived " + stamp(edition.observed) + " · ");
  saved.append(
    link("Saved file (JSON)", path),
    " · Edition " + ref.hash.slice(0, 12),
  );
  result.append(saved);
  return result;
}

export function evidence(c, d) {
  const panel = el("details", null, "evidence");
  const area = el("div");
  panel.append(
    el("summary", "Check this number"),
    area,
    el("p", c.group.notes),
  );
  if (c.group.coverage_source)
    panel.append(link("Compare with the published calendar-year totals", c.group.coverage_source));
  let selected = -1,
    timer,
    serial = 0;
  const cache = new Map();
  async function load(url) {
    if (!cache.has(url)) {
      if (cache.size >= 3) cache.delete(cache.keys().next().value);
      cache.set(
        url,
        get(url).catch((e) => {
          cache.delete(url);
          throw e;
        }),
      );
    }
    return cache.get(url);
  }
  function update(i) {
    selected = i;
    const id = ++serial;
    clearTimeout(timer);
    if (!panel.open || i < 0) return;
    area.textContent = "Reading the saved edition…";
    timer = setTimeout(async () => {
      try {
        const content = await trace(c, d, i, load);
        if (id === serial) area.replaceChildren(content);
      } catch {
        if (id === serial)
          area.textContent =
            "Could not match this reading to its saved edition. Reload or check the full archive.";
      }
    }, 120);
  }
  panel.ontoggle = () => update(selected);
  return { panel, update, editionFor: (i) => reading(c, d, i, load) };
}
