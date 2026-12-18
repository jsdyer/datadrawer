import { csv } from "./model.mjs";
import { totalsCSV } from "./nz-decades.mjs";

// A browser can load the directory and the plotted values on opposite sides
// of a deployment. Reject mixed editions before drawing or exporting.
export function validateCard(card, data) {
  const fail = () => { throw Error("Chart does not match its directory entry"); };
  if (data?.slug !== card.slug || data.title !== card.title) fail();
  if (data.exhibit) {
    if (data.exhibit !== card.k || data.period !== card.start || card.style !== "interactive") fail();
    return data;
  }
  const query = new URL(data.record, "https://coolcode.ca/datadrawer/").searchParams;
  if (query.get("drawer") !== card.k || query.get("id") !== card.id ||
      query.get("compare") !== (data.other || null)) fail();
  const { points, pos } = data;
  if (!Array.isArray(points) || !points.length || !Array.isArray(pos) ||
      pos.length !== points.length || points[0][0] !== card.start ||
      points.at(-1)[0] !== card.end || !points.some(r => r[0] === data.focus)) fail();
  for (const [i, row] of points.entries()) {
    if (!Array.isArray(row) || row.length !== (data.other ? 3 : 2) ||
        typeof row[0] !== "string" || (i && row[0] <= points[i - 1][0]) ||
        !row.slice(1).some(Number.isFinite) ||
        !row.slice(1).every(n => Number.isFinite(n) || (data.other && n === null)) ||
        !Array.isArray(pos[i]) || pos[i].length !== 2 || !pos[i].every(Number.isFinite)) fail();
  }
  return data;
}

export async function readCard(card, signal) {
  const revision = card.rev ? "?v=" + encodeURIComponent(card.rev) : "";
  const response = await fetch("./feed/" + encodeURIComponent(card.slug) + ".json" + revision, {signal});
  if (!response.ok) throw Error("Chart unavailable");
  const bytes = await response.arrayBuffer();
  if (card.rev && globalThis.crypto?.subtle) {
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    const prefix = Array.from(hash.slice(0, 12), v => v.toString(16).padStart(2, "0")).join("");
    if (prefix !== card.rev) throw Error("Chart edition changed");
  }
  return validateCard(card, JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(bytes)));
}

// Use a long table so a missing observation stays beside its own series ID.
// Periods are the archive keys, including January keys for annual series.
export function chartCSV(card, data) {
  validateCard(card, data);
  const g = card.group;
  if (card.k === "nzdecades") return totalsCSV(card.id, data.points, g.checked);
  const rows = [["period_key", "frequency", "collection", "series_id", "series",
    "value", "unit", "observation_note", "source", "source_url", "last_checked", "attribution", "terms_url"]];
  for (const [date, ...values] of data.points) {
    values.forEach((value, i) => {
      const id = i ? data.other : card.id;
      const flag = data.comparison?.flags?.[date]?.[id] ||
        (data.comparison?.provisional?.[date]?.includes(id) ? "provisional" : "");
      rows.push([date, g.rate, card.k, id, data.legend[i] || data.name, value, data.unit,
        value == null ? "No reading" : flag, g.publisher, data.documents?.[date]?.[0] || g.url, g.checked, g.credit || g.publisher, g.licence || ""]);
    });
  }
  return csv(rows);
}
