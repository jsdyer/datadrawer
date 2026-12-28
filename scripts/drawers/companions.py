"""Small measured series from other published CoolCode tools."""

from drawers import *
from datetime import date
import re
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo



# Individual provinces only. The national, East, West, Prairie and Maritime
# totals overlap them, so do not add regional subtotals or infer missing rows.
PROVINCES = {
    "3": "Prince Edward Island", "4": "Nova Scotia", "5": "New Brunswick",
    "6": "Quebec", "7": "Ontario", "9": "Manitoba", "10": "Saskatchewan",
    "11": "Alberta", "12": "British Columbia", "13": "Newfoundland and Labrador",
}


def percent_share(part, total):
    if any(type(n) is not int or n < 0 for n in (part, total)) or part > total:
        raise ValueError("Invalid part or total")
    if total:
        return round(100 * part / total, 3)


def local_shares(doc, url):
    months, airports = doc["months"], doc["airports"]
    if (len({a["id"] for a in airports}) != len(airports)
            or any(len(a["values"]) != len(months) for a in airports)
            or not months or sorted(set(months)) != months):
        raise ValueError("Incomplete airport traffic series")
    for i, month in enumerate(months):
        rows = []
        for a in airports:
            total, other, local = a["values"][i]
            if local is None or total is None:
                continue
            if other is not None and local + other != total:
                raise ValueError("Aircraft movement totals disagree")
            share = percent_share(local, total)
            if share is not None:
                rows.append(row(a["id"], a["name"], share,
                                f"{local:,} local movements out of {total:,} total"))
        yield month, url, rows


def crop_shares(doc, url):
    national = {year: (tonnes, flag) for year, tonnes, _, flag, _ in doc["1"]}
    if len(national) != len(doc["1"]):
        raise ValueError("Repeated national crop year")
    series = defaultdict(list)
    for key, label in PROVINCES.items():
        for year, tonnes, _, flag, _ in doc.get(key, []):
            if tonnes is None:
                continue
            total, total_flag = national[year]
            if total is None:
                continue
            share = percent_share(tonnes, total)
            if share is not None:
                marks = [f"{place} {code}" for place, code in
                         ((label, flag), ("Canada", total_flag)) if code]
                detail = f"{tonnes:,} tonnes out of {total:,} in Canada"
                if marks:
                    detail += " · flags " + ", ".join(marks)
                series[year].append(row(key, label, share, detail))
    for year, values in sorted(series.items()):
        yield f"{year}-01", url, values


def eu_starts(doc, url):
    cutoff = date.fromisoformat(doc["checked"]).year
    projects = doc["projects"]
    if len(projects) != doc["canada"] or len({p[0] for p in projects}) != len(projects):
        raise ValueError("Incomplete or repeated CORDIS projects")
    counts = defaultdict(Counter)
    for p in projects:
        if not p[3]:
            continue
        year = date.fromisoformat(p[3]).year
        if year >= cutoff:
            continue
        participants = {i for i, _ in p[7] if doc["organizations"][i][4] == "CA"}
        if not participants:
            raise ValueError("Project with no Canadian participation")
        counts[year]["all"] += 1
        counts[year]["multiple" if len(participants) > 1 else "one"] += 1
    labels = {"all": "All projects with Canadian participants",
              "one": "One Canadian organisation", "multiple": "Two or more Canadian organisations"}
    for year, series in sorted(counts.items()):
        yield f"{year}-01", url, [row(key, label, series[key],
                                     f"Of {series['all']:,} projects starting in {year}")
                                 for key, label in labels.items()]


def us_filings(doc, url):
    if doc["source"] != "https://lda.gov/api/v1/filings/" or not doc["notice"].strip():
        raise ValueError("Missing LDA credit")
    access = date.fromisoformat(doc["checked"][:10]).isoformat()
    credit = f"U.S. Senate Office of Public Records · LDA.gov accessed {access}. {doc['notice']}"
    categories = {"noActivity": "No activity", "reports": "Standard reports",
                  "amendments": "Amended reports"}
    for i, q in enumerate(doc["quarters"]):
        year, quarter = 2020 + i // 4, i % 4 + 1
        if (q["year"], q["quarter"]) != (year, quarter) or any(
                type(q[key]) is not int or q[key] < 0 for key in categories):
            raise ValueError("Invalid LDA quarterly series")
        yield f"{year}-{3*quarter - 2:02}", url, [
            row(key, label, q[key], f"{year} Q{quarter} · {label}", attribution=credit)
            for key, label in categories.items()
        ]


def series(k, doc, url):
    if k == "uslobbyreports":
        yield from us_filings(doc, url)
    elif k == "localmovements":
        yield from local_shares(doc, url)
    elif k == "canolashare":
        yield from crop_shares(doc, url)
    elif k == "cordisstarts":
        yield from eu_starts(doc, url)
    elif k in ("scititles", "medtitles"):
        library = "SciX" if k == "scititles" else "PubMed"
        years = doc["years"]
        topics = doc["series"][library]
        if (not years or not all(type(y) is int and 1800 <= y < 3000 for y in years)
                or years != list(range(years[0], years[-1] + 1))
                or not topics or any(len(v) != len(years) for v in topics.values())):
            raise ValueError("Incomplete title history")
        for i, year in enumerate(years):
            rows = []
            for title, counts in sorted(topics.items()):
                key = re.sub("[^a-z0-9]+", "-", title.lower()).strip("-")
                if type(counts[i]) is not int or counts[i] < 0 or not key:
                    raise ValueError("Invalid title count or topic")
                rows.append(row(key, title[0].upper() + title[1:], counts[i],
                                f'{library} · “{title}” in the title · publication year {year}'))
            yield f"{year}-01", url, rows
    elif k == "routetables":
        # Separate IPv6 views. A prefix may be visible at multiple collectors.
        for stamp, sites in sorted(doc["observations"].items()):
            if date.fromisoformat(stamp).isoformat() != stamp:
                raise ValueError("Invalid collector date")
            rows = []
            for site, counts in sorted(sites.items()):
                if (not re.fullmatch(r"[a-zA-Z0-9._-]{1,64}", site)
                        or not isinstance(counts, list) or len(counts) != 4):
                    raise ValueError("Invalid collector")
                prefixes, peers = counts[1], counts[3]
                if prefixes is None or peers in (None, 0):
                    continue
                if any(type(v) is not int or v < 0 for v in (prefixes, peers)):
                    raise ValueError("Invalid RouteViews count")
                rows.append(row(site, site, prefixes, f"{peers:,} IPv6 peers at midnight UTC"))
            if rows:
                yield stamp, url, rows
    elif k == "radar":
        for x in doc:
            if x["valid"] <= 0 or not 0 <= x["dark"] <= 100:
                raise ValueError("Invalid radar fraction")
            yield x["day"], x["url"], [
                row(
                    "weak",
                    "Red River · weak radar returns",
                    x["dark"],
                    f"{x['valid']:,} valid cells · {x['id']}",
                )
            ]
    elif k == "mergers":
        years = defaultdict(Counter)
        for x in doc:
            if x["end"]:
                years[x["end"][:4]][x["outcome"]] += 1
        names = {
            "ARC": "Advance ruling certificates",
            "NAL": "No action letters",
            "CA": "Consent agreements",
            "TA": "Abandoned by parties",
            "JD": "Judicial decisions",
            "Other": "Other outcome",
            "Ongoing": "Dated rows marked ongoing",
        }
        # A correction can remove the last dated example of an outcome.
        # Keep every historical series comparable, including explicit zeros.
        codes = sorted(names.keys() | {code for v in years.values() for code in v})
        for y, v in sorted(years.items()):
            yield y + "-01", url, [
                row(
                    "all",
                    "All concluded review rows",
                    sum(v.values()),
                    "Both Bureau reports, by conclusion year",
                )
            ] + [
                row(code, names.get(code, code), v[code], "Bureau outcome " + code)
                for code in codes
            ]
    elif k == "streets":
        for y in doc["years"]:
            yield str(y) + "-01", url, [
                row(
                    name,
                    "Vancouver · " + name,
                    v.get(str(y), 0),
                    "All retained statuses on this street spelling",
                )
                for name, v in doc["streets"].items()
            ]
    elif k == "petitions":
        days = defaultdict(list)
        for x in doc["items"]:
            for day, n in dict(x["history"]).items():
                days[day].append(
                    row(
                        x["id"],
                        x["id"]
                        + " · "
                        + x["subject"]
                        + " · "
                        + ", ".join(x["keywords"]),
                        n,
                        "Last saved total that UTC day · signing deadline "
                        + x["deadline"],
                    )
                )
        for day, rows in sorted(days.items()):
            yield day, url, rows
    elif k == "outages":
        v = doc["version"]
        local = datetime.strptime(v, "%Y%m%d%H%M%S").replace(
            tzinfo=ZoneInfo("America/Toronto")
        )
        if local.utcoffset() != local.replace(fold=1).utcoffset():
            raise ValueError("Ambiguous utility clock, skip this edition")
        t = local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        active = [r for r in doc["events"] if r["last"] == v]
        n = sum(bool(r["history"][-1][1]) for r in active)
        note = (
            "Utility edition "
            + v
            + " · "
            + str(doc["ambiguous"])
            + " ambiguous rows omitted"
        )
        yield t, "https://pannes.hydroquebec.com/pannes/donnees/v3_0/bismarkers" + v + ".json", [
            row("all", "Sampled Québec outages", len(active), note),
            row("timed", "With a return estimate", n, note),
            row("unknown", "Without an estimate", len(active) - n, note),
        ]
    else:
        raise ValueError("Unknown collection")


def collect_source(meta, seed, index, errors):
    url = meta["feed"]
    body = (seed / meta["id"]).read_bytes() if seed else get(url)
    rows = list(series(meta["id"], json.loads(body), url))
    if not rows:
        raise ValueError("Missing companion observations")
    observed = now()
    revision = sha(body)
    for t, u, values in rows:
        if meta["id"] == "petitions":
            for x in values:
                x["source"] = (
                    "https://www.ourcommons.ca/petitions/en/Petition/Details?Petition="
                    + x["id"]
                )
        if meta["id"] == "streets":
            suffix = (
                "-1997-to-2012"
                if t[:4] <= "2012"
                else "-2013-to-2024" if t[:4] <= "2023" else ""
            )
            for x in values:
                x["source"] = (
                    "https://opendata.vancouver.ca/explore/dataset/business-licences"
                    + suffix
                    + "/table/"
                )
        yield t, u, values, observed, revision
