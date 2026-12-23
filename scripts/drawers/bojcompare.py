"""December 31 face value of each banknote denomination as a share of its own issuer's total."""

from datetime import date
import json

from drawers import get, now, row
from drawers.profiles import natural, unique


# The official denominators include older notes. Do not normalize to displayed denominations.
CANADA = dict(zip(("K1" + c for c in "ABCDEFGHIJ"), (1, 2, 5, 10, 20, 25, 50, 100, 500, 1000)))
JAPAN = {"MACCV2@01": 10000, "MACCV2@02": 5000, "MACCV201D5": 2000,
         "MACCV2@03": 1000, "MACCV2@05": 500}


def canada(doc, before):
    definitions = doc["seriesDetail"]
    expected = {k: f"$ {v:,}" for k, v in CANADA.items()}
    expected["K1K"] = "Total Bank of Canada"
    if definitions.keys() != expected.keys():
        raise ValueError("Check Canadian K1 series")
    for code, label in expected.items():
        d = definitions[code]
        if (d["label"] != label or d["description"] != "Notes issued by - Bank of Canada"
                or d["dateFormat"] != "annual"):
            raise ValueError(f"Unexpected Canadian note definition for {code}")
    years = {}
    for item in doc["observations"]:
        # Valet encodes an annual K1 observation with Jan 1. The K1 table
        # defines its reference date as Dec 31 of that same year.
        year = date.fromisoformat(item["d"]).year
        if item["d"] != f"{year}-01-01":
            raise ValueError("Unexpected Valet annual date")
        if year >= before:
            continue
        amounts = {code: natural(item[code]["v"]) for code in expected}
        total = amounts.pop("K1K")
        # Values are in thousands of CAD. Published subtotals differ by up
        # to nine of these units in 1980. Do not replace the published total.
        if abs(sum(amounts.values()) - total) > len(amounts):
            raise ValueError(f"Canadian note totals do not reconcile in {year}")
        unique(years, year, (total, amounts))
    return years


def japan(doc, before):
    if doc["STATUS"] != 200 or doc["PARAMETER"]["DB"] != "MD05" or doc["NEXTPOSITION"] is not None:
        raise ValueError("Expected a complete MD05 response")
    expected = {k: f"Banknotes in Circulation/{v:,} Yen" for k, v in JAPAN.items()}
    expected["MACCV2"] = "Banknotes in Circulation"
    years = {}
    seen = set()
    for series in doc["RESULTSET"]:
        code = series["SERIES_CODE"]
        if (code in seen or code not in expected or series["NAME_OF_TIME_SERIES"] != expected[code]
                or series["FREQUENCY"] != "MONTHLY" or series["UNIT"] != "100 million yen"):
            raise ValueError("Check Japanese banknote series, units and frequency")
        seen.add(code)
        values = series["VALUES"]
        for stamp, amount in zip(values["SURVEY_DATES"], values["VALUES"], strict=True):
            if type(stamp) is not int or not 1 <= stamp % 100 <= 12:
                raise ValueError("Invalid MD05 observation month")
            year, month = divmod(stamp, 100)
            if month != 12 or year >= before:
                continue
            if code == "MACCV201D5" and year < 2000 and amount is None:
                continue  # No 2,000 yen note yet. Never insert a zero.
            if type(amount) is not int or amount < 0:
                raise ValueError(f"Invalid year-end value for {code}")
            unique(years.setdefault(year, {}), code, amount)
    if seen != expected.keys():
        raise ValueError("Incomplete MD05 series")
    for year, amounts in years.items():
        total = amounts.pop("MACCV2", 0)
        wanted = JAPAN.keys() - ({"MACCV201D5"} if year < 2000 else set())
        # The total also covers legacy denominations outside the MD05 breakdown.
        if amounts.keys() != wanted or not 0 <= total - sum(amounts.values()) <= total * 0.01:
            raise ValueError(f"Incomplete Japanese banknote breakdown in {year}")
        years[year] = total, amounts
    return years


def japan_share(code, year, percentage, label, source):
    """Publish only the original chart calculation. Keep MD05 inputs in memory."""
    return row(f"JP-{JAPAN[code]}", label, round(percentage, 2),
               f"Share of Japanese banknote value on December 31, {year} · MD05 {code} / MACCV2.",
               currency="JPY", series=code, source=source)


def collect_source(meta, seed, index, errors):
    before = int(now()[:4])
    editions = {}
    settings = {"CA": (canada, 1978, CANADA, "CAD"),
                "JP": (japan, 1982, JAPAN, "JPY")}
    if sorted(s["key"] for s in meta["sources"]) != sorted(settings):
        raise ValueError("Both central banks are required")
    for spec in meta["sources"]:
        key = spec["key"]
        parser, first, bills, currency = settings[key]
        payload = (seed / f"{key.lower()}.json").read_bytes() if seed else get(spec["url"], limit=1_000_000)
        years = parser(json.loads(payload), before)
        if len(years) < spec["minimum_years"] or sorted(years) != list(range(first, max(years) + 1)):
            raise ValueError(f"Incomplete {currency} banknote history")
        for year, (total, amounts) in years.items():
            rows = editions.setdefault(f"{year}-01", [])
            for code, amount in amounts.items():
                if total <= 0 or amount > total:
                    raise ValueError(f"Check the {currency} banknote total")
                name = f"{key}-{bills[code]}"
                if key == "JP":
                    rows.append(japan_share(code, year, 100 * amount / total, meta["labels"][name], spec["source"]))
                    continue
                scale = 1000  # Valet K1 is reported in thousands of Canadian dollars.
                detail = f"{currency} {amount*scale:,} out of {total*scale:,} in banknotes on December 31, {year}."
                rows.append(row(name, meta["labels"][name], round(100 * amount / total, 9),
                                detail, amount=amount*scale, total=total*scale, currency=currency,
                                series=code, source=spec["source"]))
    # The two banks release at different times. One feed must not lose the
    # most recent year while the other still covers it.
    if any(len(editions.get(p, [])) < ref["count"] for p, ref in index["latest"].items()):
        raise ValueError("Missing previously published banknote data")
    checked = now()
    for p, rows in sorted(editions.items()):
        yield p, rows[0]["source"], rows, checked
