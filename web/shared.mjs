export const $ = (id) => document.getElementById(id);
export function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
// Keep archived hashes intact and send visitors to the replacement export.
export function currentExport(url) {
  const lunar = "https://science.nasa.gov/specials/apps/dial-a-moon/jsons/years/";
  if (url === "https://svs.gsfc.nasa.gov/vis/a000000/a005500/a005587/mooninfo_2026.json")
    return lunar + "mooninfo_2026.json";
  if (url === "https://svs.gsfc.nasa.gov/vis/a000000/a005600/a005691/mooninfo_2027.json")
    return lunar + "mooninfo_2027.json";
  return String(url).replace(
    /^(https:\/\/data\.(?:novascotia\.ca|calgary\.ca|seattle\.gov))\/api\/views\/([a-z0-9]{4}-[a-z0-9]{4})\/rows\.csv\?accessType=DOWNLOAD$/,
    "$1/api/v3/views/$2/export.csv",
  );
}
export function link(text, url) {
  const a = el("a", text);
  const u = new URL(currentExport(url), location.href);
  if (u.origin === location.origin || u.protocol === "https:") a.href = u.href;
  return a;
}
export async function get(url, options) {
  const r = await fetch(url, options);
  if (!r.ok) throw Error("Archive request failed");
  return r.json();
}
export function select(id, options, value) {
  const s = $(id);
  s.replaceChildren(...options.map(([v, t]) => new Option(t, v)));
  if (options.some(([v]) => String(v) === String(value))) s.value = value;
  return s.value;
}
export const query = () => new URLSearchParams(location.search);
let firstChart = true;
export function state(obj) {
  const u = new URL(location.href);
  const filters = ["kind", "year", "mix"].map((k) => [
    k,
    u.searchParams.get(k),
  ]);
  u.search = "";
  for (const [k, v] of filters) if (v) u.searchParams.set(k, v);
  for (const [k, v] of Object.entries(obj))
    if (v != null && v !== "") u.searchParams.set(k, v);
  // Opening the directory also prepares a chart in the background. Keep
  // the requested directory URL intact when that chart finishes loading.
  if (!(firstChart && location.hash === "#updates" && query().get("view") === "archive"))
    history.replaceState(null, "", u);
  firstChart = false;
  u.hash = "explore";
  if ($("share")) $("share").href = u.href;
}
export function fail(e) {
  console.error(e);
  $("notice").hidden = false;
  $("notice").textContent =
    "These saved records could not load. Try reloading or open the collection status below.";
}
export function status(d) {
  $("notice").hidden = !d.errors?.length;
  if (d.errors?.length)
    $("notice").textContent =
      "Some checks were incomplete. Earlier records remain available. See the collection status for details.";
  if ($("checked"))
    $("checked").textContent = "Last check attempted " + stamp(d.attempted);
}
export const stamp = (s) =>
  s
    ? s.slice(0, 16).replace("T", " ") + (s.includes("T") ? " UTC" : "")
    : "Date unavailable";
export const fmt = (x) =>
  Number(x).toLocaleString("en-CA", {
    maximumFractionDigits: Math.abs(Number(x)) < 2 ? 6 : 2,
  });
export const fold = (s) =>
  String(s ?? "")
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase();
// Place and spending category names can also occur in collection keywords.
// Require them on the series itself. Keep national searches collection-wide.
export function seriesTerms(names) {
  return new Set(fold(names.join(" ")).split(/[^\p{L}\p{N}]+/u)
    .filter(w => w.length >= 3 && w !== "canada"));
}
export function download(name, text, type) {
  const a = el("a");
  a.download = name;
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
export function svg(tag, attrs = {}, text) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (text != null) n.textContent = text;
  return n;
}
