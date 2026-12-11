"""Official survey files, monthly programme totals and Canadian statistical vectors."""
import calendar
import csv
import io
import json
import re
from collections import Counter
from datetime import date
from urllib.parse import urljoin, urlsplit
from zipfile import ZipFile

from bs4 import BeautifulSoup
from openpyxl import load_workbook

from drawers.agency_series import continuous_months
from drawers.overseas import datapoint


def csv_records(data, encoding="utf-8-sig"):
    return csv.DictReader(io.TextIOWrapper(io.BytesIO(data), encoding=encoding, newline=""))


def published_url(url, domain):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname != domain or parts.username or parts.password:
        raise ValueError("Unexpected download host")
    return url.replace(" ", "%20")


def package_file(meta, fetch):
    package = json.loads(fetch(meta["id"] + "-catalogue", meta["feed"]))
    if not package["success"] or package["result"]["id"] != meta["package"]:
        raise ValueError("Unexpected government catalogue record")
    resource, = [r for r in package["result"]["resources"] if r["id"] == meta["resource"]]
    return published_url(resource["url"], meta["download_host"])


def canadian_statistics(meta, fetch):
    payload = meta["request"]["body"]
    records = json.loads(fetch(meta["id"], meta["feed"], payload))
    vectors = {int(v): k for k, v in meta["vectors"].items()}
    seen = set()
    for series in records:
        obj = series["object"]
        vector = obj["vectorId"]
        if series["status"] != "SUCCESS" or obj["productId"] != meta["product"] or vector not in vectors or vector in seen:
            raise ValueError("Unexpected or duplicate Statistics Canada vector")
        seen.add(vector)
        years = set()
        for sample in obj["vectorDataPoint"]:
            year = date.fromisoformat(sample["refPer"]).year
            if (sample["frequencyCode"] != 12 or sample["scalarFactorCode"] != meta["scalar"]
                    or year in years or sample["securityLevelCode"] != 0):
                raise ValueError("Statistical frequency, scale, access or period changed")
            years.add(year)
            value = sample["value"]
            if value is None:
                continue
            source = f"https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid={meta['product']}01"
            detail = f"Vector v{vector} · {year} · released {sample['releaseTime'][:10]}"
            if meta.get("academic_year"):
                source = meta["url"]
                end = date.fromisoformat(sample["refPer2"]).year
                if end != year + 1:
                    raise ValueError("Unexpected academic reporting period")
                detail = f"Vector v{vector} · {year}/{end} fall snapshot · released {sample['releaseTime'][:10]}"
            flag = {0: "", 1: "preliminary", 3: "revised"}.get(sample["symbolCode"])
            if flag is None:
                raise ValueError("Unknown Statistics Canada observation symbol")
            reading = datapoint(meta, vectors[vector], value, detail, source)
            if flag:
                reading["observation_flag"] = flag
                reading["detail"] += " · " + flag
            yield str(year), reading
    if seen != set(vectors):
        raise ValueError("Missing statistical vector")


def bc_libraries(meta, fetch):
    url = package_file(meta, fetch)
    rows = csv_records(fetch("bc-library-survey", url))
    keys = {v: k for k, v in meta["symbols"].items()}
    pairs = set()
    for r in rows:
        symbol = r["101 Library Symbol"]
        if symbol not in keys:
            continue
        year = int(r["Period"])
        pair = (symbol, year)
        if pair in pairs:
            raise ValueError("Duplicate B.C. library system and survey year")
        pairs.add(pair)
        raw = r[meta["column"]].strip().replace(",", "")
        if raw.casefold() in {"", "n/a", "n.d.", "-"}:
            continue
        yield str(year), datapoint(meta, keys[symbol], int(raw), f"{symbol} · survey field {meta['column']}", url)
    if {s for s, _ in pairs} != set(keys):
        raise ValueError("Missing configured library system")


def permit_processing(meta, fetch):
    url = package_file(meta, fetch)
    book = load_workbook(io.BytesIO(fetch("ircc-study", url)), data_only=True, read_only=True)
    try:
        sheet = book.worksheets[0]
        rows = iter(sheet.values)
        for row in rows:
            if "Applications Processed by IRCC for New Study Permit Applications (in Persons)" in str(row[0]):
                break
        else:
            raise ValueError("Unexpected IRCC series or unit")
        for row in rows:
            if any(isinstance(x, int) and 2000 <= x <= 2100 for x in row[1:]):
                years = row
                break
        else:
            raise ValueError("IRCC reporting year header missing")
        months = next(rows)
        total = next(rows)
        if total[0] != "Total":
            raise ValueError("IRCC national total missing")
        year = None
        seen = set()
        for y, m, value in zip(years[1:], months[1:], total[1:]):
            if isinstance(y, int) and 2000 <= y <= 2100:
                year = y
            name = str(m or "").strip()
            if name not in list(calendar.month_name)[1:]:
                continue
            period = f"{year:04}-{list(calendar.month_name).index(name):02}"
            if period in seen or not isinstance(value, int) or value < 0:
                raise ValueError("Missing or duplicate IRCC monthly national total")
            seen.add(period)
            yield period, datapoint(meta, "processed", value, "Total row · new study permits, persons", url)
        continuous_months(seen)
    finally:
        book.close()


def survey_areas(meta, fetch):
    url = package_file(meta, fetch)
    rows = csv_records(fetch("chs-areas", url))
    counts = Counter()
    ids = set()
    years = []
    for r in rows:
        ident = r["OBJECTID"]
        if not ident or ident in ids:
            raise ValueError("Missing or duplicate Canadian Hydrographic Service survey area")
        ids.add(ident)
        year = date.fromisoformat(r["SUREND"]).year
        years.append(year)
        counts[year, r["REGION"]] += 1
    if not years or set(meta["regions"].values()) - {region for _, region in counts}:
        raise ValueError("Missing hydrographic survey region")
    for year in range(min(years), max(years) + 1):
        for key, region in meta["regions"].items():
            yield str(year), datapoint(meta, key, counts[year, region], f"Survey Index · {region} · SUREND year", url)


def library_visits(meta, fetch):
    index = BeautifulSoup(fetch("imls-releases", meta["feed"]), "html.parser")
    releases = {}
    for a in index.select("a[href]"):
        url = urljoin(meta["feed"], a["href"])
        name = urlsplit(url).path.rsplit("/", 1)[-1].lower()
        match = re.fullmatch(r"pls_fy(20[0-9]{2})(?:_data_files)?_csv\.zip", name)
        if match and int(match[1]) >= meta["start_year"]:
            year = int(match[1])
            url = published_url(url, "www.imls.gov")
            if year in releases and releases[year] != url:
                raise ValueError("Conflicting IMLS edition links")
            releases[year] = url
    if not releases or set(releases) != set(range(meta["start_year"], max(releases) + 1)):
        raise ValueError("Missing IMLS public library survey edition")
    for year, url in sorted(releases.items()):
        with ZipFile(io.BytesIO(fetch("imls-" + str(year), url))) as z:
            # The AE table contains administrative entities. The outlet table contains branches.
            short = str(year)[-2:]
            member, = [n for n in z.namelist()
                       if re.search(rf"(?:^|/)pls_fy{short}_ae_.*\.csv$", n, re.I)]
            seen = set()
            content = z.read(member)
            try:
                text = content.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = content.decode("cp1252")
            for r in csv.DictReader(io.StringIO(text)):
                code = r["FSCSKEY"]
                if code not in meta["systems"]:
                    continue
                if code in seen:
                    raise ValueError("Duplicate IMLS administrative entity")
                seen.add(code)
                value = int(r["VISITS"])
                if value < 0:  # Publisher's missing/suppressed codes are not readings.
                    continue
                yield str(year), datapoint(meta, meta["systems"][code], value,
                     f"FY {year} · FSCSKEY {code} · VISITS · flag {r['F_VISITS']} · period ends {r['ENDDATE']}", url)
            if seen != set(meta["systems"]):
                raise ValueError("Missing IMLS library system")


def medicaid(meta, fetch):
    catalogue = json.loads(fetch("medicaid-catalogue", meta["feed"]))
    dataset, = [d for d in catalogue["dataset"] if d["title"] == meta["dataset_title"]]
    dist, = [d for d in dataset["distribution"] if d.get("mediaType") == "text/csv"]
    url = published_url(dist["downloadURL"], "download.medicaid.gov")
    periods = set()
    for r in csv_records(fetch("medicaid-enrollment", url)):
        if r["State Abbreviation"] != meta["state"] or r["Final Report"] != "Y" or r["Preliminary or Updated"] != "U":
            continue
        raw = r["Reporting Period"]
        if not re.fullmatch(r"\d{4}(?:0[1-9]|1[0-2])", raw):
            raise ValueError("Unexpected Medicaid reporting month")
        period = raw[:4] + "-" + raw[4:]
        if period < meta["first_month"]:
            continue
        if period in periods:
            raise ValueError("Duplicate final Medicaid month")
        periods.add(period)
        values = {k: int(r[col].replace(",", "")) for k, col in meta["columns"].items()}
        if values["medicaid"] + values["chip"] != values["total"]:
            raise ValueError("Washington Medicaid and CHIP enrollment no longer reconciles")
        for key, v in values.items():
            yield period, datapoint(meta, key, v, meta["state"] + " · updated final report · " + meta["columns"][key], url)
    if not periods or min(periods) != meta["first_month"]:
        raise ValueError("Incomplete Washington enrollment history")
    continuous_months(periods)


def records(meta, fetch):
    readers = {
        "cacsi": canadian_statistics,
        "cahealthspend": canadian_statistics,
        "bclibvisits": bc_libraries,
        "castudypermits": permit_processing,
        "chsareas": survey_areas,
        "imlsvisits": library_visits,
        "wamedicaid": medicaid,
    }
    yield from readers[meta["id"]](meta, fetch)
