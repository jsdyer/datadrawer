import { $, el } from "../shared.mjs";

import { candidates } from "./permit-case.mjs";

for (const [id, possible, saved, source] of candidates) {
  const item = el("tr");
  const number = el("th", id);
  number.scope = "row";
  const cell = el("td");
  const link = el("a", possible);
  link.href = source;
  link.referrerPolicy = "no-referrer";
  link.setAttribute("aria-label", id + " · evidence for " + possible);
  cell.append(link);
  item.append(number, cell, el("td", saved));
  $("permit-pairs").append(item);
}

const form = $("permit-form");
const input = $("permit-id");
const feedback = $("permit-status");
const list = $("permit-events");
let version = 0;

function clearResults() {
  ++version;
  feedback.textContent = "";
  list.replaceChildren();
  list.hidden = true;
}

function entry({observed, issuedate, area}) {
  const row = el("li");
  const stamp = el("time", "Saved " + observed.slice(0, 16).replace("T", " ") + " UTC");
  stamp.dateTime = observed;
  row.append(stamp);
  if (issuedate) {
    row.append(el("strong", "Issued " + issuedate), el("span", area || "No area listed"));
  } else {
    row.append(el("span", "Absent from this copy. The permit’s status is unknown."));
  }
  return row;
}

input.addEventListener("input", clearResults);
form.addEventListener("submit", async event => {
  event.preventDefault();
  clearResults();
  const permit = input.value.trim().toUpperCase();
  if (!/^[A-Z0-9]+(?:-[A-Z0-9]+)*$/.test(permit)) {
    feedback.textContent = "Use letters, numbers and hyphens, for example BP-2017-00761.";
    input.focus();
    return;
  }
  const request = version;
  feedback.textContent = "Checking the saved permit lists…";
  try {
    const { lookup } = await import("./permit-log.mjs");
    const events = await lookup(permit);
    // Ignore an older request if the reader edits the number or submits again.
    if (request !== version) return;
    if (!events.length) {
      feedback.textContent = permit + " was not found in the saved copies. Check the number and include any hyphens.";
      return;
    }
    list.replaceChildren(...events.map(entry));
    list.hidden = false;
    feedback.textContent = permit + " · " + (events.length === 1
      ? "One saved entry. No later change recorded."
      : events.length + " entries, including the first appearance.");
  } catch {
    if (request === version) feedback.textContent = "Couldn’t load the saved permit lists. Please try again.";
  }
});

export function showPermitHistory(show) {
  $("permit-trail").hidden = !show;
  if (!show) clearResults();
}
