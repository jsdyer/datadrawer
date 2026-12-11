"""NHS England emergency care, EPA TRI air releases and ASIC short positions."""
import csv
import io
import json
import math
import re
from datetime import date, datetime
from decimal import Decimal

import xlrd
from bs4 import BeautifulSoup

from drawers.agency_series import continuous_months, page_links
from drawers.civic_files import published_url
from drawers.overseas import datapoint


def emergency_activity(meta, fetch):
    matches = {}
    for link in page_links(fetch("ae-index", meta["feed"])):
        label = link.get_text(" ", strip=True)
        m = re.match(r"Monthly A&E Time Series\s+([A-Za-z]+ \d{4})\b", label, re.I)
        if m and link["href"].lower().endswith(".xls"):
            period = datetime.strptime(m[1], "%B %Y").strftime("%Y-%m")
            matches.setdefault(period, set()).add(published_url(link["href"], "www.england.nhs.uk"))
    if not matches:
        raise ValueError("NHS monthly A&E workbook missing")
    latest = max(matches)
    url, = matches[latest]
    book = xlrd.open_workbook(file_contents=fetch("ae-x", url))
    sheet = book.sheet_by_name("Activity")
    header, = [i for i in range(min(sheet.nrows, 30)) if "Total Attendances" in sheet.row_values(i) and "Period" in sheet.row_values(i)]
    names = sheet.row_values(header)
    columns = {key: names.index(label) for key, label in meta["fields"].items()}
    time_column = names.index("Period")
    seen = set()
    for i in range(header + 1, sheet.nrows):
        cell = sheet.cell(i, time_column)
        if cell.value == "":
            continue
        if cell.ctype != xlrd.XL_CELL_DATE:
            raise ValueError("Unexpected NHS period")
        month = xlrd.xldate_as_datetime(cell.value, book.datemode).strftime("%Y-%m")
        vals = {key: sheet.cell_value(i, col) for key, col in columns.items()}
        if (month in seen or any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in vals.values())
                or vals["admissions"] > vals["attendances"] or vals["over12"] > vals["over4"]):
            raise ValueError("Invalid NHS activity counts")
        seen.add(month)
        for key, value in vals.items():
            yield month, datapoint(meta, key, round(value), "NHS England · Activity sheet · " + meta["fields"][key] + " · " + month, url)
    if not seen or max(seen) != latest:
        raise ValueError("NHS file does not end in the advertised month")
    continuous_months(seen)


def tri_releases(meta, fetch):
    doc = BeautifulSoup(fetch("tri-index", meta["url"]), "html.parser")
    years = {int(o["value"]) for o in doc.select("#select_year option[value]") if re.fullmatch(r"\d{4}", o["value"])}
    last = max(years)
    for year in range(meta["start_year"], last + 1):
        if year not in years:
            raise ValueError("Missing EPA TRI file year")
        for state, key in meta["states"].items():
            url = meta["feed"] + f"/{year}_{state}/csv"
            data = fetch(f"tri-{state.lower()}{str(year)[-2:]}", url)
            records = csv.DictReader(io.TextIOWrapper(io.BytesIO(data), encoding="utf-8-sig", newline=""))
            total, forms = Decimal(0), set()
            for r in records:
                if r["40. CAS#"] != meta["cas"] or r["49. FORM TYPE"] != "R":
                    continue
                ident = r["36. DOC_CTRL_NUM"]
                quantities = [Decimal(r[c]) for c in ("51. 5.1 - FUGITIVE AIR", "52. 5.2 - STACK AIR")]
                if (r["1. YEAR"] != str(year) or r["8. ST"] != state or r["50. UNIT OF MEASURE"] != "Pounds"
                        or not ident or ident in forms or any(not n.is_finite() or n < 0 for n in quantities)):
                    raise ValueError("Unexpected TRI year, state, form, weight or unit")
                forms.add(ident)
                total += sum(quantities)
            if not forms:
                raise ValueError("No quantified TRI forms for the selected chemical")
            tonnes = float(total * Decimal("0.00045359237"))
            detail = f"{state} · {year} · {len(forms)} Form R submissions · CAS {meta['cas']} · {total:,f} lb fugitive and stack air combined"
            yield str(year), datapoint(meta, key, round(tonnes, 6), detail, url)


def short_positions(meta, fetch):
    catalogue = json.loads(fetch("asic-index", meta["feed"]))
    months = {}
    for entry in catalogue:
        day = datetime.strptime(str(entry["date"]), "%Y%m%d").date()
        version = entry["version"]
        if not re.fullmatch(r"\d{3}", version):
            raise ValueError("Invalid ASIC report version")
        month = day.isoformat()[:7]
        if month < date.today().isoformat()[:7]:
            months[month] = max(months.get(month, (date.min, "")), (day, version))
    chosen = sorted(months)[-meta["months"]:]
    if len(chosen) != meta["months"]:
        raise ValueError("Incomplete ASIC archive")
    continuous_months(chosen)
    for month in chosen:
        day, version = months[month]
        url = meta["feed"].rsplit("/", 1)[0] + f"/RR{day:%Y%m%d}-{version}-SSDailyAggShortPos.csv"
        rows = csv.DictReader(io.StringIO(fetch("asic-" + month.replace("-", ""), url).decode("cp1252")))
        seen, positive, above, unavailable = set(), 0, 0, 0
        for r in rows:
            code = r["Product Code"]
            position = int(r["Reported Short Positions"])
            issued = int(r["Total Product in Issue"])
            if not code or code in seen or position < 0 or issued < 0:
                raise ValueError("Invalid or repeated ASIC product row")
            seen.add(code)
            positive += position > 0
            raw = r["% of Total Product in Issue Reported as Short Positions"]
            if raw == "-" and issued == 0:
                unavailable += position > 0
                continue
            fraction = Decimal(raw)
            if not fraction.is_finite() or fraction < 0:
                raise ValueError("Invalid ASIC short position percentage")
            above += position > 0 and fraction >= Decimal(str(meta["threshold_percent"]))
        if not positive:
            raise ValueError("Empty ASIC position report")
        for key, value in (("positive", positive), ("threshold", above)):
            detail = f"Distinct product codes · last listed report in {month} · {day} · version {version}"
            if key == "threshold" and unavailable:
                detail += f" · {unavailable} positive position(s) omitted from threshold count because ASIC published no percentage"
            yield month, datapoint(meta, key, value, detail, url)
