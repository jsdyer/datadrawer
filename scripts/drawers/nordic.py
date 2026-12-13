"""Monthly births per day relative to a place's whole-year average."""

import calendar
import csv
import io
import json
import re
import zipfile
from collections import defaultdict
from itertools import product

from drawers import DATA, get, now, read, row
from drawers.profiles import natural, ontario, unique


MONTHS = range(1, 13)
PADDED = [f"{m:02}" for m in MONTHS]
# Year dimension, month dimension, chronological month codes, other allowed cells.
# Swedish historical births require summing both sexes. Use the protected total
# directly in the newer table, never sum it with components.
TABLES = {
    "is": ("Ár", "Mánuður", [str(m) for m in MONTHS], {}),
    "fi": ("timeperiod_y", "kuukausi_1_20060101", ["M" + m for m in PADDED],
           {"contentscode": ["synt-vm01"]}),
    # Estonia's code 1 is the annual total, 2...13 are January...December.
    "ee": ("Aasta", "Sünnikuu", [str(m + 1) for m in MONTHS], {}),
    "no": ("Tid", "Maaned", PADDED, {"ContentsCode": ["Fodte"]}),
    "se1": ("Tid", "Manad", PADDED, {"Kon": ["1", "2"], "ContentsCode": ["000000NG"]}),
    "se2": ("Tid", "Manad", PADDED, {"Kon": ["TotSa"], "ContentsCode": ["00000878"]}),
}


def query(key):
    """The v2 services accept GET. PxWeb v1 expects a JSON POST."""
    if key not in ("is", "fi", "ee"):
        return None
    year, month, codes, fixed = TABLES[key]
    variables = {year: [], month: codes, **fixed}
    return dict(query=[
        dict(code=dim, selection=dict(filter="item" if vals else "all", values=vals or ["*"]))
        for dim, vals in variables.items()
    ], response=dict(format="json-stat2"))


def px_years(source, data):
    """JSON-stat orders cells by dimension positions, not by object key order."""
    key = source["key"]
    year, month, codes, fixed = TABLES[key]
    expected = {year: [], month: codes, **fixed}
    ids = data["id"]
    if set(ids) != set(expected) or len(ids) != len(expected):
        raise ValueError("Unexpected PxWeb dimensions")
    axes = []
    for dim, length in zip(ids, data["size"], strict=True):
        index = data["dimension"][dim]["category"]["index"]
        if not isinstance(index, dict) or sorted(index.values()) != list(range(length)):
            raise ValueError("Incorrect JSON-stat positions")
        if expected[dim] and set(index) != set(expected[dim]):
            raise ValueError(f"Unexpected categories in {dim}")
        axes.append(sorted(index, key=index.get))

    counts = defaultdict(lambda: [0] * 12)
    for coords, count in zip(product(*axes), data["value"], strict=True):
        cell = dict(zip(ids, coords))
        y = natural(cell[year])
        if y < source.get("first_year", 0):
            continue  # Iceland's table includes late fetal deaths before 1878.
        if key == "ee" and count is None and y in {1941, 1943, 1944, 1945, 1946}:
            # Five years have no monthly figures. Reject a partial year below.
            continue
        if type(count) is not int or count < 0:
            raise ValueError(f"Missing or invalid count in {y}")
        counts[y][codes.index(cell[month])] += count
    note = {
        "ee": "CoolCode calculations from Statistics Estonia RV10 · CC BY-SA 4.0.",
        "se1": "Monthly count combines both sexes.",
        "se2": "Published counts include small privacy adjustments.",
    }.get(key, "")
    for y, values in sorted(counts.items()):
        if key == "ee" and min(values) <= 0:
            raise ValueError(f"Incomplete Estonian year {y}")
        yield y, values, note


def canada(data):
    """Read UN data, table 55. Keep gaps and separate provisional observations."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        (entry,) = z.infolist()
        if not entry.filename.endswith(".csv") or entry.file_size > 2_000_000:
            raise ValueError("Unexpected UN data download")
        table = csv.DictReader(io.StringIO(z.read(entry).decode("utf-8-sig")))
    years = defaultdict(dict)
    flags = defaultdict(set)
    references = defaultdict(set)
    for record in table:
        if record["Country or Area"] == "footnoteSeqID":
            break
        if (record["Country or Area"] != "Canada" or record["Area"] != "Total"
                or record["Record Type"] != "Data tabulated by year of occurrence"):
            raise ValueError("Check UN data coverage")
        name = record["Month"]
        if name in ("Total", "Unknown"):
            continue
        y = natural(record["Year"])
        m = list(calendar.month_name).index(name)
        unique(years[y], m, natural(record["Value"]))
        flags[y].add(record["Reliability"])
        references[y].update(record["Value Footnotes"].split(","))
    # Footnote identifiers can change with a UN data release. The trailing
    # two-column section uses the first two CSV fields for the ID and text.
    footnotes = {r["Country or Area"]: r["Year"].lower() for r in table}
    for y, months in sorted(years.items()):
        if sorted(months) != list(MONTHS):
            if y == max(years):
                continue
            raise ValueError(f"Incomplete Canadian year {y}")
        note = "UN data."
        if flags[y] != {"Final figure, complete"}:
            note += " " + ", ".join(sorted(flags[y])) + "."
        notes = [footnotes[code] for code in references[y] if code]
        if any("exclud" in n and "yukon" in n for n in notes):
            note += " Excludes Yukon."
        if any("rounded" in n for n in notes):
            note += " Rounded for confidentiality."
        yield y, [months[m] for m in MONTHS], note


def calendar_years(source, data):
    """Read time series with one record per month and ignore annual totals."""
    years = defaultdict(dict)
    if source["key"] == "dk":
        rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter=";")
        for record in rows:
            if record["BEVÆGELSEV"] != "Livebirths":
                raise ValueError("Check StatBank movement")
            match = re.fullmatch(r"(\d{4})M(\d{2})", record["TID"])
            if not match:
                raise ValueError("Invalid StatBank period")
            year, month = map(int, match.groups())
            unique(years[year], month, natural(record["INDHOLD"]))
        note = "CoolCode calculations from Statistics Denmark BEV3A."
    else:
        doc = json.loads(data)
        if any(k.endswith("nextLink") for k in doc):
            raise ValueError("Incomplete StatLine response")
        for record in doc["value"]:
            code = record["Periods"]
            if re.fullmatch(r"\d{4}JJ00", code):
                continue  # Annual total
            match = re.fullmatch(r"(\d{4})MM(\d{2})", code)
            count = record["LiveBirths_2"]
            if not match or type(count) is not int or count < 1:
                raise ValueError("Invalid CBS month or count")
            year, month = map(int, match.groups())
            unique(years[year], month, count)
        note = "CoolCode calculations from Statistics Netherlands (CBS) 83474ENG."

    if not years:
        raise ValueError("No birth records")
    last = max(years)
    for year in range(source["first_year"], last + 1):
        months = years[year]
        if year == last and len(months) < 12 and sorted(months) == list(range(1, len(months) + 1)):
            continue  # Wait for December before calculating a daily average.
        if sorted(months) != list(MONTHS):
            raise ValueError(f"Incomplete calendar year {year}")
        yield year, [months[m] for m in MONTHS], note


def observations(source, seed):
    def fetch(label, url, body=None):
        if seed:
            return (seed / ("src-" + label)).read_bytes()
        return get(url, body=body)

    key = source["key"]
    if key == "on":
        for t, _, rows in ontario(dict(source, feed=source["url"]), fetch):
            (births,) = [r["profile"] for r in rows if r["id"] == "births"]
            yield int(t[:4]), births, "Ontario registrations. Recent figures are preliminary."
    elif key in {"dk", "nl"}:
        yield from calendar_years(source, fetch(key, source["url"]))
    elif key == "hk":
        from drawers import hkstats
        yield from hkstats.births(fetch(key, source["url"]))
    elif key == "kr":
        from drawers.koreabulk import years
        yield from years(source, seed)
    elif key == "can":
        yield from canada(fetch(key, source["url"]))
    else:
        yield from px_years(source, json.loads(fetch(key, source["url"], query(key))))


def monthly(source, year, counts, note):
    if len(counts) != 12 or min(counts) <= 0:
        raise ValueError(f"Check monthly birth counts for {year}")
    total = sum(counts)
    baseline = total / (365 + calendar.isleap(year))
    for month, births in enumerate(counts, 1):
        days = calendar.monthrange(year, month)[1]
        daily = births / days
        detail = f"{births:,} births in {days} days. Yearly average of {baseline:,.2f} per day."
        yield f"{year}-{month:02}", row(
            source["id"], source["name"], round(100 * daily / baseline, 2),
            (detail + " " + note).strip(), births=births, days=days, daily=round(daily, 3),
            annual_births=total, source=source["source"],
        )


def collect_source(meta, seed, index, errors):
    entries = defaultdict(dict)
    for source in meta["sources"]:
        years = list(observations(source, seed))
        if len(years) < source["minimum_years"]:
            raise ValueError("Short birth history for " + source["key"])
        for args in years:
            for period, item in monthly(source, *args):
                unique(entries[period], item["id"], item)

    # Another country's rows could hide a gap in a previously published series.
    files = {}
    for period, ref in index.get("latest", {}).items():
        name = ref["file"]
        if name not in files:
            files[name] = {e["hash"]: e["rows"] for e in read(DATA / meta["id"] / name)}
        if {r["id"] for r in files[name][ref["hash"]]} - entries[period].keys():
            raise ValueError("Missing previously published birth data in " + period)

    observed = now()
    for period, places in sorted(entries.items()):
        rows = list(places.values())
        yield period, rows[0]["source"], rows, observed
