// Old bookmarks, including fragment-only links, open the full explorer.
function archive() {
  const p = new URLSearchParams(location.search);
  return (
    p.get("view") === "archive" ||
    [
      "drawer",
      "id",
      "search",
      "scope",
      "kind",
      "year",
      "month",
      "mix",
      "compare",
      "from",
      "to",
    ].some((k) => p.has(k)) ||
    (!!location.hash &&
      !["#main", "#prints"].includes(location.hash) &&
      document
        .getElementById("archiveView")
        ?.content.getElementById(location.hash.slice(1)) != null)
  );
}
const old = archive();
const template = document.getElementById("archiveView");
const legacy = new URLSearchParams(location.search);
if (legacy.get("apis")==="1") {
  const q = new URLSearchParams({scope:"notes"});
  if (legacy.get("apiQuery")) q.set("apiQuery",legacy.get("apiQuery"));
  location.replace("./tool-apis/?"+q);
} else if (legacy.get("view") === "checks") {
  const checks = document.getElementById("checksView");
  document.querySelector("main").remove();
  checks.replaceWith(checks.content);
  document.title = "How big is a web request? | Data Drawer · CoolCode";
  await import("./checks.mjs");
} else if (old) {
  document.querySelector("main").remove();
  template.replaceWith(template.content);
  await import("./app.mjs");
} else {
  window.addEventListener("hashchange", () => {
    if (archive()) location.reload();
  });
  await import("./wall.mjs");
}
