"""Two independently rounded ECCC tables for each National Inventory Report."""
import csv
import io
import re
from decimal import Decimal
from drawers import get, now, row

BASE = "https://www.canada.ca/content/dam/eccc/documents/csv/cesindicators/ghg-emissions/"
SECTORS = {"oil": "Oil and gas", "transport": "Transport", "buildings": "Buildings",
           "electricity": "Electricity", "industry": "Heavy industry",
           "agriculture": "Agriculture", "waste": "Waste and others"}
TOTAL = {"canada": "Total greenhouse gas emissions"}


def urls(year):
    return {k: f"{BASE}{year}/ghg-emissions-{k}-en.csv" for k in ("national", "sector")}


def edition(html):
    found = re.findall(r"/cesindicators/ghg-emissions/(\d{4})/ghg-emissions-(national|sector)-en\.csv", html)
    if {k for _, k in found} != {"sector", "national"} or len({v for v, _ in found}) != 1:
        raise ValueError("Cannot identify a matching pair of ECCC inventory files")
    return int(found[0][0])


def table(data, year, fields):
    rows = list(csv.reader(io.StringIO(data.decode("cp1252")), strict=True))
    heading = "Greenhouse gas emissions" + (" by economic sector" if fields == SECTORS else "")
    columns = ["Year", *(v + " (megatonnes of carbon dioxide equivalent)" for v in fields.values())]
    if (len(rows) < 4 or rows[0][0] != f"{heading}, Canada, 1990 to {year-2}" or rows[2] != columns
            or not any(r and f"Canada ({year}) National Inventory Report" in r[0] for r in rows)):
        raise ValueError("Unrecognized ECCC table, unit or report year")
    result = {}
    for r in rows[3:]:
        if not r or not any(r) or r[0].startswith(("Note:", "Source:", "Available on ")):
            continue
        if (len(r) != len(columns) or r[0] != str(1990 + len(result))
                or not all(re.fullmatch(r"\d+(?:\.\d)?", v) for v in r[1:])):
            raise ValueError("Missing, duplicate or malformed ECCC observation")
        result[int(r[0])] = dict(zip(fields, map(Decimal, r[1:])))
    if set(result) != set(range(1990, year-1)):
        raise ValueError("Incomplete ECCC inventory")
    return result


def collect_source(meta, seed, index, errors):
    year = int(seed.name) if seed else edition(get(meta["url"]).decode("utf-8"))
    if year < (2022 if seed else 2026) or any(int(r["revision"]) > year for r in index["latest"].values()):
        raise ValueError("ECCC inventory moved backwards")
    sources = urls(year)
    data = {k: (seed / url.split("/")[-1]).read_bytes() if seed else get(url)
            for k, url in sources.items()}
    national = table(data["national"], year, TOTAL)
    sectors = table(data["sector"], year, SECTORS)
    captured = now()
    for t in national:
        # 7 x 0.05 Mt for sectors plus 0.5 Mt for the published Canada total.
        if abs(sum(sectors[t].values()) - national[t]["canada"]) > Decimal("0.85"):
            raise ValueError(f"Sector sum outside rounding bounds in {t}")
        values = {**national[t], **sectors[t]}
        rows = [row(k, label, float(values[k]), f"{year} inventory · {sources['national' if k == 'canada' else 'sector']}")
                for k, label in {**TOTAL, **SECTORS}.items()]
        yield f"{t}-01", sources["sector"], rows, captured, str(year)
