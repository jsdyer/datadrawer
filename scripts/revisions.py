"""Index real retained editions, without turning metadata changes into data revisions."""
from collections import defaultdict
import json
from archive import read, save


def classify(a, b, unit):
    if not a:
        return "added"
    if not b:
        return "removed"
    if (a["name"], a.get("unit", unit)) != (b["name"], b.get("unit", unit)):
        return "definition"
    if a["value"] != b["value"]:
        return "availability" if None in (a["value"], b["value"]) else "changed"
    return "same"


def summary(before, after, unit):
    a, b = ({r["id"]: r for r in e["rows"]} for e in (before, after))
    changes = {"changed": 0, "coverage": 0, "same": 0}
    for k in a.keys() | b.keys():
        kind = classify(a.get(k), b.get(k), unit)
        changes[kind if kind in changes else "coverage"] += 1
    return changes


def generate(stage):
    root = stage / "data"
    if not (root / "status.json").exists() or not (stage / "revisions").is_dir():
        return
    catalog, dates = {}, {}
    count = numeric = edits = 0
    status = read(root / "status.json")
    for k, meta in sorted(status["drawers"].items()):
        latest = read(root / k / "index.json")["latest"]
        periods = {}
        for file in sorted({r["file"] for r in latest.values()}):
            by_date = defaultdict(list)
            for item in read(root / k / file):
                by_date[item["period"]].append(item)
            for t, versions in by_date.items():
                if len(versions) < 2:
                    continue
                last = versions[-1]
                if t in periods or last["hash"] != latest[t]["hash"]:
                    raise ValueError(f"Revision archive mismatch for {k} {t}")
                counts = summary(versions[0], last, meta.get("unit", ""))
                count += 1
                numeric += bool(counts["changed"])
                edits += counts["changed"]
                periods[t] = dict(file=file, editions=len(versions), first=versions[0]["hash"],
                                  last=last["hash"], **counts)
        if periods:
            catalog[k] = dict(name=meta["name"], rate=meta.get("period", "year" if k == "licences" else "month"),
                              default=meta.get("default", ""), unit=meta.get("unit", ""),
                              url=meta["url"], publisher=meta.get("publisher", ""), periods=periods)
            dates[k] = sorted(periods)
    save(stage / "revisions/index.json", dict(checked=status["attempted"], count=count,
         numeric=numeric, changes=edits, drawers=catalog))
    # Local lookup for chart menus. Avoid fetching the full index on the wall.
    routes = stage / "routes.mjs"
    if routes.exists():
        routes.write_text(routes.read_text().replace("/* period index */ {}", json.dumps(dates, separators=(",", ":"))))
