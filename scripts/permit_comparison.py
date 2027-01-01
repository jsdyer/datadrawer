"""Reproduce the Vancouver comparison offline from the original November 20 CSV."""

import argparse
import csv
from datetime import date
import io
from pathlib import Path
import re
import sys

from archive import DATA, dump, read, sha

SOURCE = ("https://raw.githubusercontent.com/UBC-MDS-2026-27/"
          "DSCI-522-Group-38-Predicting-Vancouver-Building-Permit-Times/"
          "3032b0997693c27afb23960cbbe072e4e28cd819/data/raw/raw_data.csv")
NOVEMBER_SHA256 = "09533e17569b3f908eb9e9838608fb78e5c98d5d29f078ebf83a8ed765259d72"
BASELINE_SHA256 = "6e4c5fb75a766c6465d167849007aebebf9571a135085707c90639d91fad08a2"
HEADER = ("permitnumber", "issuedate_november_copy", "issuedate_city_2027-01-01")


def add(dates, number, issued):
    if not isinstance(number, str) or not re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", number):
        raise ValueError("Malformed permit number")
    if number in dates:
        raise ValueError("Duplicate permit number")
    if not isinstance(issued, str) or date.fromisoformat(issued).isoformat() != issued:
        raise ValueError("Malformed issue date")
    dates[number] = issued


EXACT = tuple(re.compile(r"\bstage " + n + r"\b", re.I) for n in ("1", "2"))
VARIANTS = tuple(re.compile(r"\bstage\s*#?\s*(?:" + n + r")\b", re.I) for n in ("1|one|i", "2|two|ii"))


def parse_november(stream, stages=None, variants=None):
    rows = csv.DictReader(stream, delimiter=";", strict=True)
    fields = rows.fieldnames or []
    if len(fields) != len(set(fields)) or not {"permitnumber", "issuedate", "yearmonth"} <= set(fields):
        raise ValueError("Unexpected November CSV header")
    if (stages is not None or variants is not None) and "projectdescription" not in fields:
        raise ValueError("Missing November project description column")
    dates = {}
    for row in rows:
        if None in row or None in row.values() or row["issuedate"][:7] != row["yearmonth"]:
            raise ValueError("Malformed November CSV row or inconsistent issue month")
        add(dates, row["permitnumber"], row["issuedate"])
        for ids, patterns in ((stages, EXACT), (variants, VARIANTS)):
            if ids is not None and all(p.search(row["projectdescription"]) for p in patterns):
                ids.add(row["permitnumber"])
    return dates


def baseline():
    # Later revisions must never change the reference date of this comparison.
    first = read(DATA / "vanpermits/permit-log.json")["editions"][0]
    if sha(dump(first)) != BASELINE_SHA256:
        raise ValueError("The saved January 1 baseline differs from the reviewed edition")
    dates = {}
    for number, issued, _area in first["changes"]:
        add(dates, number, issued)
    return dates


def differences(earlier, later):
    return [(key, earlier[key], later[key]) for key in sorted(earlier.keys() & later.keys())
            if earlier[key] != later[key]]


def stage_counts(earlier, later, stages):
    shared = earlier.keys() & later.keys()
    changed = {key for key in shared if earlier[key] != later[key]}
    unchanged = shared - changed
    return ((len(changed & stages), len(changed)), (len(unchanged & stages), len(unchanged)))


def compare(path, report=None):
    raw = path.read_bytes()
    if sha(raw) != NOVEMBER_SHA256:
        raise ValueError("November CSV SHA-256 mismatch. Use the original bytes from " + SOURCE)
    stages, variants = set(), set()
    with io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline="") as stream:
        earlier = parse_november(stream, stages, variants)
    later = baseline()
    if (len(earlier), len(later), len(earlier.keys() & later.keys())) != (52722, 53170, 52716):
        raise ValueError("Unexpected permit coverage")
    if report is not None:
        for method, ids in (("Exact phrases", stages), ("Including variants", variants)):
            for group, (count, total) in zip(("changed", "unchanged"), stage_counts(earlier, later, ids)):
                print(f"{method}, {group} dates: {count}/{total} ({count/total:.2%})", file=report)
    return differences(earlier, later)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, epilog=SOURCE)
    parser.add_argument("november_csv", type=Path, help="Original unedited raw_data.csv")
    try:
        changes = compare(parser.parse_args().november_csv, report=sys.stderr)
    except (ValueError, OSError, csv.Error, KeyError, IndexError) as exc:
        parser.error(str(exc))
    sys.stdout.reconfigure(newline="")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(HEADER)
    writer.writerows(changes)
