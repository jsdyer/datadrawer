import { ordinal } from "./compare.mjs";

const size = 24;
const month = /^\d{4}-(0[1-9]|1[012])$/;
const valid = row => Array.isArray(row) && Number.isFinite(row[0]) &&
  row.slice(1, 3).every(v => Number.isFinite(v) && v > 0) && /^v\d+$/.test(row[3]);

// Restrict the game to the all-items index in the same Canadian table.
export function regions(data) {
  return Object.keys(data.labels)
    .filter(k => k !== "CAN" && data.drawerFor[k] === "localcpi" &&
      data.labels[k].endsWith(" · all items"))
    .map(k => [k, data.labels[k].split(" · ")[0]])
    .sort((a,b) => a[1].localeCompare(b[1], "en-CA"));
}

export function sharedMonths(data, code) {
  if (!regions(data).some(([k]) => k === code) || data.drawerFor.CAN !== "localcpi") return [];
  const country = data.places.CAN, area = data.places[code];
  if (!country || !area) return [];
  return Object.keys(country)
    .filter(m => month.test(m) && valid(country[m]) && valid(area[m]))
    .sort();
}

export function targets(months) {
  return months.filter((m,i) => i >= size-1 && ordinal(m)-ordinal(months[i-size+1]) === size-1);
}

export function roundFor(data, code, end, cut) {
  const months = sharedMonths(data, code);
  if (!targets(months).includes(end)) return null;
  const stop = months.indexOf(end)+1;
  const dates = months.slice(stop-size, stop);
  const index = cut === null ? size-7 : dates.indexOf(cut);
  if (index < size-13 || index >= size-1) return null;
  const rows = dates.map(m => ({m, country: data.places.CAN[m], local: data.places[code][m]}));
  const name = regions(data).find(([k]) => k === code)[1];
  return {code, name, rows, index, end, cut:dates[index]};
}

// An addition after the chosen window leaves links playable. A revision to
// any of the two series inside it must be acknowledged before a new game.
export async function challengeLink(round) {
  const {code, rows, end, cut} = round;
  const bytes = new TextEncoder().encode(JSON.stringify([code, rows]));
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  const edition = Array.from(new Uint8Array(digest,0,12), b => b.toString(16).padStart(2,"0")).join("");
  return new URLSearchParams({challenge:code, end, cut, edition});
}

export function clues(round, revealed) {
  const {rows,index} = round;
  return rows.map(({m,country,local},i) =>
    ({m, country:country[0], local:i <= index || revealed ? local[0] : null}));
}

export function limits(round) {
  const values = clues(round, false).flatMap(r => r.local === null ? [r.country] : [r.country,r.local]);
  const min = Math.min(...values), max = Math.max(...values);
  const pad = Math.max(2, (max-min)/2);
  return [Math.floor(min-pad),Math.ceil(max+pad)];
}

export function gap(a,b) {
  const delta = Math.round((a-b)*10)/10;
  if (delta === 0) return "the same as";
  return Math.abs(delta).toFixed(1) + " percentage point" +
    (Math.abs(delta) === 1 ? "" : "s") + (delta > 0 ? " above" : " below");
}
