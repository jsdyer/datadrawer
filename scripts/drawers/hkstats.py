"""Hong Kong Census and Statistics Department web tables from DATA.GOV.HK."""

from collections import defaultdict
import json
import re


DIVISIONS = (
    "Total", "Food and non-alcoholic beverages", "Alcoholic beverages and tobacco",
    "Clothing and footwear", "Housing, water, electricity, gas and other fuels",
    "Furnishings, household equipment and routine household maintenance", "Health",
    "Transport", "Information and communication", "Recreation, sport and culture",
    "Education services", "Restaurants and accommodation services",
    "Insurance and financial services",
    "Personal care, social protection and miscellaneous goods and services",
)
BASKETS = {"CC_CM_1920": "HK", "A_CM_1920": "HK-A", "B_CM_1920": "HK-B", "C_CM_1920": "HK-C"}


def records(data, table):
    doc = json.loads(data)
    header, rows = doc["header"], doc["dataSet"]
    if (header["status"]["code"] != 0 or f"?id={table}&" not in header["status"]["apiHelp"]
            or not rows or len(rows) != header["count"]["noOfRecords"]):
        raise ValueError("Wrong or incomplete Hong Kong table " + table)
    return rows


def month(raw):
    if not re.fullmatch(r"[0-9]{4}(?:0[1-9]|1[0-2])", raw):
        raise ValueError("Invalid Hong Kong reference month")
    return raw[:4] + "-" + raw[4:]


def births(data):
    """Use both-sex occurrences, checking each complete year against the published total."""
    months, totals, provisional = defaultdict(dict), {}, set()
    for r in records(data, "115-01012A"):
        if r["SEX"] in {"F", "M"}:
            continue
        value, period = r["figure"], r["period"]
        if ((r["SEX"], r["SEXDesc"], r["sv"], r["svDesc"]) != ("", "Total", "BIRTH", "Number")
                or type(value) is not int or value <= 0 or r["sd_value"] not in ("", "p")):
            raise ValueError("Unexpected Hong Kong birth measure")
        if r["freq"] == "Y" and re.fullmatch(r"[0-9]{4}", period) and int(period) not in totals:
            year = int(period)
            totals[year] = value
        elif r["freq"] == "M":
            year, m = map(int, month(period).split("-"))
            if m in months[year]:
                raise ValueError("Duplicate Hong Kong birth month")
            months[year][m] = value
        else:
            raise ValueError("Unexpected Hong Kong birth frequency or duplicate annual count")
        if r["sd_value"] == "p":
            provisional.add(year)
    # Annual totals begin in 1961. Monthly detail starts in 1976.
    if not months or min(months) != 1976 or max(totals, default=0) > max(months):
        raise ValueError("Incomplete Hong Kong birth history")
    for year in range(1976, max(months) + 1):
        counts = months[year]
        if (year == max(months) and year not in totals and len(counts) < 12
                and sorted(counts) == list(range(1, len(counts) + 1))):
            continue
        if len(counts) != 12 or sum(counts.values()) != totals.get(year):
            raise ValueError(f"Check Hong Kong monthly and annual birth counts in {year}")
        note = "Hong Kong Census and Statistics Department 115-01012A, by month of occurrence."
        if year in provisional:
            note += " Provisional figures."
        yield year, [counts[m] for m in range(1, 13)], note


def prices(data):
    """Read published rates directly. Indices share the same series codes as annual changes."""
    from drawers.asiaprices import check, insert

    starts = dict.fromkeys(BASKETS.values(), "2005-01")
    starts.update({f"HK-{n:02}": "2005-10" for n in range(1, len(DIVISIONS))})
    result = {}
    for r in records(data, "510-60003"):
        if r["freq"] != "M" or r["svDesc"] != "Year-on-year % change":
            continue
        code, division = BASKETS[r["sv"]], r["COICOP"]
        if division == "":
            division = 0
        elif type(division) is not int or not 1 <= division < len(DIVISIONS):
            raise ValueError("Unexpected Hong Kong CPI division")
        if r["COICOPDesc"] != DIVISIONS[division]:
            raise ValueError("Hong Kong CPI division label changed")
        if division:
            if code != "HK":
                continue  # Spending-range subindices contribute only their all-items rate.
            code = f"HK-{division:02}"
        period, value, flag = month(r["period"]), r["figure"], r["sd_value"]
        if period < starts[code] and value == "" and flag == "N.A.":
            continue  # The first nine months of 2005 have no divisional rates.
        if type(value) not in (int, float) or not (flag == "" or (flag == "[φ3]" and value == 0)):
            raise ValueError("Missing or flagged Hong Kong CPI rate")
        insert(result, code, period, str(value))
    return check(result, starts)
