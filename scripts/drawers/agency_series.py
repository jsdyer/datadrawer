"""National aggregate series from CMS, NHS England and federal OSHA."""
import calendar
import csv
import io
import json
import re
from datetime import datetime
from urllib.parse import urlencode, urlsplit

from bs4 import BeautifulSoup
from openpyxl import load_workbook

from drawers import row
from drawers.profiles import natural, unique


def source_url(url, host):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc != host:
        raise ValueError(f"Expected a published file from {host}")
    return url


def continuous_months(periods):
    dates = sorted(periods)
    for a, b in zip(dates, dates[1:]):
        year, month = map(int, a.split("-"))
        next_month = f"{year + (month == 12):04}-{month % 12 + 1:02}"
        if b != next_month:
            raise ValueError(f"Missing month after {a}")


def medicare(meta, fetch):
    catalogue = json.loads(fetch("cms-catalogue", meta["feed"]))
    dataset, = [d for d in catalogue["dataset"] if d["title"].startswith("Medicare Monthly Enrollment :")]
    api, = [d for d in dataset["distribution"] if d.get("format") == "API" and d.get("description") == "latest"]
    query = urlencode({"filter[BENE_GEO_LVL]": "National", "size": 1000})
    url = source_url(api["accessURL"], "data.cms.gov") + "?" + query
    months = {}
    for record in json.loads(fetch("medicare-national", url)):
        if record["BENE_GEO_LVL"] != "National" or record["BENE_STATE_ABRVTN"] != "US":
            raise ValueError("National enrollment filter failed")
        if record["MONTH"] == "Year":
            continue
        month = list(calendar.month_name).index(record["MONTH"])
        period = f"{int(record['YEAR']):04}-{month:02}"
        counts = {k: natural(record[col]) for k, col in meta["fields"].items()}
        if counts["original"] + counts["managed"] != counts["total"]:
            raise ValueError(f"Medicare coverage counts do not reconcile in {period}")
        unique(months, period, counts)
    continuous_months(months)
    if min(months) != "2013-01" or max(months) != api["temporal"][0]["endDate"][:7]:
        raise ValueError("Incomplete national enrollment history")
    for period, counts in months.items():
        for key, value in counts.items():
            yield period, row(key, meta["labels"][key], value, "National monthly enrollment · " + meta["fields"][key], source=url)


def open_payments(meta, fetch):
    catalogue = json.loads(fetch("payments-catalogue", meta["feed"]))
    summary, = [d for d in catalogue if d["title"] == "Summary Dashboard - all years"]
    file, = [d for d in summary["distribution"] if d.get("mediaType") == "text/csv"]
    url = source_url(file["downloadURL"], "download.cms.gov")
    reader = csv.DictReader(io.StringIO(fetch("payments-summary", url).decode("utf-8-sig")))
    years = sorted(int(c[3:]) for c in reader.fieldnames if re.fullmatch(r"PY_\d{4}", c))
    if not years or years != list(range(years[0], years[-1] + 1)):
        raise ValueError("Missing Open Payments program year")
    table = {}
    for record in reader:
        unique(table, record["Data_Metrics"], record)
    for key, metric in meta["fields"].items():
        record = table[metric]
        for year in years:
            raw = record[f"PY_{year}"]
            value = natural(raw) if key == "records" else float(raw)
            yield str(year), row(key, meta["labels"][key], value, metric, unit=meta["units"][key], source=url)


NHS_COLUMNS = {
    "waiting": "Total waiting (mil) with estimates for missing data",
    "within": "No. within 18 weeks with estimates for missing data",
    "over18": "No. > 18 weeks with estimates for missing data",
    "longwait": "No. > 52 weeks with estimates for missing data",
    "within18": "% within 18 weeks with estimates for missing data",
}


def nhs_counts(data):
    book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        rows = iter(book["Full Time Series"].values)
        header = next(r for r in rows if "Incomplete RTT pathways" in r and "Month" in r)
        start = header.index("Incomplete RTT pathways")
        stop = next(i for i in range(start + 1, len(header)) if header[i])
        subheaders = next(rows)
        col = {k: subheaders.index(v, start, stop) for k, v in NHS_COLUMNS.items()}
        result = {}
        for record in rows:
            amount = record[col["waiting"]]
            if amount is None or amount == "-":
                continue
            date = record[header.index("Month")]
            if not isinstance(date, datetime):
                # The workbook marks a coverage change by prefixing Feb-24 with an asterisk.
                date = datetime.strptime(str(date).strip("* "), "%b-%y")
            key = date.strftime("%Y-%m")
            within, over, longwait = (record[col[k]] for k in ("within", "over18", "longwait"))
            fraction = record[col["within18"]]
            if within + over != amount or not 0 <= longwait <= over or abs(within / amount - fraction) > 0.00005:
                raise ValueError(f"RTT counts or percentage disagree in {key}")
            unique(result, key, {"waiting": amount, "longwait": longwait, "within18": round(100 * fraction, 2)})
    finally:
        book.close()
    continuous_months(result)
    return result


def page_links(data):
    page, = json.loads(data)
    return BeautifulSoup(page["content"]["rendered"], "html.parser").select("a[href]")


def nhs(meta, fetch):
    index = page_links(fetch("nhs-index", meta["feed"]))
    years = sorted({m[1] for a in index if (m := re.search(r"/(rtt-data-\d{4}-\d{2})/?$", a["href"]))}, reverse=True)
    for slug in years[:2]:
        page = meta["feed"].replace("slug=rtt-waiting-times", "slug=" + slug)
        files = {}
        for a in page_links(fetch("nhs-" + slug, page)):
            text = a.get_text(" ", strip=True)
            match = re.search(r"RTT Overview Timeseries Including Estimates for Missing Trusts\s+([A-Za-z]{3}\d\d)\b", text, re.I)
            if match and a["href"].lower().endswith(".xlsx"):
                period = datetime.strptime(match[1], "%b%y").strftime("%Y-%m")
                files[period] = source_url(a["href"], "www.england.nhs.uk")
        if files:
            edition = max(files)
            url = files[edition]
            break
    else:
        raise ValueError("Cannot locate the national RTT overview workbook")
    months = nhs_counts(fetch("nhs-workbook", url))
    if min(months) != "2007-08" or max(months) != edition:
        raise ValueError("RTT workbook dates disagree with the publication")
    for period, counts in months.items():
        for key, value in counts.items():
            yield period, row(key, meta["labels"][key], value, "Incomplete RTT pathways · " + NHS_COLUMNS[key],
                              unit=meta["units"][key], source=url)


def inspection_tables(meta, fetch):
    years = {}
    for label, url in meta["summaries"].items():
        doc = BeautifulSoup(fetch("osha-" + label, url), "html.parser")
        table, = [t for t in doc.select("table") if "OSHA Inspection Statistics" in t.get_text(" ", strip=True)]
        lines = [[c.get_text(" ", strip=True) for c in tr.select("td, th")] for tr in table.select("tr")]
        periods = [re.fullmatch(r"FY\s*(\d{4})\s*\**", value)[1] for value in lines[0][1:]]
        data = {cells[0]: cells[1:] for cells in lines[1:] if cells}
        measures = {key: data[name] for key, name in meta["fields"].items()}
        if any(len(v) != len(periods) for v in measures.values()):
            raise ValueError("Incomplete OSHA table")
        for i, period in enumerate(periods):
            values = {k: natural(v[i].rstrip(" *").replace(",", "")) for k, v in measures.items()}
            if values["programmed"] + values["unprogrammed"] != values["total"]:
                raise ValueError(f"OSHA inspection counts do not reconcile in FY{period}")
            years[period] = (url, values)
    if sorted(map(int, years)) != list(range(int(min(years)), int(max(years)) + 1)):
        raise ValueError("Missing fiscal year in federal inspection summaries")
    for period, (url, counts) in years.items():
        for key, value in counts.items():
            yield period, row(key, meta["labels"][key], value, "Federal OSHA · FY " + period + " · " + meta["fields"][key], source=url)


def records(meta, fetch):
    readers = {"medicare": medicare, "openpayments": open_payments, "nhsrtt": nhs, "oshainspections": inspection_tables}
    yield from readers[meta["id"]](meta, fetch)
