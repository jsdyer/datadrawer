"""Build a compact, searchable chart index from each period's selected edition."""

import json, math
from findings import find
from pictures import Pictures
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path


def read(p):
    return json.loads(p.read_text())


def generate(stage):
    root = stage / "data"
    if not (root / "status.json").exists():
        return
    pictures = Pictures(stage)
    result = {}
    discoveries = {}
    annual = defaultdict(dict)
    comparisons = {}
    for k, d in read(root / "status.json")["drawers"].items():
        if not d["periods"]:
            continue
        folder = root / k
        index = read(folder / "index.json")["latest"]
        # A new month initially has only one check. Dropping the previous
        # bucket then removes every fast chart, even when its history is valid.
        # Anchor the bounded preview to the last saved UTC day, not build time.
        periods = sorted(index)
        if d["minutes"] == 0 and "T" in periods[-1]:
            start = (date.fromisoformat(periods[-1][:10]) - timedelta(days=30)).isoformat()
            periods = [t for t in periods if t >= start]
            index = {t: index[t] for t in periods}
        versions = {}
        for name in sorted({v["file"] for v in index.values()}):
            for item in read(folder / name):
                if index.get(item["period"], {}).get("hash") == item["hash"]:
                    versions[item["period"]] = item
        if set(versions) != set(index):
            raise ValueError("Missing dates in " + k)
        # Newer revisions can be appended after later dates. Keep dated
        # sources chronological so identical charts keep the same digest.
        versions = {t: versions[t] for t in periods}
        if d.get("adapter") == "seasonpairs":
            from drawers.seasonpairs import publish
            publish(root, k, versions)
        if k == "railfreight":
            from drawers.rail_freight import publish as publish_rail
            publish_rail(root, k, versions)
        step = d.get("interval_months") or {"year": 12, "quarter": 3, "month": 1}.get(
            d.get("period")
        )
        months = [12 * int(t[:4]) + int(t[5:7]) for t in periods]
        gaps = {
            i
            for i in range(1, len(months))
            if step and months[i] - months[i - 1] > step
        }
        rows = defaultdict(dict)
        names = {}
        changed = set()
        for i, t in enumerate(periods):
            for r in versions[t]["rows"]:
                prior = names.get(r["id"])
                if prior and prior.get("unit", d["unit"]) != r.get("unit", d["unit"]):
                    changed.add(r["id"])
                names[r["id"]] = r
                if r["value"] is not None:
                    rows[r["id"]][i] = r["value"]
        if (d.get("indicator") and d.get("period") == "year" and
                d.get("url", "").startswith("https://data.worldbank.org/indicator/")):
            # Use all archived readings. Chart preview paths are deliberately thinned.
            start, end = int(periods[0][:4]), int(periods[-1][:4])
            dates = {int(t[:4]): i for i, t in enumerate(periods)}
            areas = {}
            for code, row in names.items():
                if len(rows[code]) < 2:
                    continue
                if row.get("unit", d["unit"]) != d["unit"]:
                    raise ValueError("Mixed units for annual comparison " + k)
                areas[code] = {"name": row["name"], "start": start,
                               "values": [rows[code].get(dates.get(year)) for year in range(start, end+1)]}
            if len(areas) > 1:
                comparisons[k] = d["name"]
                target = root / "pairs"
                target.mkdir(exist_ok=True)
                meta = {key: d[key] for key in ["url", "name", "notes", "unit", "indicator", "terms", "checked"]}
                (target/(k + ".json")).write_text(json.dumps(dict(meta, areas=areas),
                    separators=(",", ":"), ensure_ascii=False, allow_nan=False))
        units = {key: r.get("unit", d["unit"]) for key, r in names.items()}
        # Use the selected archived edition, so a revised document follows its own point.
        documents = {}
        if d.get("adapter") in ("seasonpairs", "regional_life", "open_world") or d.get("reader") == "canadian_life" or d.get("sources") or d.get("api_access") or d.get("adapter") == "reviewed" or d.get("reader") in ("regional_sources", "agency_statistics", "public_catalogues", "federal_series", "public_programmes", "marine_safety", "civic_files", "civic_queries", "regulatory_series", "overseas", "agency_series", "crawl", "global_series", "networks", "world_data") or k in ("uscomplaints", "usdebt", "treasuryrates", "inflation", "realgrowth", "waterstress"):
            for t, edition in versions.items():
                for row in edition["rows"]:
                    url = row.get("document") or row.get("source") or edition["source"]
                    if not url.startswith("https://"):
                        raise ValueError("Invalid document link")
                    detail = row.get("detail", "")
                    # Keep full precision, grid location and definitions in the
                    # archive receipt. The slider already shows the value.
                    if k in ("hotdays", "onlinesales"):
                        detail = ""
                    if k == "usagencies":
                        detail = "Fiscal year ending in September"
                    if k == "leavinghome":
                        detail = row["profile"]["notes"].get("T", "")
                    if k in ("inflation", "realgrowth"):
                        # Both countries share an edition. Keep series and country
                        # identifiers in the archive and name the edition just once.
                        detail = " · ".join(detail.split(" · ")[:2])
                    receipt = [url, detail]
                    if k == "jmasakura":
                        receipt.append(row["opening_source"])
                    documents.setdefault(row["id"], {})[t] = receipt
        # A small, dated JSON lookup is easier to inspect than a global ZIP.
        # The evidence panel retains the exact bulk source and archive edition.
        if k in ("homiciderate", "dptcoverage", "importtariffs", "seaparks"):
            for t, edition in versions.items():
                for row in edition["rows"]:
                    code = row["id"]
                    url = (f"https://api.worldbank.org/v2/country/{code}/indicator/"
                           f"{d['indicator']}?date={t[:4]}&format=json")
                    documents.setdefault(code, {})[t] = [url, row["detail"]]
        if k in ("eurohicp", "cacsi", "cahealthspend", "studyenrol"):
            flags = {t: {r["id"]: r["observation_flag"] for r in edition["rows"] if r.get("observation_flag")}
                     for t, edition in versions.items()}
            d = dict(d, flags={t: values for t, values in flags.items() if values})
        if k == "euenergy":
            d = dict(d, provisional={
                t: [r["id"] for r in edition["rows"] if r["detail"] == "Provisional"]
                for t, edition in versions.items()
            })
        if k == "fees":
            d = dict(
                d,
                preliminary=sorted(
                    t
                    for t, edition in versions.items()
                    if any(" · preliminary" in r["detail"] for r in edition["rows"])
                ),
            )
        # Attach the breakdown from exactly the same revision as each point.
        profiles = {}
        if d.get("exhibit"):
            t = max(versions)
            pictures.exhibit(k, d, t, index[t])
        if d.get("adapter") == "profiles" or d.get("breakdown"):
            for t, edition in versions.items():
                for r in edition["rows"]:
                    profile = r["profile"]
                    if k == "ukcomplaints":
                        profile = dict(products=profile, licence=r["licence_record"])
                    profiles.setdefault(r["id"], {})[t] = profile
            if k == "moonlight":
                profiles["pages"] = {
                    t[:4]: edition["rows"][0]["second"] for t, edition in versions.items()
                }
        if not d.get("exhibit"):
            pictures.add(k, d, periods, rows, names, units, step, changed, documents, profiles,
                         cpi_editions=versions if k == "localcpi" else None)
        # Keep the exact readings here. Long chart previews deliberately skip points.
        if d.get("period") == "year" and not d.get("categorical") and k != "nzdecades":
            for t, edition in versions.items():
                year = t[:4]
                if k in annual[year]:
                    raise ValueError("Multiple annual periods in " + k)
                annual[year][k] = [
                    [r["id"], r["name"], r.get("unit", d["unit"]), r["value"]]
                    for r in edition["rows"]
                    if r["value"] is not None
                ]
        discoveries[k] = find(
            k, periods, rows, units, step, d.get("categorical", False)
        )
        cards = []
        for key, r in names.items():
            values = rows[key]
            points = list(values)
            if len(points) > 100:
                # Keep the extrema of each interval, including the endpoints.
                size = math.ceil(len(points) / 48)
                bins = [points[i : i + size] for i in range(0, len(points), size)]
                points = sorted(
                    {
                        points[0],
                        points[-1],
                        *(
                            fn(chunk, key=values.get)
                            for chunk in bins
                            for fn in (min, max)
                        ),
                    }
                )
            line = []
            prev = None
            for i in points:
                if prev is not None and any(
                    j not in values or j in gaps for j in range(prev + 1, i + 1)
                ):
                    line.append(None)
                line.append([i, round(values[i], 6)])
                prev = i
            cards.append([key, r["name"], r.get("unit", d["unit"]), line, len(values)])
        cards.sort(
            key=lambda x: (
                x[0] != d["default"],
                d["default"].lower() not in x[1].lower(),
                -x[4],
                x[1],
            )
        )
        result[k] = {"dates": periods, "cards": cards}
    if comparisons:
        (root / "pairs" / "index.json").write_text(json.dumps(comparisons, ensure_ascii=False))
    pictures.finish()
    # Match World Bank economy codes only. Keep missing years distinct from zero.
    lines = {}
    for year, readings in sorted(annual.items()):
        for k in ("phones", "mobile", "broadband"):
            for code, name, unit, value in readings.get(k, []):
                if unit != "subscriptions per 100 people":
                    raise ValueError("Review telecom units in " + k)
                entry = lines.setdefault(code, {"name": name, "years": {}})
                entry["name"] = name
                entry["years"].setdefault(year, {})[k] = value
    if lines:
        folder = root / "telecom"
        folder.mkdir(exist_ok=True)
        names = {}
        for code, item in lines.items():
            if not code.isascii() or not code.isalnum():
                raise ValueError("Unexpected World Bank code")
            names[code] = item["name"]
            (folder / (code + ".json")).write_text(
                json.dumps(item["years"], separators=(",", ":"), allow_nan=False)
            )
        (folder / "index.json").write_text(json.dumps(names, ensure_ascii=False))
    years = root / "years"
    years.mkdir(exist_ok=True)
    for year, readings in annual.items():
        (years / (year + ".json")).write_text(
            json.dumps(
                readings, ensure_ascii=False, separators=(",", ":"), allow_nan=False
            )
        )
    (years / "index.json").write_text(json.dumps(sorted(annual)))
    (root / "discoveries.json").write_text(
        json.dumps(discoveries, separators=(",", ":"), allow_nan=False)
    )
    (root / "charts.json").write_text(
        json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    )
