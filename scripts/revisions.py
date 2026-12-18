"""Index real retained editions, without turning metadata changes into data revisions."""
from collections import defaultdict
from datetime import datetime
from hashlib import sha256
import json
from math import isfinite
import re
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


def rows_by_id(edition):
    rows = {}
    for r in edition["rows"]:
        if r["id"] in rows:
            raise ValueError("Duplicate record ID in revision data")
        if r["value"] is not None and (type(r["value"]) not in (int, float) or not isfinite(r["value"])):
            raise ValueError("Expected a numeric revision value or a blank")
        rows[r["id"]] = r
    return rows


def summary(before, after, unit):
    a, b = rows_by_id(before), rows_by_id(after)
    changes = {"changed": 0, "coverage": 0, "same": 0}
    for k in a.keys() | b.keys():
        kind = classify(a.get(k), b.get(k), unit)
        changes[kind if kind in changes else "coverage"] += 1
    return changes


def recent_pair(key, period, versions, meta):
    # Equal timestamps are legitimate for multiple inventory editions
    # archived in a single import. Retain publication order for these.
    times = [datetime.fromisoformat(v["observed"].replace("Z", "+00:00")) for v in versions]
    if any(t.tzinfo is None for t in times) or sorted(times) != times:
        raise ValueError(f"Saved editions out of order for {key} {period}")
    before, after = versions[-2:]
    a, b = rows_by_id(before), rows_by_id(after)
    unit = meta.get("unit", "")
    records = []
    for k in sorted(a.keys() & b.keys(), key=lambda i: (i != meta.get("default"), b[i]["name"], i)):
        x, y = a[k], b[k]
        if classify(x, y, unit) != "changed":
            continue
        record = dict(id=k, name=y["name"], unit=y.get("unit", unit), x=x["value"], y=y["value"])
        # Save the original warning for the two matched cells only.
        for tag, row in (("earlier", x), ("later", y)):
            if re.search(r"\b(provisional|preliminary|partial|incomplete)\b", row.get("detail", ""), re.I):
                record[tag] = row["detail"]
        records.append(record)
    return dict(drawer=key, period=period, first=before["hash"], last=after["hash"],
                observed=before["observed"], saved=after["observed"], records=records)


def generate(stage):
    root = stage / "data"
    if not (root / "status.json").exists() or not (stage / "revisions").is_dir():
        return
    catalog, dates, recent = {}, {}, []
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
                pair = recent_pair(k, t, versions, meta)
                last_counts = counts if len(versions) == 2 else summary(versions[-2], last, meta.get("unit", ""))
                if last_counts["changed"] != len(pair["records"]):
                    raise ValueError(f"Latest numeric revision count mismatch for {k} {t}")
                if pair["records"]:
                    recent.append(pair)
                count += 1
                numeric += bool(counts["changed"])
                edits += counts["changed"]
                periods[t] = dict(file=file, editions=len(versions), first=versions[0]["hash"],
                                  last=last["hash"], **counts)
                if len(versions) > 2:
                    periods[t]["previous"] = pair["first"]
                    periods[t]["adjacent"] = last_counts
        if periods:
            catalog[k] = dict(name=meta["name"], rate="decade" if k == "nzdecades" else meta.get("period", "year" if k == "licences" else "month"),
                              default=meta.get("default", ""), unit=meta.get("unit", ""),
                              url=meta["url"], publisher=meta.get("publisher", ""), periods=periods)
            dates[k] = sorted(periods)
    recent.sort(key=lambda r: (r["saved"], r["period"]), reverse=True)
    total = sum(len(r["records"]) for r in recent)
    save(stage / "revisions/recent.json", dict(checked=status["attempted"], pairs=recent))
    digest = sha256((stage / "revisions/recent.json").read_bytes()).hexdigest()
    save(stage / "revisions/index.json", dict(checked=status["attempted"], count=count, latest_hash=digest,
         numeric=numeric, changes=edits, latest_changes=total, drawers=catalog))
    # Local lookup for chart menus. Avoid fetching the full index on the wall.
    routes = stage / "routes.mjs"
    if routes.exists():
        routes.write_text(routes.read_text().replace("/* period index */ {}", json.dumps(dates, separators=(",", ":"))))
