"""Monthly policy rates via the BIS, kept separate from daily shared-date rates."""

import calendar
import csv
from datetime import date
from io import BytesIO, StringIO, TextIOWrapper
from urllib.error import HTTPError
from zipfile import ZipFile
import re

from drawers import DATA, get, now, read, row


# The selected window begins after the transition to the Brazilian Selic target.
# Argentina's policy instrument changed repeatedly. The linked BIS series
# documents the breaks and the discontinuation in July 2025.
AREAS = {
    "ZA": ("ZAF", "South African Reserve Bank", "Official repo rate"),
    "CA": ("CAN", "Bank of Canada", "Overnight target"),
    "BR": ("BRA", "Central Bank of Brazil", "Selic target"),
    "PE": ("PER", "Central Reserve Bank of Peru", "Monetary policy rate"),
    "MA": ("MAR", "Bank Al-Maghrib", "Seven-day advance rate"),
    "AR": ("ARG", "Central Bank of Argentina", "Policy rate series with changes of instrument"),
    "CN": ("CHN", "People's Bank of China", "Policy rate"),
    "JP": ("JPN", "Bank of Japan", "Policy rate"),
    "RU": ("RUS", "Bank of Russia", "Policy rate"),
    "TR": ("TUR", "Central Bank of the Republic of Turkey", "Policy rate"),
    "TH": ("THA", "Bank of Thailand", "Policy rate"),
    "PH": ("PHL", "Bangko Sentral ng Pilipinas", "Policy rate"),
    "ID": ("IDN", "Bank Indonesia", "Policy rate"),
    "DK": ("DNK", "Danmarks Nationalbank", "Policy rate"),
    "MY": ("MYS", "Bank Negara Malaysia", "Policy rate"),
    "XM": ("EUR", "European Central Bank", "Policy rate"),
    "PL": ("POL", "National Bank of Poland", "Policy rate"),
}


BULK = "https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip"


def bulk_records(payload):
    """Read the BIS labelled flat file one row at a time, including the ZIP CRC."""
    with ZipFile(BytesIO(payload)) as package:
        entries = package.infolist()
        if (len(entries) != 1 or entries[0].filename != "WS_CBPOL_csv_flat.csv"
                or not 0 < entries[0].file_size <= 650_000_000):
            raise ValueError("Unexpected BIS bulk package")
        with package.open(entries[0]) as source, TextIOWrapper(source, encoding="utf-8-sig", newline="") as stream:
            rows = csv.reader(stream, strict=True)
            fields = [field.partition(":")[0] for field in next(rows)]
            if len(fields) != len(set(fields)) or not {
                "STRUCTURE", "STRUCTURE_ID", "ACTION", "FREQ", "REF_AREA",
                "TIME_PERIOD", "OBS_VALUE", "UNIT_MEASURE", "UNIT_MULT",
                "SOURCE_REF", "TITLE", "OBS_STATUS", "OBS_CONF"
            }.issubset(fields):
                raise ValueError("Unexpected BIS bulk columns")
            freq, country = fields.index("FREQ"), fields.index("REF_AREA")
            for values in rows:
                if len(values) != len(fields):
                    raise ValueError("Malformed BIS bulk row")
                if not values[freq].startswith("M:") or values[country].partition(":")[0] not in AREAS:
                    continue
                item = dict(zip(fields, values))
                if (item["STRUCTURE"] != "dataflow" or item["ACTION"] != "I" or
                        item["STRUCTURE_ID"] != "BIS:WS_CBPOL(1.0): Central bank policy rates"):
                    raise ValueError("Wrong BIS bulk series")
                if not re.fullmatch(r"\d{4}-\d{2}", item["TIME_PERIOD"]):
                    raise ValueError("Unexpected BIS month")
                if item["TIME_PERIOD"] < "2000-01":
                    continue
                item["DATAFLOW"] = "BIS:WS_CBPOL(1.0)"
                for field in ("FREQ", "REF_AREA", "UNIT_MEASURE", "UNIT_MULT", "OBS_STATUS", "OBS_CONF"):
                    item[field] = item[field].partition(":")[0]
                yield item


def read_rates(payload, today, labels, *, bulk=False):
    """Validate the SDMX identity, annual percentage units and release status."""
    observations = {}
    records = bulk_records(payload) if bulk else csv.DictReader(StringIO(payload.decode("utf-8-sig")))
    for record in records:
        area = record["REF_AREA"]
        if (record["DATAFLOW"] != "BIS:WS_CBPOL(1.0)" or record["FREQ"] != "M"
                or record["UNIT_MEASURE"] != "368" or record["UNIT_MULT"] != "0"
                or area not in AREAS or record["OBS_CONF"] != "F"):
            raise ValueError("Unexpected BIS policy rate series or units")
        code, bank, instrument = AREAS[area]
        title = f"Central bank policy rates - {labels[code]} - Monthly - End of period"
        if record["TITLE"].strip() != title or not record["SOURCE_REF"].startswith(bank):
            raise ValueError("Unexpected BIS rate title or source")
        month = record["TIME_PERIOD"]
        stamp = date.fromisoformat(month + "-01")
        if month != stamp.isoformat()[:7] or month < "2000-01":
            raise ValueError("Unexpected BIS month")
        end = stamp.replace(day=calendar.monthrange(stamp.year, stamp.month)[1])
        if end >= today:
            continue  # the local month may still be in progress
        place = observations.setdefault(month, {})
        if code in place:
            raise ValueError("Duplicate BIS rate")
        raw = record["OBS_VALUE"]
        if record["OBS_STATUS"] == "M" and raw in ("", "NaN"):
            place[code] = None  # explicit missing value, never interpolate
            continue
        if record["OBS_STATUS"] != "A" or not re.fullmatch(r"-?\d+(?:\.\d+)?", raw):
            raise ValueError("Invalid or unverified BIS rate")
        url = "https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/M." + area
        place[code] = row(code, labels[code], float(raw),
                          f"{end} · {instrument} · {bank} via BIS (M.{area})",
                          as_of=end.isoformat(), source=url)
    return {m: {k: v for k, v in entry.items() if v is not None}
            for m, entry in observations.items()}


def check_coverage(observations, base, latest):
    # A complete Canadian timeline can conceal a short response for other
    # countries. Check each source independently, including the previously
    # archived editions. Morocco and Peru sometimes report later than Canada.
    bounds = {"ZAF": ("2000-01", "2025-12"), "CAN": ("2000-01", "2025-12"),
              "BRA": ("2000-01", "2025-12"), "MAR": ("2001-01", "2025-12"),
              "PER": ("2003-09", "2025-12"), "ARG": ("2000-01", "2025-06")}
    bounds.update({
              "CHN": ("2000-01", "2025-12"),
              "JPN": ("2000-08", "2025-12"),
              "RUS": ("2000-01", "2025-12"),
              "TUR": ("2002-02", "2025-12"),
              "THA": ("2000-05", "2025-12"),
              "PHL": ("2000-01", "2025-12"),
              "IDN": ("2005-07", "2025-12"),
              "DNK": ("2000-01", "2025-12"),
              "MYS": ("2000-01", "2025-12"),
              "EUR": ("2000-01", "2025-12"),
              "POL": ("2000-01", "2025-12"),
    })
    # The monthly series has two breaks for Japan. Never interpret these as zero.
    gaps = {("ARG", "2001-11", "2002-01"), ("JPN", "2001-03", "2006-03"),
            ("JPN", "2013-04", "2016-09")}
    for code, (start, minimum_end) in bounds.items():
        months = sorted(m for m, place in observations.items() if code in place)
        if not months or months[0] != start or months[-1] < minimum_end:
            raise ValueError(f"Short BIS history for {code}")
        numbers = [12 * int(m[:4]) + int(m[5:]) for m in months]
        for i in range(1, len(numbers)):
            if numbers[i] - numbers[i-1] != 1 and (code, months[i-1], months[i]) not in gaps:
                raise ValueError(f"Unexpected gap for {code} before {months[i]}")
    files = {}
    for month, ref in latest.items():
        name = ref["file"]
        if name not in files:
            files[name] = {v["hash"]: v["rows"] for v in read(base / name)}
        previous = {r["id"] for r in files[name][ref["hash"]]}
        if previous - observations.get(month, {}).keys():
            raise ValueError(f"Previously reported BIS rate missing for {month}")


def collect_source(meta, seed, index, errors):
    request = meta["request"]
    bulk = False
    try:
        payload = ((seed / "WS_CBPOL.csv").read_bytes() if seed else
                   get(request["url"], accept=request["headers"]["Accept"]))
    except HTTPError as error:
        if seed or error.code not in (500, 502, 503, 504):
            raise
        print(f"BIS SDMX HTTP {error.code}. Checking the official WS_CBPOL bulk release.")
        payload = get(BULK, limit=12_000_000)
        bulk = True
    captured = now()
    rates = read_rates(payload, date.fromisoformat(captured[:10]), meta["labels"], bulk=bulk)
    check_coverage(rates, DATA / meta["id"], index.get("latest", {}))
    index["download_url"] = BULK if bulk else request["url"]
    for month, by_code in sorted(rates.items()):
        rows = [by_code[k] for k in meta["labels"] if k in by_code]
        yield month, meta["url"], rows, captured
