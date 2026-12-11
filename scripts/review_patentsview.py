"""Reproduce annual grant counts from the archived PatentsView g_patent file."""
import argparse
from collections import Counter
import csv
from datetime import date
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

from archive import DATA, now


def count_grants(rows, types, first_year, last_year):
    counts = {year: Counter() for year in range(first_year, last_year + 1)}
    for row in rows:
        if row["withdrawn"] not in {"0", "1"}:
            raise ValueError("Unexpected withdrawal flag")
        kind = row["patent_type"]
        if kind not in types or row["withdrawn"] == "1":
            continue
        year = date.fromisoformat(row["patent_date"]).year
        if year in counts:
            counts[year][kind] += 1
    if any(not values for values in counts.values()):
        raise ValueError("Missing grant year")
    return counts


def review(archive, meta):
    with archive.open("rb") as f:
        digest = hashlib.file_digest(f, "md5").hexdigest()
    if digest != meta["source_md5"]:
        raise ValueError("The ZIP does not match the checksum of the documented edition")
    with ZipFile(archive) as z, z.open("g_patent.tsv") as binary:
        rows = csv.DictReader(io.TextIOWrapper(binary, encoding="utf-8", newline=""), delimiter="\t")
        fields = {"patent_id", "patent_type", "patent_date", "withdrawn"}
        if not fields.issubset(rows.fieldnames or []):
            raise ValueError("Check the PatentsView data dictionary")
        counts = count_grants(rows, meta["labels"], meta["first_year"], int(meta["edition"][:4]))

    figures = []
    for year, count in counts.items():
        detail = f"g_patent.tsv · patent_date in {year}, withdrawn = 0, grouped by patent_type"
        figures.append([f"{year}-01", meta["edition_url"], {k: count[k] for k in meta["labels"]}, detail])
    return figures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    args = parser.parse_args()
    path = DATA / "uspatents" / "about.json"
    meta = json.loads(path.read_text())
    figures = review(args.zip, meta)
    if meta["figures"] != figures:
        meta.update(figures=figures, reviewed=now())
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
        temp.replace(path)
    print(f"Verified {len(figures)} years from {meta['edition_url']}")
