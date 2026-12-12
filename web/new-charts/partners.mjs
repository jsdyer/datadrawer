// Read the public aggregate files on demand. Provider credentials stay in the
// supplying projects. Both charts remain independent of each other's availability.
const number = new Intl.NumberFormat("en-CA", { maximumFractionDigits: 0 });
const monthName = new Intl.DateTimeFormat("en-CA", { month: "long", timeZone: "UTC" });
const months = Array.from({ length: 12 }, (_, i) => monthName.format(Date.UTC(2000, i, 1)));
function el(tag, text = "") {
  const item = document.createElement(tag);
  item.textContent = text;
  return item;
}

export function seasons(area) {
  const hours = new Map();
  for (const row of area.months) {
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(row.month) || hours.has(row.month)
        || !Number.isFinite(row.hours) || row.hours < 0) throw Error("Invalid monthly effort");
    hours.set(row.month, row.hours);
  }
  if (!hours.size) throw Error("No hours");
  const dates = [...hours.keys()].sort();
  const years = [...new Set(dates.map(key => key.slice(0, 4)))];
  const peak = dates.reduce((high, key) => hours.get(key) > hours.get(high) ? key : high);
  return {hours, years, peak};
}

function fishing(section, data) {
  const picker = section.querySelector("select"), grid = section.querySelector(".season");
  const status = section.querySelector("[role=status]"), link = section.querySelector('a[href^="/trawldeck/"]');
  const areas = data.regions.map(r => ({ ...r, ...seasons(r) }));
  for (const area of areas) picker.add(new Option(area.name, area.id));
  function draw() {
    const {name, id, years, peak, hours} = areas[picker.selectedIndex];
    grid.replaceChildren(el("span"), ...months.map(m => el("span", m[0])));
    let last;
    function select(button, date, text) {
      if (last) last.setAttribute("aria-pressed", "false");
      button.setAttribute("aria-pressed", "true");
      last = button;
      const [first, month] = date.split("-");
      const second = years[years.indexOf(first) - 1] || years[1];
      const values = years.map(y => hours.get(y + "-" + month)).filter(Number.isFinite);
      const tip = values.length
        ? " Highest for this month across the years shown · " + number.format(Math.max(...values)) + " hours."
        : "";
      status.textContent = name + " · " + text + "." + tip + " Checked " + data.checked + ".";
      link.href = "/trawldeck/?" + new URLSearchParams({view:"effort", area:id, first, second, month});
    }
    for (const year of years) {
      grid.append(el("strong", year));
      months.forEach((month, index) => {
        const key = year + "-" + String(index + 1).padStart(2,"0");
        const h = hours.get(key);
        const caption = month + " " + year + " · " +
          (h === undefined ? "no estimate" : number.format(h) + " apparent fishing hours");
        const button = el("button", h === undefined ? "–" : "");
        button.title = caption;
        button.setAttribute("aria-label", caption);
        button.setAttribute("aria-pressed", "false");
        if (h !== undefined) {
          button.style.background = "hsl(184 62% " + (92 - 68 * h / (hours.get(peak) || 1)) + "%)";
        }
        button.onclick = () => select(button, key, caption);
        grid.append(button);
        if (key === peak) select(button, key, caption);
      });
    }
  }
  picker.onchange = draw;
  draw();
  picker.parentElement.hidden = grid.hidden = false;
}

export function departments(doc) {
  const rows = doc.departments;
  if (!rows.length || rows.some(r => !/^[a-z0-9-]+$/.test(r.id)
      || !Number.isSafeInteger(r.total) || !Number.isSafeInteger(r.matched)
      || r.total <= 0 || r.matched < 0 || r.matched > r.total)
      || rows.reduce((n, r) => n + r.total, 0) !== doc.total
      || rows.reduce((n, r) => n + r.matched, 0) !== doc.matched)
    throw Error("Invalid coverage totals");
  return rows;
}

function coverage(section, data) {
  const list = section.querySelector(".coverage-bars");
  for (const row of departments(data)) {
    const link = el("a", row.name + " · " + row.matched + " of " + row.total);
    link.href = "/lostcode/federal-repositories/?dept=" + row.id + "#projects";
    const dots = el("div");
    dots.setAttribute("aria-hidden", "true");
    for (let i = 0; i < row.total; i++) dots.append(el("span", i < row.matched ? "●" : "○"));
    link.append(dots);
    list.append(link);
  }
  section.querySelector("[role=status]").textContent =
    data.matched + " of " + data.total + " listings matched on " + data.checked_at.slice(0,10) +
    ". Select a department to see its repositories.";
}

async function show(id, path, render) {
  const section = document.getElementById(id);
  try {
    const response = await fetch(path, { credentials:"omit", referrerPolicy:"no-referrer" });
    if (!response.ok) throw Error("File unavailable");
    render(section, await response.json());
  } catch {
    section.querySelector("[role=status]").textContent =
      "This saved comparison is unavailable. Open the source tool below to check its records.";
  }
}
if (typeof document !== "undefined") {
  show("fishing", "/trawldeck/data/effort.json", fishing);
  show("repository-coverage", "/lostcode/data/heritage.json", coverage);
}
