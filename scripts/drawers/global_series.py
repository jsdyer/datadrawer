"""Public aggregates. Store the query or report and the inputs behind each reading."""

import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from urllib.parse import urlencode
from bs4 import BeautifulSoup
from drawers import row


def require(ok, message):
    if not ok:
        raise ValueError(message)


def whole(value):
    require(re.fullmatch(r"[0-9]+", str(value)), "Expected a nonnegative count")
    return int(value)


def fireballs(meta, fetch):
    result = json.loads(fetch("fireballs", meta["feed"]))
    require(
        result["signature"]["version"] == "1.2" and len(result["data"]) == whole(result["count"]),
        "Review JPL version or record count",
    )
    col = result["fields"].index("date")
    dates = [datetime.strptime(x[col], "%Y-%m-%d %H:%M:%S") for x in result["data"]]
    require(len(set(dates)) == len(dates), "Repeated fireball time")
    months = defaultdict(Counter)
    for t in dates:
        if t.year >= meta["start"]:
            months[t.year][t.month] += 1
    for y, counts in sorted(months.items()):
        # These are counts of catalogue entries. An empty month says nothing
        # about the number of fireballs that actually occurred.
        latest = max(d for d in dates if d.year == y)
        yield str(y), row(
            "reports",
            "Fireballs in the JPL catalogue",
            sum(counts.values()),
            f"Last listed event that year · {latest:%Y-%m-%d} UTC",
            profile=[counts[m] for m in range(1, 13)],
        )


def complaints(meta, fetch):
    data = json.loads(fetch("fcc", meta["feed"]))
    require(0 < len(data) < 1000, "Check FCC grouping or row limit")
    groups = defaultdict(dict)
    for item in data:
        y, category = item["year"], item["issue_type"]
        require(
            re.fullmatch(r"20\d\d", y)
            and category in meta["categories"]
            and category not in groups[y],
            "Review FCC category or year",
        )
        groups[y][category] = whole(item["reports"])
    for y, counts in sorted(groups.items()):
        if int(y) < meta["start"]:
            continue
        require(set(meta["required"]) <= counts.keys(), "Incomplete FCC year")
        total = sum(counts.values())
        for category, n in counts.items():
            yield y, row(
                meta["categories"][category],
                category + " · FCC submissions",
                n,
                f"{n:,} of {total:,} records created in {y}",
                profile=counts,
            )
        yield y, row(
            "all",
            "All FCC submissions in this file",
            total,
            "Grouped by the year of creation",
            profile=counts,
        )


def gao_table(html, end):
    labels = [
        "cases filed",
        "cases closed",
        "merit (sustain + deny) decisions",
        "number of sustains",
        "sustain rate",
        "effectiveness rate",
    ]
    for table in BeautifulSoup(html, "html.parser").select("table"):
        rows = [
            [re.sub(r"\s+", " ", c.get_text(" ", strip=True)).lower() for c in tr.select("td,th")]
            for tr in table.select("tr")
        ]
        if not rows or [s.replace(" ", "") for s in rows[0][1:]] != [
            f"fy{end-i}" for i in range(5)
        ]:
            continue
        selected = rows[1:7]
        require(
            [r[0].split("[")[0].strip() for r in selected] == labels
            and all(len(r) == 6 for r in selected),
            "Review GAO headings",
        )
        for i in range(1, 6):
            values = []
            for j, r in enumerate(selected):
                token = r[i].split()[0].replace(",", "")
                require(token.endswith("%") == (j >= 4), "Review GAO units")
                values.append(whole(token.removesuffix("%")))
            filed, closed, merits, upheld, rate, relief = values
            require(
                0 <= upheld <= merits <= closed
                and merits > 0
                and abs(100 * upheld / merits - rate) <= 0.51
                and relief <= 100,
                "Review GAO denominators",
            )
            yield end - i + 1, values
        return
    raise ValueError("Missing GAO five-year table")


def protests(meta, fetch):
    listing = BeautifulSoup(fetch("reports", meta["feed"]), "html.parser")
    reports = {int(y): url for y, url in meta["anchors"].items()}
    found = []
    for a in listing.select("a[href]"):
        m = re.search(
            r"bid protest annual report.*?fiscal year\s+(20\d\d)", a.get_text(" ", strip=True), re.I
        )
        if m:
            y = int(m[1])
            found.append(y)
            if y > max(map(int, meta["anchors"])):
                require(
                    re.fullmatch(r"/products/gao-[a-z0-9-]+", a["href"]), "Review GAO report link"
                )
                reports[y] = "https://www.gao.gov" + a["href"]
    require(found and max(found) >= max(reports), "Missing latest GAO listing")
    latest = {}
    for end, url in sorted(reports.items()):
        for y, values in gao_table(fetch("gao" + str(end), url), end):
            latest[y] = values, url, end
    require(set(latest) == set(range(min(latest), max(found) + 1)), "Gap in GAO years")
    labels = [
        ("filed", "Cases filed"),
        ("closed", "Cases closed"),
        ("merits", "Decisions on the merits"),
        ("upheld", "Protests sustained"),
        ("rate", "Sustain rate"),
        ("relief", "Effectiveness rate"),
    ]
    for y, (values, url, edition) in sorted(latest.items()):
        for (key, label), value in zip(labels, values):
            unit = "%" if key in ("rate", "relief") else "cases"
            yield str(y), row(
                key,
                label,
                value,
                f"US fiscal year {y} · FY{edition} five-year table",
                unit=unit,
                source=url,
                profile=values,
            )


def refugees(meta, fetch):
    # The last row can still be mid-year after January 1. Only a later
    # reporting year releases it. The fixed query ceiling is not a data date.
    url = meta["feed"]
    data = json.loads(fetch("refugees", url))
    require(data["page"] == data["maxPages"] == 1, "Review UNHCR pagination")
    years = sorted(whole(item["year"]) for item in data["items"])
    require(
        years
        and years[-1] <= datetime.now(timezone.utc).year
        and years == list(range(meta["start"], years[-1] + 1)),
        "Review UNHCR year coverage",
    )
    for item in data["items"]:
        y = whole(item["year"])
        require(item["coo_id"] == item["coa_id"] == "-", "Expected worldwide UNHCR totals")
        if y < years[-1]:
            yield str(y), row(
                "refugees",
                "Refugees under UNHCR’s mandate",
                whole(item["refugees"]),
                "Worldwide · end of year · UNHCR refugees field",
                source=url,
            )


def healthy(meta, fetch):
    data = json.loads(fetch("who", meta["feed"]))
    require("@odata.nextLink" not in data, "Incomplete WHO response")
    seen = set()
    for item in data["value"]:
        code = item["SpatialDim"]
        if code not in meta["places"] or item["SpatialDimType"] != "COUNTRY":
            continue
        require(
            item["IndicatorCode"] == "WHOSIS_000002"
            and item["TimeDimType"] == "YEAR"
            and item["Dim1"] == "SEX_BTSX"
            and not (item["Dim2"] or item["Dim3"]),
            "Review WHO series",
        )
        y = whole(item["TimeDim"])
        v, lo, hi = [float(item[f]) for f in ("NumericValue", "Low", "High")]
        require(0 <= lo <= v <= hi <= 120, "Review WHO interval")
        url = (
            meta["feed"].split("?")[0]
            + "?"
            + urlencode(
                {"$filter": f"SpatialDim eq '{code}' and TimeDim eq {y} and Dim1 eq 'SEX_BTSX'"}
            )
        )
        yield str(y), row(
            code,
            meta["places"][code],
            v,
            f"WHO uncertainty range {lo:g} to {hi:g} years · both sexes · {code}",
            source=url,
        )
        seen.add(code)
    require(seen == meta["places"].keys(), "Missing WHO country")


def sdg(meta, fetch):
    series = meta["series"]
    catalogue = json.loads(fetch("series", meta["catalogue"]))
    edition = next(s["release"] for s in catalogue if s["code"] == series)
    require(re.fullmatch(r"20\d\d\.[\w.]+", edition), "Review SDG release")
    areas = meta["areas"]
    for offset in range(0, len(areas), 6):
        batch = areas[offset : offset + 6]
        url = meta["feed"] + "&" + urlencode({"areaCode": batch, "pageSize": 2000}, doseq=True)
        data = json.loads(fetch("sdg" + str(offset), url))
        require(
            data["totalPages"] == data["pageNumber"] == 1
            and data["totalElements"] == len(data["data"]),
            "Incomplete SDG page",
        )
        seen = set()
        for item in data["data"]:
            if item["dimensions"] != meta["dimensions"]:
                continue
            code, year, attrs = item["geoAreaCode"], item["timePeriodStart"], item["attributes"]
            require(
                code in batch
                and int(year) == year
                and item["series"] == series
                and item["indicator"] == [meta["sdg"]]
                and attrs["Units"] == "PERCENT",
                "Review SDG series or units",
            )
            value = float(item["value"])
            require(math.isfinite(value) and 0 <= value <= 100, "Review SDG percentage")
            detail = " · ".join(
                filter(
                    None,
                    [
                        f"UN SDG {meta['sdg']} · release {edition}",
                        item["source"],
                        "Nature " + attrs["Nature"],
                        *(item.get("footnotes") or []),
                    ],
                )
            )
            yield str(int(year)), row(code, item["geoAreaName"], value, detail, source=url)
            seen.add(code)
        require(seen == set(batch), "No comparable SDG rows for " + str(sorted(set(batch) - seen)))


def commons_url(meta):
    # Omitting date asks this UN instance for the whole history. A literal
    # wildcard returns successful but empty entities on this endpoint.
    return (
        meta["feed"]
        + "?"
        + urlencode(
            {
                "variable.dcids": meta["variable"],
                "entity.dcids": ["country/" + code for code in meta["places"]],
                "select": ["entity", "variable", "date", "value", "facet"],
            },
            doseq=True,
        )
    )


def commons(meta, fetch):
    url = commons_url(meta)
    data = json.loads(fetch(meta["id"], url))
    require(not data.get("nextPageToken"), "Incomplete UN Data Commons result")
    entities = data["byVariable"][meta["variable"]]["byEntity"]
    for code, name in meta["places"].items():
        facets = entities["country/" + code].get("orderedFacets", [])
        require(len(facets) == 1, "Review missing or competing UN sources for " + code)
        series = facets[0]
        source = data["facets"][series["facetId"]]
        require(
            source["provenanceId"] == meta["provider"]
            and source["unit"] == meta["measure"]
            and source["observationPeriod"] == "P1Y",
            "Review UN source, period or unit",
        )
        values = series["observations"]
        require(
            len(values) == series["obsCount"] > 0
            and min(v["date"] for v in values) == series["earliestDate"]
            and max(v["date"] for v in values) == series["latestDate"],
            "Incomplete UN series",
        )
        for v in values:
            require(re.fullmatch(r"20\d\d|19\d\d", v["date"]), "Expected an annual UN date")
            detail = f"{meta['variable']} · country/{code} · {source['provenanceId']}"
            yield v["date"], row(code, name, float(v["value"]), detail, source=url)


def records(meta, fetch):
    return {
        "fireballs": fireballs,
        "fcc": complaints,
        "gaobids": protests,
        "displacement": refugees,
        "healthyears": healthy,
        "sdg": sdg,
        "commons": commons,
    }[meta["format"]](meta, fetch)
