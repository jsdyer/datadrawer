"""South Korean birth registrations from DATA.GO.KR file 3033249 (MOIS)."""

import csv
import io
import re
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from drawers import get


NOTE = ("MOIS resident register. The month records registration, "
        "which can be later than the birth.")


def last_full_year(page):
    """Use the release shown on the CSV form, even around the January update."""
    fields = {name: int(value) for value, name in re.findall(
        r'<input type="hidden" value="([0-9]+)" name="search(Year|Month)End">',
        page.decode("utf-8"),
    )}
    month = fields.get("Month", 0)
    year = fields.get("Year", 0)
    if not 1 <= month <= 12 or not 2008 <= year <= 2100:
        raise ValueError("Check the MOIS release date")
    return year if month == 12 else year - 1


def download(url, first, last):
    # The ministry's public CSV form limits national monthly files to 60 months.
    post = urlencode(dict(
        sltOrgType="1", sltOrgLvl1="A", sltOrgLvl2="",
        searchYearStart=first, searchMonthStart="01",
        searchYearEnd=last, searchMonthEnd="12",
        sltOrderType="1", sltOrderValue="ASC", category="birth", state="1",
    )).encode()
    request = Request(url, data=post, headers={
        "User-Agent": "CoolCode.ca public archive (+https://coolcode.ca/about/)"
    })
    for attempt in range(3):
        try:
            with urlopen(request, timeout=45) as response:
                data = response.read(1_000_001)
                if len(data) > 1_000_000:
                    raise ValueError("Unexpected MOIS file size")
                return data
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def count(s):
    if not re.fullmatch(r"[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+", s):
        raise ValueError("Invalid MOIS count")
    return int(s.replace(",", ""))


def registrations(data, first, last):
    """Keep the official national total. Early files lack reliable sex splits."""
    reader = csv.reader(io.StringIO(data.decode("cp949")), strict=True)
    columns = ["행정구역"] + [
        f"{year}년{month:02}월_{field}"
        for year in range(first, last + 1)
        for month in range(1, 13)
        for field in ("남자인구수", "여자인구수", "계")
    ]
    if next(reader, []) != columns:
        raise ValueError("Unexpected MOIS months or columns")
    rows = {}
    for row in reader:
        if len(row) != len(columns):
            raise ValueError("Incomplete MOIS file")
        match = re.fullmatch(r"(.+?)\s*\(([0-9]{10})\)", row[0])
        if not match or match[2] in rows:
            raise ValueError("Invalid or duplicate MOIS region")
        if match[2] == "1000000000" and match[1] != "전국":
            raise ValueError("Check the MOIS national series")
        rows[match[2]] = row
    national = rows.pop("1000000000", None)
    if not national or not rows:
        raise ValueError("Missing MOIS national or regional records")
    for year in range(first, last + 1):
        months = []
        for month in range(1, 13):
            col = 3 * (12 * (year - first) + month)
            total = count(national[col])
            # Area codes can retire or change. Only sum available regions as a check.
            subtotal = sum(count(r[col]) for r in rows.values() if r[col])
            if total <= 0 or subtotal != total:
                raise ValueError(f"Inconsistent MOIS registrations for {year}-{month:02}")
            months.append(total)
        yield year, months, NOTE


def years(source, seed):
    page = (seed / "src-kr-latest").read_bytes() if seed else get(source["source"])
    end = last_full_year(page)
    for start in range(source["first_year"], end + 1, 5):
        stop = min(start + 4, end)
        data = ((seed / f"src-kr-{start}").read_bytes() if seed
                else download(source["url"], start, stop))
        yield from registrations(data, start, stop)
