import {samples, sizes, readDays, trend} from "./check-model.mjs";

const $ = id => document.getElementById(id);
const n = num => num.toLocaleString("en-CA");
const MB = bytes => (bytes/1e6).toFixed(2) + " MB";
function item(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}
function bar(label, ratio, amount) {
  const row = item("div", "");
  row.className = "sizeRow";
  const line = item("span", "");
  line.setAttribute("aria-hidden","true");
  line.style.setProperty("--length", (ratio*100)+"%");
  row.append(item("span", label), line, item("b", amount));
  return row;
}

const fileChoice = $("fileChoice");
fileChoice.add(new Option("Both files", ""));
samples.forEach((s,i) => fileChoice.add(new Option(s.name, i)));
function drawFiles() {
  const {body, decoded, reduction} = sizes(fileChoice.value === "" ? samples : [samples[fileChoice.value]]);
  $("fileBars").replaceChildren(bar("Unpacked", 1, MB(decoded)), bar("Transferred", body/decoded, MB(body)),
    item("strong", (100*reduction).toFixed(1)+"% smaller in transit"));
  $("fileMath").textContent = n(decoded)+" bytes unpacked minus "+n(body)+" bytes transferred leaves "+n(decoded-body)+" bytes saved.";
}
fileChoice.onchange = drawFiles;
drawFiles();

const status = $("dayStatus"), names = $("familyChoice"), dates = $("endDate");
function display(archive) {
  if (!archive.families.length) {
    status.textContent = "Waiting for the first published sizes. Robot Watch holds each UTC day for another 24 hours after it closes. A name needs at least ten requests that day.";
    return;
  }
  for (const name of archive.families) names.add(new Option(name,name));
  if (archive.families.includes("CoolCode checks")) names.value = "CoolCode checks";
  for (const day of [...new Set([archive.through, ...archive.days.keys()])].sort().reverse()) dates.add(new Option(day,day));
  $("trendControls").hidden = false;
  function draw() {
    const rows = trend(archive,names.value,dates.value);
    const max = Math.max(1,...rows.map(r=>r.value?.mean ?? 0));
    const count = rows.filter(r=>r.value).length;
    status.textContent = "Published sizes for "+names.value+" · "+count+" of "+rows.length+
      (rows.length === 1 ? " day." : " days.")+" Dashes mean missing or withheld. Partial days cover fewer hours. Sampled figures are estimates.";
    const output = $("dayBars");
    output.replaceChildren(item("h3","Average response size per request in bytes"));
    for (const {day,value} of rows) {
      const row = bar(day,(value?.mean ?? 0)/max,value ? n(Math.round(value.mean))+" B" : "—");
      if (value) row.append(item("small",[n(value.bytes)+" bytes ÷ "+n(value.requests)+" requests",
          value.sampled && "sampled", value.partial && "partial day"].filter(Boolean).join(" · ")));
      output.append(row);
    }
  }
  names.onchange = dates.onchange = draw;
  draw();
}
async function load() {
  try {
    const response = await fetch("/robotwatch/data/requests.json", {
      credentials:"omit", referrerPolicy:"no-referrer", redirect:"error", signal:AbortSignal.timeout(15000)
    });
    if (!response.ok) throw new Error("Archive unavailable");
    display(readDays(await response.json()));
  } catch {
    status.textContent = "The public archive is unavailable. The compression example still works. ";
    const retry = item("button","Try again");
    retry.onclick = () => { status.textContent = "Reading public figures…"; load(); };
    status.append(retry);
  }
}
load();
