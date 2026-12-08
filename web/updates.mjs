import { $, el, link, stamp, fold } from "./shared.mjs";
import { yearOnly } from "./discover.mjs";

export function schedule(minutes) {
  if (!minutes) return "Every run";
  if (minutes % 1440 === 0)
    return minutes === 1440
      ? "Daily"
      : minutes === 10080
        ? "Weekly"
        : "Every " + minutes / 1440 + " days";
  return minutes % 60 === 0
    ? "Every " + minutes / 60 + " hours"
    : "Every " + minutes + " minutes";
}
export function coverage(k, d) {
  const format = (t) =>
    yearOnly(k, d) ? t.slice(0, 4) : t.includes("T") ? stamp(t) : t;
  return !d.first
    ? "No readings yet"
    : d.first === d.last
      ? format(d.last)
      : format(d.first) + " – " + format(d.last);
}
export function credit(k, d) {
  if (d.stat_product)
    return (
      "Adapted from Statistics Canada, " +
      d.stat_product +
      ", " +
      coverage(k, d) +
      ". This does not constitute an endorsement by Statistics Canada of this product."
    );
  return d.attribution || d.publisher;
}
export function verification(d) {
  const box = el("div");
  box.append(el("span", stamp(d.checked)));
  if (d.checked_run && /^\d+$/.test(d.checked_run))
    box.append(
      " · ",
      link(
        "Actions run",
        "https://github.com/jsdyer/datadrawer/actions/runs/" + d.checked_run,
      ),
    );
  else if (d.checked_method) box.append(" · " + d.checked_method);
  if (d.errors?.length)
    box.append(
      el(
        "p",
        "Latest attempt " +
          stamp(d.attempted) +
          " needs attention. " +
          d.errors.join(" · "),
        "checkError",
      ),
    );
  return box;
}
export function updates(data) {
  const section = $("updates"),
    list = $("updateList"),
    q = $("updateFilter");
  const entries = Object.entries(data.drawers).sort(
    ([, a], [, b]) =>
      Number(!!b.errors.length) - Number(!!a.errors.length) ||
      a.name.localeCompare(b.name),
  );
  function render() {
    const words = fold(q.value).trim().split(/\s+/);
    list.replaceChildren();
    for (const [k, d] of entries) {
      const cadence =
        d.adapter === "reviewed" ? "Manual review" : schedule(d.minutes);
      if (
        !words.every((w) =>
          fold(
            [
              d.name,
              d.publisher,
              d.terms,
              d.keywords,
              cadence,
              d.errors.length ? "needs attention" : "",
            ].join(" "),
          ).includes(w),
        )
      )
        continue;
      const card = el("article"),
        heading = el("h3");
      heading.append(
        d.periods
          ? link(
              d.name,
              "?scope=" +
                encodeURIComponent(k) +
                "&drawer=" +
                encodeURIComponent(k) +
                "#find",
            )
          : d.name,
      );
      const source = el("p");
      source.append(link(d.publisher, d.url), " · ", link(d.terms, d.licence));
      const checks = el("div");
      checks.append(
        el("b", cadence),
        " · Last successful check ",
        verification(d),
      );
      card.append(
        heading,
        el("p", "Data coverage · " + coverage(k, d)),
        checks,
        source,
      );
      if (d.stat_product || d.attribution)
        card.append(el("small", credit(k, d)));
      list.append(card);
    }
    $("shownUpdates").textContent =
      list.childElementCount + " of " + entries.length + " collections";
  }
  q.oninput = render;
  render();
  function reveal() {
    if (location.hash === "#updates") {
      section.open = true;
      section.scrollIntoView();
    }
  }
  addEventListener("hashchange", reveal);
  reveal();
}
