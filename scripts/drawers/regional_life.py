"""Tourism Nova Scotia public CSVs. Match named areas, travel modes and dates, never export row numbers."""
import csv
from datetime import date, datetime, timezone
import io
import json
import re

from archive import DATA, dump, get, now, read, sha
from drawers import row

MONTHS = "January February March April May June July August September October November December".split()
HEADERS = {
    "nsboardings": ("Month/Year", "Number of enplanements (Rounded to nearest thousand)"),
    "nsroomnights": ("Region", "Month/Year", "Occupancy Rate", "Room nights sold (Rounded to nearest thousand)"),
    "nscruise": ("Year", "Quarter", "Months", "Port", "Total"),
    "nsvisits": ("Mode of entry", "Month/Year", "Visitor Origin", "Country",
                 "Number of Visitors (Rounded to nearest hundred)"),
}
PORTS = {"Halifax": "halifax", "Cape Breton": "sydney"}
SEASON = ("Apr-Jun", "Jul-Sep", "Oct-Dec")
WINDOWS = {"Jan-Mar": (1, 3), "Apr-Jun": (4, 6), "Jul-Sep": (7, 9), "Oct-Dec": (10, 12),
           "Apr-Aug": (4, 8), "Sep-Nov": (9, 11)}


def month(text):
    name, year = text.split()
    choices = [i for i, m in enumerate(MONTHS, 1) if name in (m[:3], m)]
    if not choices or not re.fullmatch(r"20[0-9]{2}", year):
        raise ValueError("Invalid month in provincial release")
    return year + f"-{choices[0]:02d}"


def number(raw, step):
    if not re.fullmatch(r"(?:0|[1-9][0-9]*|[1-9][0-9]{0,2}(?:,[0-9]{3})+)", raw):
        raise ValueError("Missing or malformed count")
    value = int(raw.replace(",", ""))
    if value % step:
        raise ValueError("Published count precision changed")
    return value


def checked_table(meta, body, info):
    """Check the independent catalogue row and blank counts before interpreting cells."""
    view = json.loads(info)
    if view["id"] != meta["view"] or view["license"]["name"] != "Nova Scotia Open Government Licence":
        raise ValueError("Source identity or licence changed")
    fields = HEADERS[meta["id"]]
    columns = view["columns"]
    if len(columns) != len(fields) or {c["name"] for c in columns} != set(fields):
        raise ValueError("Changed provincial catalogue columns")
    table = csv.reader(io.StringIO(body.decode("utf-8-sig"), newline=""), strict=True)
    header = next(table, [])
    if len(header) != len(fields) or set(header) != set(fields):
        raise ValueError("Missing or duplicate CSV columns")
    positions = [header.index(field) for field in fields]
    records = []
    for cells in table:
        if len(cells) != len(header):
            raise ValueError(f"Wrong width on CSV line {table.line_num}")
        records.append(tuple(cells[i].strip() for i in positions))
    for column in columns:
        stats = column["cachedContents"]
        pos = fields.index(column["name"])
        empty = sum(not item[pos] for item in records)
        if (int(stats["count"]), int(stats["null"]), int(stats["non_null"])) != (
                len(records), empty, len(records) - empty):
            raise ValueError("CSV disagrees with catalogue row or blank counts")
    coverage = view["metadata"]["custom_fields"]["Detailed Metadata"]["Time Period Coverage"]
    first, last = map(month, re.split(r"\s+(?:-|–|to)\s+", coverage))
    if not records or first > last or last > date.today().isoformat()[:7]:
        raise ValueError("Invalid provincial coverage window")
    receipt = dict(source_rows=len(records), excluded_rows=0, duplicate_rows=0, blank_rows=0,
                   swapped_rows=0, combined_rows=0, pending_rows=0, first=first, last=last,
                   sha256=sha(body), metadata_sha256=sha(info),
                   source_updated=datetime.fromtimestamp(view["rowsUpdatedAt"], timezone.utc)
                   .isoformat(timespec="seconds").replace("+00:00", "Z"))
    return records, receipt


def months_between(first, last):
    y, m = map(int, first.split("-"))
    while f"{y}-{m:02d}" <= last:
        yield f"{y}-{m:02d}"
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def monthly(meta, records, receipt):
    slug = meta["id"]
    labels = meta["labels"]
    regions = {"Province" if k == "province" else v: k for k, v in labels.items()}
    origins = {name: key for key, name in meta.get("origins", {}).items()}
    groups = {}
    repeated = set()
    for cells in records:
        if slug == "nsboardings":
            stamp = month(cells[0])
            key = "yhz"
        elif slug == "nsroomnights":
            stamp = month(cells[1])
            if cells[0] not in regions:
                raise ValueError("Review the new accommodation region")
            key = regions[cells[0]]
        else:
            mode, raw_date, origin, country, _ = cells
            stamp = month(raw_date)
            # February to November 2021 put country in the origin field.
            if origin == "Canada" and country in origins:
                origin, country = country, origin
                receipt["swapped_rows"] += 1
            elif country != "Canada":
                if origin in origins or country in origins or origin == "Canada":
                    raise ValueError("Ambiguous domestic visitor origin")
                receipt["excluded_rows"] += 1
                continue
            if origin not in origins or mode not in ("Air", "Road"):
                raise ValueError("Review domestic geographic or entry classifications")
            key = origins[origin] + "-" + mode.lower()
        group = groups.setdefault(stamp, {})
        if not cells[-1] and (slug == "nsvisits" or slug == "nsroomnights" and key != "province"):
            value = None
            receipt["blank_rows"] += 1
        else:
            value = number(cells[-1], 100 if slug == "nsvisits" else 1000)
        if key in group:
            if slug != "nsboardings" or stamp in repeated or group[key] != value:
                raise ValueError("Conflicting or duplicate records at " + stamp)
            repeated.add(stamp)
            receipt["duplicate_rows"] += 1
            continue
        group[key] = value

    expected = set(months_between(receipt["first"], receipt["last"]))
    # Do not invent a zero for the missing October 2024 boarding figure.
    allowed = {"2024-10"} if slug == "nsboardings" else set()
    if groups.keys() - expected or expected - groups.keys() - allowed:
        raise ValueError("Unexpected month missing or outside catalogue coverage")
    receipt["missing_periods"] = sorted(expected - groups.keys())
    receipt["repeated_periods"] = sorted(repeated)
    for stamp, values in groups.items():
        if values.keys() != labels.keys():
            raise ValueError("Incomplete set of published series at " + stamp)
        if slug == "nsroomnights":
            # Each independently rounded number can differ by up to 500.
            difference = sum(v or 0 for key, v in values.items() if key != "province") - values["province"]
            tolerance = len(values) * 500
            if difference > tolerance or (None not in values.values() and difference < -tolerance):
                raise ValueError("Room nights disagree with provincial total at " + stamp)
    return {stamp: [row(k, labels[k], value, "No estimate published" if value is None else "")
                    for k, value in sorted(values.items())] for stamp, values in groups.items()}


def cruises(meta, records, receipt):
    """The same quarter number maps to different months in different releases."""
    years = {}
    for raw_year, quarter, window, port, raw_count in records:
        if not re.fullmatch(r"20[0-9]{2}", raw_year) or port not in PORTS or window not in WINDOWS:
            raise ValueError("Unknown cruise year, port or reporting window")
        year = int(raw_year)
        start, _ = WINDOWS[window]
        expected = str((start - 1) // 3 + 1)
        # The 2007–19 series numbered operating quarters from April, not January.
        if year <= 2019:
            expected = str((start - 1) // 3)
        elif year == 2022 or (year == 2023 and window == "Apr-Jun"):
            expected = ""
        if quarter != expected:
            raise ValueError("Review changed cruise quarter definitions")
        series = years.setdefault(year, {}).setdefault(PORTS[port], {})
        if window in series:
            raise ValueError("Repeated cruise reporting window")
        series[window] = number(raw_count, 1000)
    first, last = int(receipt["first"][:4]), int(receipt["last"][:4])
    if receipt["first"] != "2007-04" or set(years) != set(range(first, last + 1)) - {2020, 2021}:
        raise ValueError("Review missing cruise seasons")
    receipt["missing_periods"] = ["2020", "2021"]
    result = {}
    for year, ports in sorted(years.items()):
        if ports.keys() != meta["labels"].keys():
            raise ValueError("Incomplete cruise port coverage")
        required = ("Apr-Aug", "Sep-Nov") if year == 2022 else SEASON
        if "Jan-Mar" in ports["halifax"]:
            required = ("Jan-Mar", *required)
        complete = True
        if year == last:
            end = int(receipt["last"][5:])
            if end not in [WINDOWS[w][1] for w in required]:
                raise ValueError("Invalid last cruise reporting window")
            complete = end == WINDOWS[required[-1]][1]
            required = tuple(w for w in required if WINDOWS[w][1] <= end)
        if any(set(values) != set(required) for values in ports.values()):
            raise ValueError("Missing or overlapping cruise windows")
        if not complete:
            receipt["pending_rows"] += len(ports) * len(required)
            continue
        detail = " + ".join(required)
        result[f"{year}-01"] = [
            row(key, meta["labels"][key], sum(values.values()), detail, windows=list(required))
            for key, values in sorted(ports.items())]
        receipt["combined_rows"] += len(ports) * (len(required) - 1)
    return result


def parse(meta, body, info):
    records, receipt = checked_table(meta, body, info)
    processor = cruises if meta["id"] == "nscruise" else monthly
    groups = processor(meta, records, receipt)
    receipt.update(periods=len(groups), output_rows=sum(map(len, groups.values())))
    if receipt["source_rows"] != sum(receipt[k] for k in (
            "excluded_rows", "duplicate_rows", "combined_rows", "pending_rows", "output_rows")):
        raise ValueError("Unaccounted source rows")
    if len(groups) < meta["minimum_periods"]:
        raise ValueError("Short provincial release")
    return groups, receipt


def preserve(folder, groups, index):
    files = {}
    for stamp, ref in index["latest"].items():
        if ref["file"] not in files:
            # The same value at two dates can have the same content hash.
            files[ref["file"]] = {(e["period"], e["hash"]): e for e in read(folder / ref["file"])}
        prior = files[ref["file"]][stamp, ref["hash"]]
        if (prior["period"] != stamp or len(prior["rows"]) != ref["count"]
                or sha(dump([prior["rows"], prior["source"]])) != ref["hash"]):
            raise ValueError("Damaged previous capture")
        current = {r["id"]: r for r in groups.get(stamp, [])}
        for item in prior["rows"]:
            new = current.get(item["id"])
            if (not new or (item["value"] is not None and new["value"] is None)
                    or set(item.get("windows", [])) - set(new.get("windows", []))):
                raise ValueError("Previously recorded coverage lost at " + stamp)


def collect_source(meta, seed, index, errors):
    """Read both documents before changing anything. SHA-256 refers to the publisher CSV."""
    key = meta["id"]
    body = (seed / key).read_bytes() if seed else get(meta["feed"])
    info = (seed / (key + "-metadata")).read_bytes() if seed else get(meta["metadata_url"])
    groups, receipt = parse(meta, body, info)
    preserve(DATA / key, groups, index)
    previous = index.get("source_check", {})
    if previous.get("source_updated", "") > receipt["source_updated"]:
        raise ValueError("Catalogue source timestamp moved backwards")
    observed = now()
    index["source_check"] = receipt
    for period, rows in sorted(groups.items()):
        yield period, meta["feed"], rows, observed, receipt["sha256"]
