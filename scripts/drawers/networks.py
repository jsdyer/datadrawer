"""Aggregate public records without storing individual complaints or registry records."""

import calendar
import csv
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup
from drawers import row
from drawers.global_series import require, whole


def now():
    return datetime.now(timezone.utc)


def number(n):
    return whole(str(n).strip().removeprefix("$").replace(",", ""))


def banks(d, fetch):
    doc = json.loads(fetch("banks", d["feed"]))
    require(len(doc["data"]) == doc["meta"]["total"], "Truncated FDIC summary")
    years = set()
    for item in doc["data"]:
        r = item["data"]
        if r["ID"].startswith("SI_"):
            continue
        y = whole(r["YEAR"])
        require(
            r["STALP"] == "USA" and r["ID"] == f"CB_{y}_USA" and y not in years,
            "Review national commercial bank series",
        )
        years.add(y)
        n = whole(r["BANKS"])
        require(n > 0, "Missing bank count")
        profile = {"Commercial banks": n}
        if y > 1934:
            branches, offices = whole(r["BRANCHES"]), whole(r["OFFICES"])
            require(
                n + branches == offices and branches > 0, "Review FDIC office totals"
            )
            profile.update(Branches=branches, Offices=offices)
            yield str(y), row(
                "offices",
                "Commercial bank offices",
                offices,
                r["ID"],
                profile=profile,
                unit="offices",
            )
            yield str(y), row(
                "perbank",
                "Average offices per commercial bank",
                offices / n,
                f"{offices:,} offices divided by {n:,} banks",
                profile=profile,
                unit="offices per bank",
            )
        yield str(y), row("banks", "FDIC commercial banks", n, r["ID"], profile=profile)
    require(years == set(range(1934, max(years) + 1)), "Missing commercial bank year")


def wildfire(d, fetch):
    page = BeautifulSoup(fetch("costs", d["feed"]), "html.parser")
    tables = [t for t in page.select("table") if "Forest Service" in t.get_text()]
    require(len(tables) == 1, "Review suppression table")
    lines = [
        [c.get_text(" ", strip=True) for c in tr.select("td,th")]
        for tr in tables[0].select("tr")
    ]
    require(
        lines[0]
        == ["Year", "Fires", "Acres", "Forest Service", "DOI Agencies", "Total"],
        "Review suppression headings",
    )
    year = 1985
    for cells in lines[1:]:
        if not cells or "average" in " ".join(cells).lower():
            continue
        require(cells[0] == str(year), "Missing wildfire year")
        fires, acres, forest, interior, total = map(number, cells[1:])
        require(
            forest + interior == total and min(fires, acres, forest, interior) > 0,
            "Review federal totals",
        )
        profile = {"Forest Service": forest, "Interior agencies": interior}
        for k, name, value in [
            ("forest", "Forest Service", forest),
            ("interior", "Interior agencies", interior),
            ("total", "Combined federal agencies in the table", total),
        ]:
            yield str(year), row(
                k,
                name + " · suppression spending",
                value / 1e6,
                f"US${value:,} in that year's dollars",
                profile=profile,
            )
        year += 1


def rides(d, fetch):
    data = json.loads(fetch("rides", d["feed"]))
    require(0 < len(data) < 10000, "Review NTD result limit")
    months = {name: f"{i:02}" for i, name in enumerate(calendar.month_name) if i}
    seen = set()
    names = {}
    for r in data:
        k = r["mode"]
        t = str(whole(r["year"])) + "-" + months[r["month"]]
        require(
            re.fullmatch("[A-Z]{2}", k)
            and (t, k) not in seen
            and names.setdefault(k, r["mode_name"]) == r["mode_name"],
            "Review NTD mode",
        )
        seen.add((t, k))
        reports, records = whole(r["reports"]), whole(r["records"])
        require(0 <= reports <= records and records > 0, "Review reporting coverage")
        if not reports:
            require(r.get("trips") is None, "Trips without reports")
            continue
        yield t, row(
            k,
            "US " + names[k] + " boardings",
            whole(r["trips"]),
            f"{reports:,} of {records:,} rows include ridership · mode {k}",
            profile={"reported": reports, "missing": records - reports},
        )
    require({"MB", "FB", "HR", "LR"} <= names.keys(), "Missing major modes")


def areas(d, fetch):
    lines = iter(fetch("areas", d["feed"]).decode("latin-1").splitlines())
    header, date = next(csv.reader([next(lines)]))
    asof = datetime.strptime(date, "%m/%d/%Y").date()
    require(header == "File Date" and asof <= now().date(), "Review NANPA file date")
    seen, counts = set(), defaultdict(Counter)
    for r in csv.DictReader(lines):
        code = r["NPA_ID"]
        require(
            re.fullmatch("[2-9][0-9]{2}", code)
            and code not in seen
            and r["IN_SERVICE"] in ("Y", "N"),
            "Review NANPA codes",
        )
        seen.add(code)
        if r["IN_SERVICE"] == "Y" and r["USE"] == "G":
            start = datetime.strptime(r["IN_SERVICE_DT"], "%d-%b-%Y").date()
            require(
                1947 <= start.year and start <= asof and r["COUNTRY"],
                "Review area code date",
            )
            group = {"CANADA": "CA", "US": "US"}.get(r["COUNTRY"], "rest")
            counts[start.year][group] += 1
    require(
        len(seen) == 800 and min(counts) == 1947 and counts[1947]["CA"] > 0,
        "Incomplete NPA file",
    )
    names = {
        "CA": "Canada",
        "US": "United States",
        "rest": "Other NANP countries and territories",
    }
    for y in range(1947, asof.year + 1):
        profile = {name: counts[y][k] for k, name in names.items()}
        for k, name in names.items():
            yield str(y), row(
                k,
                name + " · current codes by service year",
                counts[y][k],
                "In service, geographic (G)"
                + (" · year in progress" if y == asof.year else ""),
                profile=profile,
            )


def arin(d, fetch):
    lines = iter(fetch("arin", d["feed"]).decode().splitlines())
    header = next(lines).split("|")
    require(header[:2] == ["2.3", "arin"], "Review ARIN format")
    end = datetime.strptime(header[5], "%Y%m%d").date()
    totals, rows, assigned = {}, Counter(), defaultdict(Counter)
    for line in lines:
        fields = line.split("|")
        registry, country, kind, _, count, stamp, *rest = fields
        require(registry == "arin", "Unexpected registry")
        if country == "*" and stamp == "summary":
            totals[kind] = whole(count)
            continue
        rows[kind] += 1
        if (
            kind == "asn"
            and country in ("CA", "US")
            and rest[0] == "assigned"
            and stamp != "00000000"
        ):
            date = datetime.strptime(stamp, "%Y%m%d").date()
            require(date <= end, "Future registration date")
            assigned[country][date.year] += whole(count)
    require(
        rows == totals
        and sum(rows.values()) == whole(header[3])
        and end <= now().date(),
        "Incomplete ARIN statistics",
    )
    for country, name in [("CA", "Canada"), ("US", "United States")]:
        require(sum(assigned[country].values()) > 0, "Missing registry country")
        for y in range(2000, end.year):
            yield str(y), row(
                country,
                name + " · current AS numbers by registry year",
                assigned[country][y],
                "Assigned AS numbers with a recorded date",
            )


def routes(d, fetch):
    data = json.loads(fetch("rank", d["feed"]))["data"]
    require(len(data) < 500, "Check AS Rank result window")
    january = {}
    for r in data:
        date = datetime.strptime(r["date"], "%Y-%m-%d").date()
        if date.month != 1 or date.day != 1 or date.year < 2012:
            continue
        require(
            date.year not in january
            and r["ip_version"] == 4
            and date <= now().date()
            and r["dataset_id"] == date.strftime("%Y%m%d.4.world"),
            "Review AS Rank snapshot",
        )
        values = [whole(r[k]) for k in ("number_prefixes", "number_asns_seen")]
        require(min(values) > 0, "Empty routing count")
        january[date.year] = values
    require(
        set(january) == set(range(2012, max(january) + 1)), "Missing January snapshot"
    )
    labels = ["IPv4 prefixes", "Network numbers seen"]
    for y, values in sorted(january.items()):
        profile = {
            name: 100 * v / base for name, v, base in zip(labels, values, january[2012])
        }
        for i, k in enumerate(["prefixes", "networks"]):
            yield str(y), row(
                k,
                labels[i] + " relative to 2012",
                profile[labels[i]],
                f"CAIDA AS Rank · {y}0101.4.world · {values[i]:,} divided by {january[2012][i]:,} × 100",
                profile=profile,
            )


def releases(d, fetch):
    for key, (system, title) in d["packages"].items():
        require(
            re.fullmatch("[a-z0-9-]+", key) and system in ("npm", "pypi"),
            "Review package",
        )
        url = d["feed"] + system + "/packages/" + key
        result = json.loads(fetch(key, url))
        identity = {"system": system.upper(), "name": key}
        require(result["packageKey"] == identity, "Wrong package")
        dates, seen, missing = set(), set(), set()
        for v in result["versions"]:
            ident = v["versionKey"]
            version = ident["version"]
            require(
                all(ident[k] == val for k, val in identity.items())
                and version not in seen,
                "Unexpected package version",
            )
            seen.add(version)
            if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
                if not v.get("publishedAt"):
                    missing.add(version)
                    continue
                when = datetime.fromisoformat(v["publishedAt"])
                require(
                    when.tzinfo and 1990 <= when.year and when <= now(),
                    "Review release time",
                )
                dates.add(when.astimezone(timezone.utc).date())
        require(
            missing == set(d.get("undated", {}).get(key, [])),
            "Review missing release dates for " + key,
        )
        require(dates, "No dated releases")
        for y in range(min(dates).year, now().year):
            months = Counter(t.month for t in dates if t.year == y)
            yield str(y), row(
                key,
                title + " · " + system + " release days",
                sum(months.values()),
                "Distinct UTC dates with a three-part numeric version"
                + (
                    " · omitted undated versions " + ", ".join(sorted(missing))
                    if missing
                    else ""
                ),
                source=url,
                profile=[months[m] for m in range(1, 13)],
            )


def schedules(d, fetch):
    base = d["url"]
    agency = d["agency"]
    seen = set()
    for item in json.loads(fetch("snapshots", d["feed"])):
        if item["status"] != "published":
            continue
        date = item["download_date"]
        if date in d.get("excluded", {}):
            continue
        day = datetime.strptime(date, "%Y-%m-%d").date()
        require(
            date[:7] not in seen and day <= now().date(), "Review transit map dates"
        )
        seen.add(date[:7])
        info = json.loads(
            fetch(
                "agency-" + date,
                base + "agencysummaries/" + agency + "?downloadDate=" + date,
            )
        )
        require(
            info["ntd_id"] == agency
            and info["state"] == "WA"
            and info["license"] in ("Public Domain", "CC-BY-3.0"),
            "Review King County licence or agency",
        )
        # The summary can repeat today's route count for old dates. Use the
        # dated routes endpoint and verify the snapshot inside every row.
        url = (
            base + "transit/" + date + "/" + agency + "/routes.json?offset=0&limit=2000"
        )
        records = json.loads(fetch("routes-" + date, url))
        require(0 < len(records) < 2000, "Incomplete route file")
        ids = set()
        counts = Counter()
        for r in records:
            require(
                r["download_date"] in (date, day.strftime("%m-%d-%Y"))
                and r["ntd_id"].strip("'") == agency
                and r["route_id"]
                and r["route_id"] not in ids
                and r["route_type_text"],
                "Wrong transit map snapshot or duplicate route",
            )
            ids.add(r["route_id"])
            counts[r["route_type_text"]] += 1
        require(counts["Bus"] > 0, "Review King County modes")
        for k, name, n in [
            ("all", "All route records", len(ids)),
            ("bus", "Bus route records", counts["Bus"]),
        ]:
            yield date[:7], row(
                k,
                name + " · King County",
                n,
                date + " · " + info["license"],
                source=url,
                profile=dict(counts),
            )


def licensed_workbook(d, fetch):
    page = BeautifulSoup(fetch("fca", d["feed"]), "html.parser")
    editions = {}
    for a in page.select("a[href]"):
        url = urljoin(d["feed"], a["href"])
        match = re.fullmatch(
            r"https://www\.fca\.org\.uk/publication/data/aggregate-complaints-data-(20\d\d)-h([12])\.xlsx",
            url,
        )
        if match:
            editions[match.groups()] = url
    year, half = max(editions)
    url = editions[year, half]
    uk = "https://www.data.gov.uk"
    query = quote_plus(f"FCA complaints {year} H{half}")
    hits = BeautifulSoup(fetch("search", uk + "/search?q=" + query), "html.parser")
    for a in hits.select('a[href^="/dataset/"]'):
        title = a.get_text(" ", strip=True).lower()
        if "fca" not in title or year not in title or "h" + half not in title:
            continue
        listing = uk + a["href"]
        info = BeautifulSoup(fetch("licence", listing), "html.parser")
        # The site footer carries a licence even on unrelated listings.
        rights = info.select_one('a[rel~="dc:rights"]')
        if rights and rights.get("href") == d["licence"] and info.find("a", href=url):
            return url, listing, year + " H" + half
    raise ValueError("Check the UK open data licence for the latest FCA workbook")


def products(d, payload, url, listing, edition):
    from openpyxl import load_workbook

    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        require(
            sum(x.file_size for x in z.infolist()) < 30000000,
            "Review FCA workbook size",
        )
    book = load_workbook(
        io.BytesIO(payload), read_only=True, data_only=True, keep_links=False
    )
    grouped = defaultdict(dict)
    try:
        rows = iter(book["Product Group"].values)
        require(
            tuple(next(rows)[:5])
            == ("Semester", "Product Group", "Variable type", "Variable", "Volume"),
            "Review FCA headings",
        )
        for r in rows:
            period, name, kind, measure, value = r[:5]
            if kind != "Complaints opened":
                continue
            require(
                re.fullmatch(r"20\d\d H[12]", period)
                and name in d["products"]
                and measure == "Total"
                and name not in grouped[period],
                "Review FCA groups",
            )
            grouped[period][name] = whole(value)
    finally:
        book.close()
    require(max(grouped) == edition, "FCA dates do not match the licensed edition")
    previous = None
    for period, values in sorted(grouped.items()):
        current = int(period[:4]) * 2 + int(period[-1])
        require(
            set(values) == set(d["products"])
            and (previous is None or current == previous + 1),
            "Incomplete FCA groups or half years",
        )
        previous = current
        date = period[:4] + ("-01" if period.endswith("1") else "-07")
        detail = period + " · Product Group · " + edition + " workbook"
        extra = dict(source=url, profile=values, licence_record=listing)
        yield date, row(
            "all",
            "UK complaints opened across five product groups",
            sum(values.values()),
            detail,
            **extra,
        )
        for name, value in values.items():
            yield date, row(
                d["products"][name],
                name + " · UK complaints opened",
                value,
                detail,
                **extra,
            )


def uk(d, fetch):
    url, listing, edition = licensed_workbook(d, fetch)
    yield from products(d, fetch("workbook", url), url, listing, edition)


def records(meta, fetch):
    return dict(
        bankdoors=banks,
        firecost=wildfire,
        transitmodes=rides,
        areacodes=areas,
        netnumbers=arin,
        routegrowth=routes,
        releasecalendar=releases,
        seattleroutes=schedules,
        ukcomplaints=uk,
    )[meta["id"]](meta, fetch)
