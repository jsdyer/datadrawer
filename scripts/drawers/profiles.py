"""Keep the measurements behind each interactive comparison in its dated edition."""

import calendar
import csv
import io
import json
import math
import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from drawers import DATA, get, now, read, row


def unique(mapping, key, value):
    if key in mapping:
        raise ValueError(f"Repeated source record {key}")
    mapping[key] = value


def natural(raw):
    if not re.fullmatch(r"[0-9]+", raw):
        raise ValueError("Expected a count")
    return int(raw)


def ontario(meta, fetch):
    package = json.loads(fetch("catalogue", meta["feed"]))["result"]
    (resource,) = [r for r in package["resources"] if r["id"] == meta["resource"]]
    url = resource["url"]
    if not url.startswith("https://data.ontario.ca/dataset/") or not url.endswith(
        ".csv"
    ):
        raise ValueError("Check Ontario download")
    table = csv.DictReader(io.StringIO(fetch("months", url).decode("utf-8-sig")))
    years = defaultdict(dict)
    series = {
        "births": ("Live Births/Naissances vivantes", "live births"),
        "marriages": ("Marriages/Mariages", "marriages"),
    }
    for item in table:
        year = natural(item["Year/Année"])
        month = list(calendar.month_name).index(item["Month/Mois"].split("/")[0])
        if not month:
            raise ValueError("Missing Ontario month")
        unique(
            years[year],
            month,
            {k: natural(item[col]) for k, (col, _) in series.items()},
        )
    for y in range(meta["first_year"], max(years) + 1):
        months = years[y]
        if sorted(months) != list(range(1, len(months) + 1)):
            raise ValueError(f"Missing Ontario month in {y}")
        if len(months) != 12:
            if y == max(years):
                continue
            raise ValueError(f"Incomplete Ontario year {y}")
        rows = []
        for k, (_, label) in series.items():
            counts = [months[m][k] for m in range(1, 13)]
            rows.append(
                row(
                    k,
                    "Ontario · " + label + " recorded each year",
                    sum(counts),
                    f"Sum of 12 monthly {label} counts. Recent registrations can be revised.",
                    unit=label,
                    profile=counts,
                )
            )
        yield f"{y}-01", url, rows


def seattle(meta, fetch):
    table = csv.reader(io.StringIO(fetch("hours", meta["feed"]).decode("utf-8-sig")))
    head = next(table)
    if (
        len(head) != 4
        or head[0] != "Date"
        or "Total" not in head[1]
        or not all("Fremont Bridge" in h for h in head[1:])
    ):
        raise ValueError("Check Seattle counter columns")
    days = defaultdict(dict)
    for raw, total, west, east in table:
        t = datetime.strptime(raw, "%m/%d/%Y %I:%M:%S %p")
        if t.minute or t.second:
            raise ValueError("Expected hourly Seattle readings")
        n = None
        if all((total, west, east)):
            n = natural(total)
            if n != natural(west) + natural(east):
                raise ValueError("Check Seattle sidewalk sum")
        unique(days[t.date()], t.hour, n)
    first = date.fromisoformat(meta["first_month"] + "-01")
    last = max(days)
    zone = ZoneInfo("America/Los_Angeles")
    while first <= last:
        y, m = first.year, first.month
        count = calendar.monthrange(y, m)[1]
        if first.replace(day=count) > last or (
            first.replace(day=count) == last and 23 not in days[last]
        ):
            break
        # Use the same days for every hour. A local clock change can lose an
        # hour or combine two hours, even when the file has 24 rows.
        totals = [[0] * 24 for _ in range(2)]
        used = [0, 0]
        possible = [0, 0]
        for day in range(1, count + 1):
            d = first.replace(day=day)
            j = int(d.weekday() >= 5)
            possible[j] += 1
            hours = days[d]
            if (
                len(hours) != 24
                or None in hours.values()
                or datetime(y, m, day, tzinfo=zone).utcoffset()
                != datetime(y, m, day, 23, tzinfo=zone).utcoffset()
            ):
                continue
            used[j] += 1
            for h in range(24):
                totals[j][h] += hours[h]
        if any(n < 0.7 * p for n, p in zip(used, possible)):
            raise ValueError("Too few complete Seattle days in " + str(first))
        rows = []
        for j, k in enumerate(("weekday", "weekend")):
            rows.append(
                row(
                    k,
                    (
                        "Seattle · crossings on an average " + k + " day"
                        if j
                        else "Seattle · crossings on an average weekday"
                    ),
                    round(sum(totals[j]) / used[j], 2),
                    f"{sum(totals[j]):,} detections across {used[j]} of {possible[j]} days. Both paths, Seattle local time.",
                    profile=[used, totals],
                )
            )
        yield first.strftime("%Y-%m"), meta["feed"], rows
        first += timedelta(days=count)


def currency_table(raw, measure):
    doc = BeautifulSoup(raw, "html.parser")
    head = [
        "Year",
        "$1",
        "$2",
        "$5",
        "$10",
        "$20",
        "$50",
        "$100",
        "$500 to $10,000",
        "Total",
    ]
    (table,) = [
        t
        for t in doc.select("table")
        if [c.get_text(" ", strip=True) for c in t.tr.select("th,td")] == head
    ]
    caption = " ".join(table.find_previous("p").stripped_strings).lower()
    if "in billions of " + measure not in caption or "december 31" not in caption:
        raise ValueError("Check Federal Reserve units and date")
    out = {}
    for tr in table.select("tr")[1:]:
        year, *cells = [c.get_text(strip=True) for c in tr.select("td,th")]
        values = [float(v.replace(",", "").removeprefix("$")) for v in cells]
        if (
            len(values) != 9
            or values[-1] <= 0
            or not all(math.isfinite(v) and v >= 0 for v in values)
            or abs(sum(values[:-1]) - values[-1]) > 0.51
        ):
            raise ValueError("Check currency totals for " + year)
        unique(out, natural(year), values)
    return out


def banknotes(meta, fetch):
    counts = currency_table(fetch("counts", meta["feed"]), "notes")
    dollars = currency_table(fetch("values", meta["values"]), "dollars")
    if counts.keys() != dollars.keys() or sorted(counts) != list(
        range(min(counts), max(counts) + 1)
    ):
        raise ValueError("Federal Reserve editions disagree")
    for y, nums in counts.items():
        rows = []
        for j, denom in enumerate([1, 2, 5, 10, 20, 50, 100]):
            if abs(nums[j] * denom - dollars[y][j]) > 0.051 * (denom + 1):
                raise ValueError("Check denomination and face value")
            rows.append(
                row(
                    str(denom),
                    f"How many US ${denom} bills were in circulation?",
                    nums[j],
                    f"December 31 · ${denom} denomination. Counts and face values are rounded separately.",
                    profile=[nums, dollars[y]],
                    second=meta["values"],
                )
            )
        yield f"{y}-01", meta["feed"], rows


def lunar_days(raw, year):
    hours = json.loads(raw)
    start = datetime(year, 1, 1)
    end = datetime(year + 1, 1, 1)
    if len(hours) != (end - start).days * 24:
        raise ValueError("Expected a full year of hourly Moon calculations")
    for i, h in enumerate(hours):
        if datetime.strptime(h["time"], "%d %b %Y %H:%M UT") != start + timedelta(
            hours=i
        ):
            raise ValueError("Check NASA time sequence")
    for i in range(12, len(hours), 24):
        h = hours[i]
        km, lit, size = h["distance"], h["phase"], h["diameter"]
        if not (
            340000 < km < 430000
            and 0 <= lit <= 100
            and 1600 < size < 2150
            and abs(math.radians(size / 3600) * km - 3474) < 8
        ):
            raise ValueError("Check NASA distance, diameter and illuminated fraction")
        change = hours[i + 1]["phase"] - hours[i - 1]["phase"]
        yield (start + timedelta(hours=i)).date().isoformat(), [
            km,
            lit,
            size,
            (change > 0) - (change < 0),
        ]


def moon(meta, fetch):
    y = meta["first_year"]
    page = meta["url"]
    while page:
        doc = BeautifulSoup(fetch(str(y), page), "html.parser")
        links = [
            (a.get_text(" ", strip=True), urljoin(page, a["href"]))
            for a in doc.select("a[href]")
        ]
        urls = {
            u
            for _, u in links
            if re.fullmatch(
                r"https://svs\.gsfc\.nasa\.gov/vis/[a-z0-9/]+/mooninfo_"
                + str(y)
                + r"\.json",
                u,
            )
        }
        (url,) = urls
        for day, p in lunar_days(fetch("moon" + str(y), url), y):
            rows = [
                row(
                    k,
                    name,
                    p[i],
                    "NASA calculation for 12:00 UTC · " + day,
                    unit=unit,
                    profile=p,
                    second=page,
                )
                for i, (k, name, unit) in enumerate(
                    [
                        (
                            "distance",
                            "Distance from Earth’s centre to the Moon’s centre",
                            "km",
                        ),
                        (
                            "light",
                            "Sunlit share of the Moon’s visible disk",
                            "% illuminated",
                        ),
                        (
                            "diameter",
                            "How wide the Moon appears from Earth",
                            "arcseconds",
                        ),
                    ]
                )
            ]
            yield day, url, rows
        y += 1
        # Follow NASA's own next north-up release when available. Never guess an ID.
        pages = {
            u.rstrip("/") + "/"
            for label, u in links
            if re.fullmatch(r"(?:\d+: )?Moon Phase and Libration, " + str(y), label)
            and re.fullmatch(r"https://svs\.gsfc\.nasa\.gov/\d+/?", u)
        }
        if len(pages) > 1:
            raise ValueError("Ambiguous next NASA release")
        page = next(iter(pages), None)
    if y <= datetime.now(timezone.utc).year:
        raise ValueError("Check for NASA’s next annual release")


def collect_source(meta, seed, index, errors):
    import municipal_csv
    def fetch(key, url):
        if municipal_csv.EXPORT.fullmatch(url):
            if seed:
                return municipal_csv.validated_csv((seed / ("src-" + key)).read_bytes())
            return municipal_csv.download(url, get)
        return (seed / ("src-" + key)).read_bytes() if seed else get(url)

    readers = {
        "ontariomonths": ontario,
        "fremont": seattle,
        "usnotes": banknotes,
        "moonlight": moon,
    }
    entries = list(readers[meta["id"]](meta, fetch))
    keys = {t: {r["id"] for r in rows} for t, _, rows in entries}
    if len(keys) < meta["minimum_periods"] or len(keys) != len(entries):
        raise ValueError("Short or repeated profile history")
    files = {}
    first = min(keys)
    if index["latest"] and first > max(index["latest"]):
        raise ValueError("No overlap with archived history")
    for t, ref in index["latest"].items():
        # The Board can drop the oldest year when it adds a new one.
        if meta.get("rolling_history") and t < first:
            continue
        name = ref["file"]
        if name not in files:
            files[name] = {e["hash"]: e["rows"] for e in read(DATA / meta["id"] / name)}
        if {r["id"] for r in files[name][ref["hash"]]} - keys.get(t, set()):
            raise ValueError("Missing previously published reading in " + t)
    observed = now()
    for t, url, rows in entries:
        yield t, url, rows, observed
