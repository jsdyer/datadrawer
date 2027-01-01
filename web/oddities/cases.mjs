import { dates, filterDates } from "./model.mjs";

const byId = id => document.getElementById(id);
const links = [...byId("index").querySelectorAll("a")];
const cases = links.map(a => byId(a.hash.slice(1)));
const picker = byId("pick");
links.forEach((a,i) => picker.add(new Option((i + 1) + " · " + a.textContent, a.hash)));
byId("case-count").textContent = cases.length;
let busy = false;

function table(rows) {
  const input = byId("permit"), filter = byId("where");
  const size = 8;
  function show(start = 0) {
    const subset = filterDates(rows, input.value, filter.value);
    const page = subset.slice(start, start + size);
    byId("results").replaceChildren(...page.map(values => {
      const line = document.createElement("tr");
      values.forEach((v,i) => {
        const cell = document.createElement(i ? "td" : "th");
        if (!i) cell.scope = "row";
        cell.textContent = v;
        line.append(cell);
      });
      return line;
    }));
    byId("matches").textContent = page.length
      ? (start + 1) + "–" + (start + page.length) + " of " + subset.length
      : "No matching changes";
    byId("prev").disabled = !start;
    byId("next").disabled = start + size >= subset.length;
    byId("prev").onclick = () => show(start - size);
    byId("next").onclick = () => show(start + size);
  }
  input.oninput = filter.onchange = () => show();
  show();
  byId("search").hidden = false;
}

async function loadTable() {
  if (busy || !byId("search").hidden) return;
  busy = true;
  const status = byId("load-status");
  status.textContent = "Reading the saved comparison…";
  try {
    const response = await fetch("./permit-dates.csv");
    if (!response.ok) throw new Error("Missing CSV");
    table(dates(await response.text()));
    status.textContent = "";
  } catch {
    status.textContent = "Couldn’t load the table. Try the CSV link or reload the page.";
  } finally {
    busy = false;
  }
}

function navigate(focus) {
  const selected = Math.max(0, links.findIndex(a => a.hash === location.hash));
  links.forEach((a,i) => {
    if (i === selected) a.setAttribute("aria-current","page");
    else a.removeAttribute("aria-current");
    cases[i].hidden = i !== selected;
  });
  const current = cases[selected];
  picker.value = links[selected].hash;
  document.title = links[selected].textContent + " · Data oddities · Data Drawer";
  for (const [id,delta] of [["back",-1],["forward",1]]) {
    const target = links[(selected + delta + links.length) % links.length];
    byId(id).href = target.hash;
    byId(id).textContent = delta < 0 ? "← " + target.textContent : target.textContent + " →";
  }
  if (current.id === "vancouver") loadTable();
  if (focus) {
    byId("story").focus({preventScroll:true});
    document.querySelector(".layout").scrollIntoView({block:"start"});
  }
}
picker.onchange = () => { location.hash = picker.value; };
window.addEventListener("hashchange", () => {
  if (location.hash !== "#story") navigate(true);
});
picker.parentElement.hidden = false;
byId("move").hidden = false;
document.body.classList.add("ready");
navigate(false);
