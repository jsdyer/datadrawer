import { $, el, link } from "./shared.mjs";
import { setupDirectory } from "./directory.mjs";
import { availableTours } from "./tours.mjs";

const number = value => value.toLocaleString("en-CA");
const button = (text, action) => {
  const control = el("button", text);
  control.type = "button";
  control.onclick = action;
  return control;
};
function panel(id, trigger) {
  const dialog = $(id), open = $(trigger);
  open.setAttribute("aria-haspopup", "dialog");
  open.setAttribute("aria-controls", id);
  open.onclick = () => {
    dialog.showModal();
    dialog.scrollTop = 0;
  };
  dialog.querySelector(".panelTop button").onclick = () => dialog.close();
  dialog.onclick = event => {
    if (event.target !== dialog) return;
    const box = dialog.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right ||
        event.clientY < box.top || event.clientY > box.bottom) dialog.close();
  };
  window.addEventListener("popstate", () => dialog.close());
}

// The menu remains usable while the chart index loads or if that request fails.
export function setupMenu() {
  $("directLinks").after(document.querySelector(".drawer-views"));
  panel("ways", "openWays");
  $("openWays").disabled = false;
}

function tourIcon(id) {
  const paths = {
    halifax: "M4 15l-1-4 9-3 9 3-1 4M6 10V5h12v5M12 8v8m-2-11V3h4v2M2 18q2 2 5 0 2 2 5 0 2 2 5 0 2 2 5 0",
    sky: "M6 15a7 7 0 1 1 3 3 M5 12q-10 13 9 1T19 8M4 3v4M2 5h4",
    web: "M4 3h16v13H4zM8 20h8m-4-4v4M8 7l3 2-3 2m5 0h3",
    breakfast: "M5 20v-9C-4 2 17 0 21 6q1 3-2 5v9zM9 10h.5m4 4h.5M14 8h.5",
    showtime: "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6M5 12a7 7 0 0 1 7-7m7 7a7 7 0 0 1-7 7",
    spring: "M12 21v-9M12 17q-8 0-8-5 8 0 8 5m0 3q0-7 8-7-1 7-8 7M12 5Q9 1 6 3q0 9 6 9t6-9q-3-2-6 2",
  };
  const ns = "http://www.w3.org/2000/svg";
  const icon = document.createElementNS(ns, "svg");
  const path = document.createElementNS(ns, "path");
  icon.setAttribute("viewBox", "0 0 24 24");
  icon.setAttribute("aria-hidden","true");
  path.setAttribute("d", paths[id] || "M4 5h16v14H4zM8 10h8m-8 4h5");
  icon.append(path);
  return icon;
}

export function setupExplorer(cards, navigate) {
  const groups = new Map(cards.map(c => [c.k, c.group.name]));
  const bySlug = new Map(cards.map(c => [c.slug, c]));
  const tours = availableTours(cards);
  $("catalogSize").textContent = number(cards.length) + " charts  /  " + number(groups.size) + " collections";
  panel("tourPicker", "openTours");
  setupDirectory(cards, filters => navigate(filters, true));
  $("openTours").disabled = !tours.length;
  for (const {id, title, description, stops} of tours) {
    const choice = button("", () => {
      $("tourPicker").close();
      navigate({tour:id, card:stops[0].slug}, true);
    });
    choice.dataset.tour = id;
    const info = el("small", stops.length + " charts →");
    info.prepend(tourIcon(id));
    choice.append(info, el("strong", title), el("span", description));
    $("tourChoices").append(choice);
  }
  $("asList").onclick = () => navigate({layout:"list"});
  $("asCards").onclick = () => navigate({layout:""});
  $("collectionFilter").onchange = event => navigate({group:event.target.value, card:"", at:"", pin:""});
  $("backToSearch").onclick = () => {
    window.scrollTo(0, 0);
    $("q").focus({preventScroll:true});
  };
  const back = () => {
    $("backToSearch").hidden = $("main").classList.contains("stream") || $("main").classList.contains("touring") || window.scrollY < window.innerHeight;
  };
  window.addEventListener("scroll", back, {passive:true});

  function guide(p) {
    const tour = !p.stream && !p.guess && tours.find(t => t.id === p.tour);
    const host = $("tourGuide");
    host.replaceChildren();
    host.hidden = !tour;
    $("main").classList.toggle("touring", !!tour);
    if (!tour) return;
    const {title, stops} = tour;
    const i = Math.max(0, stops.findIndex(s => s.slug === p.card));
    const top = el("div", null, "guideTop");
    top.append(el("strong", title), button("Exit tour ×", () => navigate({}, true)));
    const steps = el("div", null, "guideSteps");
    const go = index => navigate({tour:tour.id, card:stops[index].slug}, true);
    const prev = button("← Back", () => go(i-1));
    prev.disabled = !i;
    const last = i === stops.length-1;
    const next = button(last ? "More tours" : "Next →", () => last ? $("openTours").click() : go(i+1));
    steps.append(prev, el("span", (i+1) + " of " + stops.length), next);
    host.append(top, el("p", stops[i].prompt), steps);
    return {...bySlug.get(stops[i].slug), tourDates:stops[i].dates};
  }

  function refine(p, all, list) {
    back();
    $("layouts").hidden = !!(p.stream || p.guess || p.tour);
    $("asCards").setAttribute("aria-pressed", String(!list));
    $("asList").setAttribute("aria-pressed", String(list));
    const filter = $("collectionFilter"), tags = $("filterTags");
    tags.replaceChildren();
    filter.hidden = true;
    if (!p.stream && !p.tour) {
      for (const key of ["q","topic","group","period","shelf","guess"]) {
        if (!p[key]) continue;
        const name = key === "group" ? groups.get(p.group) || "Collection" :
          key === "guess" ? "Guess first" : $(key).selectedOptions?.[0]?.text || p[key];
        const tag = button(name + " ×", () => navigate({[key]:"", card:"", at:"", pin:""}));
        tag.setAttribute("aria-label","Remove filter " + name);
        tags.append(tag);
      }
      if (p.q || p.topic || p.shelf || p.period || p.group) {
        const counts = new Map();
        for (const c of all) counts.set(c.k, (counts.get(c.k) || 0) + 1);
        if (counts.size > 1) {
          const choices = [...counts.keys()].sort((a,b) => groups.get(a).localeCompare(groups.get(b), "en-CA"));
          filter.replaceChildren(new Option("All " + counts.size + " collections", ""),
            ...choices.map(k => new Option(groups.get(k) + " (" + number(counts.get(k)) + ")", k)));
          filter.value = counts.has(p.group) ? p.group : "";
          filter.hidden = false;
        }
      }
    }
    $("refine").hidden = !tags.childElementCount && filter.hidden;
  }
  const picks = tours.flatMap(t => t.stops.map(s => bySlug.get(s.slug)));
  return {guide, refine, opening: seed => picks.length ? picks[seed % picks.length] : null};
}

// List pages use only the index, without downloading any of the chart files.
export function listRow(c, href, open) {
  const row = link("", href);
  row.className = "chartRow";
  row.dataset.slug = c.slug;
  const title = el("span");
  title.append(el("strong", c.title), el("small", c.group.name + " · " + c.group.publisher));
  const from = c.start?.slice(0,4), to = c.end?.slice(0,4);
  const period = from === to ? from : [from,to].filter(Boolean).join("–");
  row.append(title, el("span", c.group.topic, "topicLabel"), el("span", period, "rowPeriod"));
  row.onclick = e => {
    if (e.ctrlKey || e.shiftKey || e.altKey || e.metaKey || e.button !== 0) return;
    e.preventDefault();
    open();
  };
  return row;
}
