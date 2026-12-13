"""Annual guest nights at Moroccan tourist accommodation, by destination and market."""
from datetime import date
from io import BytesIO
import json
from urllib.parse import urlsplit
from zipfile import ZipFile

from openpyxl import load_workbook

from drawers import get, now, row


def workbook_url(spec, doc):
    package = doc["result"]
    if (doc.get("success") is not True or package["id"] != spec["dataset"]
            or package["organization"]["name"] != "ministere-du-tourisme"
            or package["license_id"] != "odc-odbl" or package["state"] != "active"):
        raise ValueError("Review the identity and licence of the Moroccan tourism dataset")
    matches = [r for r in package["resources"]
               if r["format"].upper() == "XLSX" and r["state"] == "active"]
    if len(matches) != 1:
        raise ValueError("Expected a single tourism workbook in the CKAN record")
    resource = matches[0]
    link = urlsplit(resource["url"])
    prefix = f'/data/fr/dataset/{spec["dataset"]}/resource/{resource["id"]}/download/'
    if (link.scheme != "https" or link.netloc != "data.gov.ma" or link.query or link.fragment
            or not link.path.startswith(prefix) or not link.path.lower().endswith(".xlsx")
            or "/" in link.path[len(prefix):]):
        raise ValueError("Check the published tourism workbook address")
    return resource["url"]


def table(spec, blob):
    with ZipFile(BytesIO(blob)) as archive:
        if sum(m.file_size for m in archive.infolist()) > 16_000_000:
            raise ValueError("Unexpected workbook size")
    wb = load_workbook(BytesIO(blob), read_only=True, data_only=True)
    try:
        if len(wb.worksheets) != 1:
            raise ValueError("Review new workbook tabs")
        sheet = wb.active
        sheet.reset_dimensions()
        records = sheet.values
        header, *years = next(records)
        if (header != spec["header"] or not years or any(type(y) is not int for y in years)
                or not 1900 <= years[0] <= 2012 or not 2020 <= years[-1] < date.today().year
                or years != list(range(years[0], years[-1]+1))):
            raise ValueError("Unexpected guest-night columns or incomplete years")
        result = {y: {} for y in years}
        seen = set()
        for name, *counts in records:
            if not isinstance(name, str) or name.strip() not in spec["rows"]:
                raise ValueError("Review new guest-night categories")
            code = spec["rows"][name.strip()]
            if code in seen:
                raise ValueError("Duplicate guest-night row")
            seen.add(code)
            if (len(counts) != len(years)
                    or any(type(v) is not int or v < 0 for v in counts)):
                raise ValueError("Invalid guest-night count")
            for year, count in zip(years, counts):
                result[year][code] = count
        if seen != set(spec["rows"].values()):
            raise ValueError("Missing guest-night row")
        return result
    finally:
        wb.close()


def compare(meta, destinations, markets, links):
    """Join only at the national calendar year. Markets and destinations overlap."""
    if destinations.keys() != markets.keys():
        raise ValueError("The two Morocco tables cover different years")
    last = {}
    for year in sorted(destinations):
        places, guests = destinations[year], markets[year]
        total = guests["RES"] + guests["NON"]
        counts = dict(places, **guests, ALL=total)
        if set(counts) != set(meta["labels"]) or len(counts) != len(places) + len(guests) + 1:
            raise ValueError("Check Morocco code and label mappings")
        if (not total or sum(places.values()) > total
                or sum(guests.values()) - total > guests["NON"]):
            raise ValueError("Tourism subtotals exceed published totals")
        rows = []
        for code, value in counts.items():
            group = ("destination" if code in places else
                     "total" if code in {"RES", "NON", "ALL"} else "market")
            change = round(100*(value-last[code])/last[code], 2) if last.get(code) else None
            share = round(100*value/total, 2)
            detail = f"{share:.2f}% of Morocco’s {total:,} guest nights."
            fields = {}
            if group == "destination":
                rank = 1 + sum(v > value for v in places.values())
                fields["rank"] = rank
                detail += f" Rank {rank} of {len(places)} listed destinations."
            elif code == "ALL":
                detail = f'{guests["RES"]:,} resident and {guests["NON"]:,} non-resident nights.'
            if change is not None:
                detail += f" Change from {year-1} {change:+.2f}%."
            detail += " MTAESS via data.gov.ma · ODbL 1.0."
            rows.append(row(code, meta["labels"][code], value, detail, group=group,
                            share_pct=share, change_pct=change, **fields,
                            source=links["destination" if code in places else "market"]))
        yield f"{year}-01", rows
        last = counts


def collect_source(meta, seed, index, errors):
    links, records = {}, {}
    for spec in meta["sources"]:
        key = spec["key"]
        raw = (seed / f"{key}.json").read_bytes() if seed else get(spec["url"], limit=1_000_000)
        links[key] = workbook_url(spec, json.loads(raw))
        blob = (seed / f"{key}.xlsx").read_bytes() if seed else get(links[key], limit=2_000_000)
        records[key] = table(spec, blob)
    checked = now()
    for period, rows in compare(meta, records["destination"], records["market"], links):
        yield period, meta["url"], rows, checked
