"""Separate services called by Data Drawer from evidence about other tools."""
from archive import read, save
from pathlib import Path
from urllib.parse import urlsplit
import re

HERE = Path(__file__).resolve().parent
OTHER_INPUTS = {
    "BGS earthquake GeoRSS": "GeoRSS feed",
    "CMS Medicaid data catalogue": "DCAT catalogue file",
    "NOAA Historical Chart Catalogue search": "HTML results",
}
SNAPSHOTS = {"dropday", "dolfields", "gazetteerplaces", "provincialland"}
SHARED = [
    ("Fraser River daily discharge at Hope", "Snow Courses", "snowcourses/fraser.json", "new-charts/#peaks"),
    ("Federal election results on common boundaries", "Ballot History", "ballothistory/data/boundaries.json", "new-charts/#voting"),
    ("Wave height forecasts and observations", "Buoy Bench", "buoybench/data/waves.json", "new-charts/#height"),
    ("Beach samples and precipitation", "Beach Sheet", "beachsheet/data/rain.json", "new-charts/#samples"),
    ("Geological intervals in selected wells", "Well Layers", "welllayers/data/logs.json", "new-charts/#layers"),
    ("Monthly apparent fishing hours by area", "Trawl Deck", "trawldeck/data/effort.json", "new-charts/#fishing"),
    ("Federal repository archive coverage", "Lost Code", "lostcode/data/heritage.json", "new-charts/#repository-coverage"),
    ("Crop production, harvested area and yield", "Harvest Compare", "harvestcompare/data/index.json", "compare-places/?topic=crops"),
    ("Hourly Alberta power prices", "Alberta Electric System Operator (AESO) via Grid Pulse", "gridpulse/market-data/captures/aeso.json", "new-charts/#alberta-market"),
    ("Monthly aircraft movements", "Plane Here", "planehere/airport-traffic/data/traffic.json", "compare-places/?topic=airports"),
    ("Monthly UK home prices", "Housing Pulse", "housing-pulse/data/uk/AveragePrice.json", "compare-places/?topic=homes"),
]

def split_charts(directory, register):
    active, related, saved = [], [], []
    for service in register["active"]:
        for c in service["collections"]:
            d = directory[c["id"]]
            c["cards"] = d["charts"]
            c["interval_minutes"] = d.get("minutes")
            c["incomplete"] = d.get("incomplete", False)
            if c["id"] in SNAPSHOTS:
                c["compare"] = "snapshots/?drawer=" + c["id"]
            if d.get("pictures"):
                c["wall"] = d["pictures"]
        formats = {"page": "Published table", "file": "Published file"}
        kinds = {c.get("kind", "api") for c in service["collections"]}
        if len(kinds) > 1:
            raise ValueError("Use distinct service names for different access methods")
        kind = OTHER_INPUTS.get(service["name"]) or formats.get(kinds.pop())
        if kind:
            related.append(dict(service, kind=kind))
        else:
            active.append(service)
    for key, d in directory.items():
        if d["method"] == "copy" and d.get("first"):
            saved.append(dict(name=d["collection"], publisher=d["publisher"],
                              file=next(iter(d["links"].values())), chart=d["archive"]))
    for name, publisher, path, view in SHARED:
        saved.append(dict(name=name, publisher=publisher, file="https://coolcode.ca/"+path, chart=view))
    ids = {c["id"] for s in active for c in s["collections"]}
    counts = dict(apis=len(active), collections=len(ids),
                  wall_cards=sum(directory[k]["charts"] for k in ids),
                  wall_apis=sum(any(c["cards"] for c in s["collections"]) for s in active))
    charts = dict(schema="coolcode.chart-apis.v2", counts=counts, active=active)
    references = dict(schema="coolcode.chart-references.v1", other_inputs=related, saved_series=saved)
    pending = dict(schema="coolcode.research.v1", candidates=register["candidates"],
                   awaiting_first_capture=register["awaiting_first_capture"])
    return charts, references, pending

def tool_register(doc):
    tools, counts = {}, {}
    for slug, record in doc["tools"].items():
        if slug == "datadrawer" or not re.fullmatch(r"[a-z0-9-]+", slug):
            raise ValueError(f"Invalid other tool {slug}")
        if not re.fullmatch("[0-9a-f]{40}", record["revision"]):
            raise ValueError(f"Review revision missing for {slug}")
        seen = set()
        for item in record["services"]:
            key = (item["name"].casefold(), item["host"])
            if key in seen or not item["name"] or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]+", item["host"]):
                raise ValueError(f"Invalid source for {slug} {key}")
            seen.add(key)
            if item["kind"] not in ("api", "feed") or not item["evidence"]:
                raise ValueError(f"Missing evidence for {slug} {key}")
            for proof in item["evidence"]:
                u = urlsplit(proof)
                if (u.scheme != "https" or u.netloc != "github.com" or u.query
                    or not re.fullmatch(r"/jsdyer/("+re.escape(slug)+r"|jsdyer\.github\.io)/blob/[a-f0-9]{40}/[^?#]+", u.path)
                    or not re.fullmatch(r"L[1-9][0-9]*", u.fragment)):
                    raise ValueError(f"Bad source link for {slug} {key}")
        tools[slug] = record
    for kind in ("api", "feed"):
        rows = [(slug,item) for slug, r in tools.items() for item in r["services"] if item["kind"] == kind]
        counts[kind] = dict(uses=len(rows),tools=len({s for s,_ in rows}))
    return dict(schema="coolcode.other-tool-sources.v1", reviewed=doc["reviewed"],
                catalogue=doc["catalogue"], reviewed_tools=len(tools), counts=counts, tools=tools)

def publish(stage, directory, register):
    data = stage / "data"
    for name, record in zip(("api-register", "chart-references", "planned-apis"), split_charts(directory, register)):
        save(data / (name + ".json"), record)
    save(data / "tool-apis.json", tool_register(read(HERE / "tool-sources.json")))
