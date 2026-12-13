import {
  catalogue,
  comparison,
  discover,
  sample,
  selection,
} from "./model.mjs";

const byId = (id) => document.getElementById(id);
const pct = (n) => (n === null ? "—" : n.toFixed(1) + "%");
const points = (n) =>
  Math.abs(n).toFixed(1) +
  " percentage " +
  (Math.abs(n) === 1 ? "point" : "points");

function element(tag, text) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
}

function fillSelect(id, pairs, active) {
  const menu = byId(id);
  menu.replaceChildren(
    ...pairs.map(([value, label]) => new Option(label, value)),
  );
  menu.value = active;
}

function track(value) {
  const bar = element("span");
  bar.className = "track";
  bar.setAttribute("aria-hidden", "true");
  if (value !== null) {
    const fill = element("span");
    fill.style.width = value + "%";
    bar.append(fill);
  }
  return bar;
}

function bar(label, value, clickable = false) {
  const row = element(clickable ? "button" : "div");
  row.className = "measure";
  row.append(element("span", label), track(value), element("b", pct(value)));
  return row;
}

function explain(state, stats, labels) {
  const { round, item, ranking } = state;
  const { higher, aboveElectricity } = stats;
  const where = round.name + " · " + round.label + " · ";
  if (higher === null) return where + "This survey has no electricity figure.";
  if (ranking.length === 1)
    return where + "Only electricity was reported for this round.";
  if (item === "electricity") {
    if (!higher.length)
      return (
        where + "None of the items shown was more common than electricity."
      );
    const list = new Intl.ListFormat("en-CA").format(
      higher.map((key) => labels[key].toLowerCase() + "s"),
    );
    return (
      where +
      list[0].toUpperCase() +
      list.slice(1) +
      " were more common than electricity."
    );
  }
  const description =
    "The share of households with a " + labels[item].toLowerCase();
  if (aboveElectricity === 0)
    return where + description + " matched the share with electricity.";
  return (
    where +
    description +
    " was " +
    points(aboveElectricity) +
    (aboveElectricity > 0 ? " higher" : " lower") +
    " than the share with electricity."
  );
}

function drawHistory({ rounds, round, item }, { first, last, change }, title) {
  byId("historyTitle").textContent = title + " across surveys in " + round.name;
  byId("change").textContent =
    change === null
      ? "Only one round here reports this measure."
      : (change === 0 ? "In " : "From ") +
        first.label +
        (change === 0 ? " and " : " to ") +
        last.label +
        ", the national share " +
        (change === 0
          ? "was " + pct(sample(first, item))
          : (change > 0 ? "rose" : "fell") +
            " by " +
            points(change) +
            ", from " +
            pct(sample(first, item)) +
            " to " +
            pct(sample(last, item))) +
        ".";
  byId("rounds").replaceChildren(
    ...rounds.map((r) => {
      const tr = element("tr");
      if (r.id === round.id) tr.className = "current";
      const th = element("th", r.label);
      th.scope = "row";
      tr.append(th);
      for (let j = 0; j < 3; j++) {
        const value = sample(r, item, j);
        const cell = element("td", pct(value));
        if (value !== null) cell.append(track(value));
        tr.append(cell);
      }
      return tr;
    }),
  );
}

function openSurveys(data) {
  const labels = data.indicators;
  const groups = catalogue(data);
  const keys = [...groups].map(([key, rounds]) => [key, rounds.at(-1).name]);
  const checked = new Date(data.checked).toLocaleDateString("en-CA", {
    dateStyle: "long",
    timeZone: "UTC",
  });
  byId("coverage").textContent =
    data.surveys.length +
    " rounds across " +
    groups.size +
    " countries in the Demographic and Health Surveys (DHS). Data checked " +
    checked +
    " UTC.";
  byId("credit").textContent = data.credit;
  if (data.source?.startsWith("https://api.dhsprogram.com/"))
    byId("source").href = data.source;
  byId("surprise").hidden = groups.size < 2;
  let state;
  function render(request) {
    state = selection(groups, labels, request);
    const { country, rounds, round, items, item, ranking } = state;
    const stats = comparison(state);
    const { urbanMinusRural } = stats;
    const note = byId("note");
    const invalid =
      (request.country && country !== request.country) ||
      (request.survey && request.survey !== round.id);
    note.textContent = invalid
      ? "That survey is unavailable. Showing " +
        round.name +
        " " +
        round.label +
        "."
      : request.item && item !== request.item
        ? "The previous item is unavailable in this survey. Showing " +
          labels[item].toLowerCase() +
          "."
        : "";
    note.hidden = !note.textContent;
    fillSelect("country", keys, country);
    fillSelect(
      "survey",
      rounds.map((r) => [r.id, r.label]).reverse(),
      round.id,
    );
    fillSelect(
      "item",
      items.map((key) => [key, labels[key]]),
      item,
    );
    byId("round").textContent = round.name + " · " + round.label;
    byId("ranked").replaceChildren(
      ...ranking.map((key) => {
        const button = bar(labels[key], sample(round, key), true);
        button.setAttribute("aria-pressed", String(key === item));
        if (key === "electricity") button.classList.add("electricity");
        button.onclick = () => {
          render({ country, survey: round.id, item: key });
          byId("ranked")
            .querySelector('[aria-pressed="true"]')
            .focus({ preventScroll: true });
        };
        return button;
      }),
    );
    byId("finding").textContent = explain(state, stats, labels);
    byId("areaTitle").textContent = labels[item] + " · " + round.label;
    byId("areas").replaceChildren(
      ...["National", "Urban", "Rural"].map((name, j) =>
        bar(name, sample(round, item, j)),
      ),
    );
    byId("difference").textContent =
      urbanMinusRural === null
        ? "A dash means this survey lacks a figure for that area. Both area estimates are needed to compare them."
        : urbanMinusRural === 0
          ? "The published urban and rural shares were equal."
          : "The urban share was " +
            points(urbanMinusRural) +
            (urbanMinusRural > 0 ? " higher" : " lower") +
            " than the rural share.";
    drawHistory(state, stats, labels[item]);
    const url = new URL(location.href);
    url.search = new URLSearchParams({ country, survey: round.id, item });
    history.replaceState(null, "", url);
    byId("share").href = url.href;
  }
  byId("country").onchange = (event) =>
    render({ country: event.target.value, item: state.item });
  byId("survey").onchange = (event) =>
    render({
      country: state.country,
      survey: event.target.value,
      item: state.item,
    });
  byId("item").onchange = (event) =>
    render({
      country: state.country,
      survey: state.round.id,
      item: event.target.value,
    });
  byId("surprise").onclick = () =>
    render(discover(groups, labels, state.country));
  render(Object.fromEntries(new URLSearchParams(location.search)));
  byId("status").hidden = true;
  byId("explorer").hidden = false;
}

fetch("./data.json")
  .then((response) => {
    if (!response.ok) throw new Error("Survey file unavailable");
    return response.json();
  })
  .then(openSurveys)
  .catch(() => {
    byId("status").textContent =
      "The household surveys could not be loaded. Try refreshing or follow the survey links below.";
  });
