"""Reproduce five reviewed chart extracts. An upstream revision requires human review first."""

import argparse
import csv
from io import StringIO
import json
from pathlib import Path

from archive import DATA, dump, get, read, save, sha
from collect import collect


def eggs(meta, data):
    periods = {}
    for r in csv.DictReader(StringIO(data.decode("utf-8-sig"))):
        key = r["geography"].lower()
        if key not in meta["labels"] or r["measure"] != "Eggs, Large":
            continue
        month = r["survey_month"]
        url = r["source_workbook"]
        source, prices, cells = periods.setdefault(month, (url, {}, {}))
        if (key in prices or source != url or not month.endswith("-03")
                or r["survey_size"] != "12 Eggs" or r["terms"] != meta["licence"]):
            raise ValueError("Review the survey sample, package or licence")
        prices[key] = float(r["price_cad"]) if r["price_cad"] else None
        cells[key] = f"March {month[:4]} · {r['sheet']} · {r['cell']} · 12 large eggs"
    for month, (source, prices, cells) in sorted(periods.items()):
        yield month[:4] + "-01", source, prices, cells


def standards(meta, data, sources):
    d = json.loads(data)
    source = json.loads(sources)["files"]["standards.csv"]["url"]
    ports = {p["name"]: p["values"] for p in d["ports"]}
    values = {k: ports[label] for k, label in meta["labels"].items()}
    if any(len(v) != len(d["months"]) for v in values.values()):
        raise ValueError("Misaligned monthly standards")
    for i, period in enumerate(d["months"]):
        rates = {}
        for k, series in values.items():
            value = series[i]
            if value is not None and (type(value) is not int or not 0 <= value <= 10000):
                raise ValueError("Expected hundredths of a percentage point")
            rates[k] = None if value is None else value / 100
        yield period, source, rates, "Canada-bound · share of time within the service standard"


def incidents(meta, data):
    d = json.loads(data)
    metric = d["metrics"]["ssc"]
    if (metric["hours"], metric["unit"], metric["threshold"]) != (4, "percent", 60):
        raise ValueError("Review the incident definition or target")
    for month, row in sorted(metric["rows"].items()):
        value = row["monthly"]
        detail = f"SSC · source row {row['row']} · monthly result · {row['rawMonthly']}"
        if value is not None and not 0 <= value <= 100:
            raise ValueError("Invalid incident rate")
        yield month, d["source"]["url"], {"monthly": value, "target": metric["threshold"]}, {
            "monthly": detail, "target": metric["targetText"]
        }


def highway(meta, data, sources):
    d, index = json.loads(data), json.loads(sources)
    if d["edition"] != index["edition"]:
        raise ValueError("Mismatched DriveBC editions")
    for year, edition in sorted(d["years"].items()):
        segment = edition["roads"].get("route:Highway 3", {}).get("11", {})
        days = segment.get("all", [0])[0]
        closed = segment.get("closed", [0])[0] if days else None
        if not 0 <= (closed or 0) <= days <= 30:
            raise ValueError("Invalid November day count")
        detail = f"November {year} · {days} dates with any report for Highway 3"
        yield year + "-01", index["sources"][year], {"closed": closed}, detail


def programs(meta, data):
    for r in json.loads(data)["editions"]:
        month = r["month"]
        if month < "2021-03":
            continue  # Leave the earlier regulatory regime separate.
        last = int(month[5:])
        if last not in (3, 6, 9, 12):
            raise ValueError("Unexpected quarter end")
        first = f"{month[:4]}-{last - 2:02d}"
        gap = r.get("gap")
        detail = f"{month} · {gap or 'distinct program identifiers in the provincial edition'}"
        yield first, meta["url"] if gap else r["url"], {"programs": None if gap else r["programs"]}, detail


READERS = {"iqaluiteggs": eggs, "borderstandards": standards, "ssctarget": incidents,
           "bcclosures": highway, "albertaprograms": programs}


def extract(meta, fetch):
    inputs = []
    for url, digest in meta["exports"].items():
        data = fetch(url)
        if sha(data) != digest:
            raise ValueError("New export requires review: " + url)
        inputs.append(data)
    rows = list(READERS[meta["id"]](meta, *inputs))
    if len(rows) < meta["minimum_periods"] or any(row[2].keys() != meta["labels"].keys() for row in rows):
        raise ValueError("Incomplete series")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-root", type=Path, help="Read sibling <tool>/dist exports offline")
    parser.add_argument("--only", choices=READERS)
    args = parser.parse_args()

    def fetch(url):
        if not args.local_root:
            return get(url)
        tool, path = url.removeprefix("https://coolcode.ca/").split("/", 1)
        return (args.local_root / tool / "dist" / path).read_bytes()

    # Verify the entire selection before publishing any file.
    pending = {}
    for key in READERS:
        if not args.only or key == args.only:
            meta = read(DATA / key / "about.json")
            pending[key] = (meta, extract(meta, fetch))
    status = read(DATA / "status.json")
    for key, (meta, rows) in pending.items():
        meta["figures_sha256"] = sha(dump(rows))
        save(DATA / key / "figures.json", rows)
        (DATA / key / "about.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
        collect(only=key, force=True)
        current = read(DATA / key / "index.json")
        if current["errors"]:
            raise ValueError(current["errors"])
        print(key, len(rows), rows[0][0], rows[-1][0], flush=True)
    # A limited review must not advance the full archive's freshness.
    updated = read(DATA / "status.json")
    updated.update({k: status[k] for k in ("checked_at", "attempted")})
    save(DATA / "status.json", updated)


if __name__ == "__main__":
    main()
