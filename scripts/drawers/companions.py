"""Small measured series from other published CoolCode tools."""

from drawers import *
from datetime import date
import re
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo


def series(k, doc, url):
    if k in ("scititles", "medtitles"):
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
        codes = sorted({x for v in years.values() for x in v})
        names = {
            "ARC": "Advance ruling certificates",
            "NAL": "No action letters",
            "CA": "Consent agreements",
            "TA": "Abandoned by parties",
            "JD": "Judicial decisions",
            "Other": "Other outcome",
        }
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
