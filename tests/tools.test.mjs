import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { destinations } from "../web/tools.mjs";
test("every published collection has distinct local destinations with explanations", () => {
  const { drawers } = JSON.parse(
    readFileSync(new URL("../web/data/status.json", import.meta.url)),
  );
  for (const [key, d] of Object.entries(drawers)) {
    const links = destinations(key, d.default || "");
    assert.ok(links.length, key);
    assert.equal(new Set(links.map((t) => t.path)).size, links.length);
    for (const t of links) {
      assert.match(t.path, /^\/[a-z0-9-]+\//);
      assert.ok(t.title && t.description);
    }
  }
});
test("household ratios open the Thai rate panel without passing a ratio as a currency", () => {
  for (const key of ["gdp", "income"])
    assert.equal(destinations("thaidebt", key)[0].path, "/bankrates/#thailand");
});
test("carry only known geographic IDs, including leading zeros and both Langleys", () => {
  assert.equal(
    destinations("bcmun", "15001", "15002")[0].path,
    "/census-lens/?left=2021A00055915001&right=2021A00055915002",
  );
  assert.match(destinations("bcmun", "1003")[0].path, /5901003/);
  assert.equal(destinations("bcmun", "15999")[0].path, "/census-lens/");
  assert.match(
    destinations("move", "Nova Scotia-in", "Ontario-out")[0].path,
    /000212&right=2021A000235/,
  );
});
test("select the exact visit, airport, currency and departure direction", () => {
  assert.equal(
    destinations("webeditions", "canada", "", "2026-12-01T00:00:00Z")[0].path,
    "/govtrackercensus/#visit=2026-12-01T00%3A00%3A00Z&id=canada",
  );
  assert.match(
    destinations("checkpointtime", "Halifax|PBS")[0].path,
    /airport=annual-Halifax/,
  );
  assert.match(destinations("boc", "FXMJPYCAD")[0].path, /series=FXJPYCAD/);
  assert.match(destinations("halifax", "FerryDH")[0].path, /alderney-ferry/);
  assert.match(
    destinations("halifax", "FerryHW")[0].path,
    /halifax-ferry-terminal/,
  );
});
import { organizationLinks } from "../web/trails.mjs";
test("encode company names independently for the five receiving tools", () => {
  const links = organizationLinks("A&B #2").map((x) => x[1]);
  assert.equal(links.length, 5);
  assert.ok(links.includes("/mergerdiary/#q=A%26B+%232"));
  assert.ok(links.includes("/lobbytrail/#query=A%26B+%232"));
  assert.ok(links.includes("/granttrail/#q=A%26B+%232"));
  assert.match(
    destinations("ports", "10 Gbps port")[0].path,
    /service=10\+Gbps\+port#history/,
  );
});
import { satellite } from "../web/trails.mjs";
test("a station day opens the corresponding satellite date and longitude-first extent", () => {
  const u = new URL(satellite("2026-12-01", ["2026-12-08", 49, -123]));
  assert.equal(u.searchParams.get("t"), "2026-12-01");
  assert.equal(u.searchParams.get("v"), "-126.000,47.000,-120.000,51.000");
  assert.match(u.searchParams.get("l"), /Thermal_Anomalies/);
});

test("selected dates, outcomes and streets travel into the detailed tools", () => {
  assert.match(
    destinations("mergers", "CA", "", "2024-01")[0].path,
    /year=2024&outcome=CA&closed=1/,
  );
  assert.match(
    destinations("radar", "weak", "", "2022-05-09")[0].path,
    /b=2022-05-09/,
  );
  assert.match(
    destinations("streets", "MAIN ST", "", "2011-01")[0].path,
    /street=MAIN\+ST&a=1998&b=2011/,
  );
  assert.match(destinations("petitions", "e-7850")[0].path, /id=e-7850/);
});
test("science connections open the matching experiment", () => {
  for (const [k, id, slug] of [
    ["ozone", "minimum", "absorption"],
    ["planets", "microlensing", "lens"],
    ["planets", "all", "transit"],
    ["planets", "radial-velocity", "orbit"],
    ["co2", "", "warming"],
  ])
    assert.ok(
      destinations(k, id).some(
        (t) => t.path === "/sciencearcade/" + slug + "/",
      ),
    );
});

test("the transit chart opens the Canadian MOST size example", () => {
  const link = destinations("planets", "transit").find(
    (t) => t.title === "Science Arcade",
  );
  assert.equal(link.path, "/sciencearcade/transit/#v=1.95,0,0");
  assert.match(link.description, /MOST/);
});
test("Perimeter research charts lead into the linked quantum activities", () => {
  for (const [id, path] of [
    ["talks", "quantum-computer"],
    ["papers", "error-correction"],
    ["postdocs", "canada"],
  ])
    assert.ok(
      destinations("perimeter", id).some(
        (t) => t.path === "/sciencearcade/" + path + "/",
      ),
    );
});
test("the tool supplying a reading is distinct from a related link", () => {
  const path = (...args) => destinations(...args).find((x) => x.supplies)?.path;
  assert.equal(path("pantry", "bread"), undefined);
  assert.equal(
    path("petlicences", "dog|M & M", "", "2020-01"),
    "/petnamewaves/#name=M+%26+M&year=2020",
  );
  assert.equal(
    path("grocer", "bread", "", "1914-01"),
    "/yesterdaysgroceries/#s=urban&p=1914&q=bread.1",
  );
  assert.equal(
    path("parkcounts", "A", "B", "1999-01"),
    "/parkvisits/?first=A&second=B&year=1999-00#explore",
  );
  assert.equal(
    path("fees", "Law|Ontario", "Law|British Columbia", "2025-01"),
    "/tuitiontrail/?field=Law&left=Ontario&right=British+Columbia&year=2025%2F2026#fees",
  );
});

test("saved research and IPv6 links carry the cursor and comparison", () => {
  assert.equal(
    destinations("scititles", "sea-ice", "wildfire", "2020-01")[0].path,
    "/researchledger/?view=trends&index=SciX&topic=sea-ice&other=wildfire&year=2020",
  );
  assert.equal(
    destinations("medtitles", "microplastics", "", "2021-01")[0].path,
    "/researchledger/?view=trends&index=PubMed&topic=microplastics&year=2021",
  );
  assert.equal(
    destinations("routetables", "route-views.sg", "route-views.linx", "2017-01-01")[0].path,
    "/routearchaeologist/?view=collectors&measure=v6&a=route-views.sg&b=route-views.linx&date=2017-01-01",
  );
  assert.equal(destinations("medtitles", "private text")[0].path, "/researchledger/?view=trends");
});

test("reviewed Canadian market keys and the Halifax airport carry across tools", () => {
  const url = (k,id) => new URL(destinations(k,id)[0].path, "https://coolcode.ca");
  assert.equal(url("nsboardings","yhz").searchParams.get("airport"), "annual-Halifax/Robert L Stanfield International, Nova Scotia");
  assert.match(url("carents","r184").searchParams.get("market"), /^Vancouver,/);
  assert.equal(url("cavacancy","v5").searchParams.get("unit"), "Apartment - 2 bedrooms");
  assert.equal(url("carents","v5").searchParams.has("market"), false);
  assert.equal(url("cahousing","h11-2").searchParams.get("province"), "British Columbia");
});

test("reviewed Canadian charts retain the selected period and source", () => {
  const link = (k, id, date) => destinations(k, id, "", date)[0].path;
  assert.match(link("iqaluiteggs", "iqaluit", "2013-01"), /item=eggs-large#history/);
  assert.equal(link("albertaprograms", "programs", "2025-10"), "/carecompass/alberta-history/?month=2025-12");
  assert.equal(link("albertaprograms", "programs", "2026-07"), "/carecompass/alberta-history/?month=2026-09");
  assert.equal(link("ssctarget", "monthly", "2026-10"), "/servicepromise/incidents/#metric=ssc&month=2026-10&period=monthly");
  assert.match(link("borderstandards", "pacific", "2024-08"), /port=pacific-highway&month=2024-08/);
  assert.match(link("bcclosures", "closed", "2021-01"), /year=2021&road=route%3AHighway\+3&kind=closed&season=11#hh-season/);
});
