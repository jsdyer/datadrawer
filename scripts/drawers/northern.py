"""Monthly oil volumes and aggregated sales destinations from official public files."""

from calendar import monthrange
import csv
from datetime import date, datetime
from io import BufferedReader, BytesIO, TextIOWrapper
import re
from zipfile import ZipFile

from drawers import DATA, get, now, read, row
from drawers.profiles import natural, unique

BASE = 2016
CODES = {
    "v107757044": ("CAN", "Canada"),
    "v107757192": ("CA-NL", "Newfoundland and Labrador"),
    "v107757488": ("CA-ON", "Ontario"),
    "v107757562": ("CA-MB", "Manitoba"),
    "v107757636": ("CA-SK", "Saskatchewan"),
    "v107757710": ("CA-AB", "Alberta"),
    "v107757784": ("CA-BC", "British Columbia"),
    "v107757858": ("CA-NT", "Northwest Territories"),
}


def canadian_oil(blob):
    result = {code: {} for code, _ in CODES.values()}
    with ZipFile(BytesIO(blob)) as archive:
        if archive.getinfo("25100063.csv").file_size > 50_000_000:
            raise ValueError("Unexpected crude oil table size")
        with TextIOWrapper(archive.open("25100063.csv"), encoding="utf-8-sig", newline="") as stream:
            for item in csv.DictReader(stream):
                if item["VECTOR"] not in CODES:
                    continue
                code, location = CODES[item["VECTOR"]]
                month = item["REF_DATE"]
                if (item["GEO"] != location or item["Supply and disposition"] != "Crude oil production"
                        or item["UOM"] != "Cubic metres" or item["SCALAR_FACTOR"] != "units"
                        or item["SYMBOL"] not in ("", "r", "p")
                        or not re.fullmatch(r"\d{4}-(?:0[1-9]|1[012])", month)):
                    raise ValueError(f"Check Statistics Canada oil definition for {code}")
                if month < f"{BASE}-01":
                    continue
                if item["STATUS"] == "x" and not item["VALUE"]:
                    value = None  # Withheld. Never infer this from national or regional totals.
                elif not item["STATUS"]:
                    value = natural(item["VALUE"])
                else:
                    raise ValueError(f"Check {code} production status for {month}")
                unique(result[code], month, (value, item["SYMBOL"] == "p"))
    return result


def norwegian_oil(blob):
    result = {}
    for item in csv.DictReader(blob.decode("utf-8-sig").splitlines()):
        year, month = natural(item["prfYear"]), natural(item["prfMonth"])
        if year < BASE:
            continue
        amount = item["prfPrdOilNetMillSm3"]
        if not 1 <= month <= 12 or not re.fullmatch(r"\d+\.\d{3}", amount):
            raise ValueError("Check Norwegian saleable oil figures")
        # Millions of standard cubic metres, published to three decimal places.
        unique(result, f"{year}-{month:02}", (int(amount.replace(".", "")) * 1000, False))
    return result


def oil_rows(meta, series, latest, today):
    """Use a day-weighted local baseline. Hold back partial calendar months."""
    if series.keys() != meta["labels"].keys():
        raise ValueError("Unexpected oil series")
    links = {src["key"]: src["source"] for src in meta["sources"]}
    result = {}
    for code, records in series.items():
        months = sorted(k for k in records if k < today.strftime("%Y-%m"))
        if len(months) < 12 or any(k != f"{BASE+i//12}-{1+i%12:02}" for i, k in enumerate(months)):
            raise ValueError(f"Missing month for {code}")
        baseline = [records[k][0] for k in months[:12]]
        if None in baseline or not sum(baseline):
            raise ValueError(f"No complete oil baseline for {code}")
        base = sum(baseline) / (date(BASE+1, 1, 1)-date(BASE, 1, 1)).days
        unit = "Sm³/day" if code == "NOR" else "m³/day"
        source = links["NO" if code == "NOR" else "CA"]
        for k in months:
            volume, preliminary = records[k]
            if volume is None:
                continue
            days = monthrange(int(k[:4]), int(k[-2:]))[1]
            daily = volume / days
            value = round(100 * daily / base, 2)
            detail = f"{daily:,.2f} {unit} over {days} days, {value-100:+.2f}% versus the 2016 daily average."
            if preliminary:
                detail += " Preliminary."
            result.setdefault(k, []).append(row(
                code, meta["labels"][code], value, detail, quantity=round(daily, 2), quantity_unit=unit,
                monthly_volume=volume, days=days, provisional=preliminary, source=source,
            ))
    # A publication can be out of sync with the other. Detect even a partial rollback.
    history = {}
    for month, ref in latest.items():
        path = ref["file"]
        if path not in history:
            history[path] = {e["hash"]: {r["id"] for r in e["rows"]} for e in read(DATA / meta["id"] / path)}
        if history[path][ref["hash"]] - {r["id"] for r in result.get(month, [])}:
            raise ValueError(f"Missing previously reported oil volumes for {month}")
    return result


# Only the sales-by-geography and financial indicator files are used. Neither
# register names nor directory, officer, owner or address files are needed.
MARKETS = {
    "Kanada": "CAN", "Ameerika Ühendriigid": "USA", "Suurbritannia": "GBR",
    "Saksamaa": "DEU", "Soome": "FIN", "Rootsi": "SWE", "Norra": "NOR",
    "Läti": "LVA", "Leedu": "LTU", "Prantsusmaa": "FRA", "Holland": "NLD",
    "Poola": "POL", "Taani": "DNK", "Eesti": "EST",
}
SITE = "https://avaandmed.ariregister.rik.ee"
# These names include a cut-off date and sometimes a Drupal filename suffix.
ARCHIVES = re.compile(
    r'href="(/sites/default/files/(3\.myygitulu_geograafiline|4\.(20\d\d)_aruannete_elemendid)'
    r'_kuni_(\d{8})(?:_\d+)?\.zip)"'
)


def sales_files(page, today):
    years = {}
    cutoffs = set()
    for path, _, year, stamp in ARCHIVES.findall(page.decode("utf-8")):
        cutoff = datetime.strptime(stamp, "%d%m%Y").date()
        cutoffs.add(cutoff)
        unique(years, int(year) if year else 0, SITE + path)
    if len(cutoffs) != 1 or 0 not in years or len(years) < 2:
        raise ValueError("Incomplete or mixed Estonian sales releases")
    cutoff = cutoffs.pop()
    geography = years.pop(0)
    if (cutoff > today or max(years) >= cutoff.year
            or sorted(years) != list(range(min(years), max(years)+1))):
        raise ValueError("Check Estonian financial years")
    return geography, years


def csv_name(archive, limit):
    files = archive.infolist()
    if len(files) != 1 or files[0].file_size > limit or not files[0].filename.endswith(".csv"):
        raise ValueError("Unexpected annual report archive")
    return files[0]


def geography_rows(blob):
    # A report may show the same market more than once. Record its presence
    # only once, and keep unselected destinations in the denominator.
    reports = {}
    with ZipFile(BytesIO(blob)) as archive:
        with TextIOWrapper(archive.open(csv_name(archive, 70_000_000)), encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, delimiter=";")
            if next(reader) != ["report_id", "Riigi nimetus", "Müügitulu geograafiliste piirkondade lõikes"]:
                raise ValueError("Unexpected sales geography columns")
            for rid, location, amount in reader:
                if not re.fullmatch(r"[0-9]+", rid) or not re.fullmatch(r"-?[0-9]+", amount) or not location:
                    raise ValueError("Check sales geography record")
                if int(amount) > 0:
                    markets = reports.setdefault(rid.encode("ascii"), set())
                    if location in MARKETS:
                        markets.add(MARKETS[location])
    return reports


def report_keys(blob):
    # Each report contributes many financial lines. Stream only the first
    # column to obtain a deduplicated set of report keys for this year.
    with ZipFile(BytesIO(blob)) as archive:
        with BufferedReader(archive.open(csv_name(archive, 550_000_000)), 1 << 20) as stream:
            if next(stream).strip().removeprefix(b'\xef\xbb\xbf') != b'"report_id";"tabel";"elemendi_label";"elemendi_nimetus";"vaartus"':
                raise ValueError("Unexpected annual indicator columns")
            keys = set()
            for line in stream:
                key = line.split(b";", 1)[0].strip(b'"')
                if not key.isdigit():
                    raise ValueError("Invalid annual report key")
                keys.add(key)
            return keys


def sales_rows(meta, fetch, today):
    page = meta["sources"][0]["url"]
    geography, files = sales_files(fetch("ee", page), today)
    reports = geography_rows(fetch("est.zip", geography))
    seen = set()
    for year, url in sorted(files.items()):
        keys = report_keys(fetch(f"ee{year % 100:02}.zip", url)).intersection(reports)
        if len(keys) < 10_000 or seen.intersection(keys):
            raise ValueError(f"Check geographic sales coverage in {year}")
        seen.update(keys)
        totals = dict.fromkeys(meta["labels"], 0)
        for key in keys:
            for country in reports[key]:
                totals[country] += 1
        provisional = year == max(files)
        rows = []
        for code, count in totals.items():
            if count < 10:
                raise ValueError(f"Review small or missing destination for {code} {year}")
            detail = f"{count:,} of {len(keys):,} matched annual reports with positive sales by region."
            if provisional:
                detail += " Latest year, provisional."
            rows.append(row(code, meta["labels"][code], round(100 * count / len(keys), 4), detail,
                            count=count, total=len(keys), provisional=provisional))
        yield f"{year}-01", page, rows
    # A handful of sales notes have no matching indicators. Do not fabricate
    # years for them. Stop if that grows beyond 0.1% of eligible reports.
    if not reports or len(reports) - len(seen) > 0.001 * len(reports):
        raise ValueError("Annual indicator files do not cover Estonian sales geography")


def collect_source(meta, seed, index, errors):
    def fetch(name, url):
        return (seed / name).read_bytes() if seed else get(url, limit=55_000_000)

    today = date.today()
    if meta["id"] == "oilpace":
        urls = {src["key"]: src["url"] for src in meta["sources"]}
        data = canadian_oil(fetch("ca.zip", urls["CA"]))
        data["NOR"] = norwegian_oil(fetch("total.csv", urls["NO"]))
        rows = oil_rows(meta, data, index["latest"], today)
        result = [(month, values[0]["source"], values) for month, values in sorted(rows.items())]
    elif meta["id"] == "estsales":
        result = list(sales_rows(meta, fetch, today))
    else:
        raise ValueError("Unknown northern collection")
    checked = now()
    for period, source, values in result:
        yield period, source, values, checked
