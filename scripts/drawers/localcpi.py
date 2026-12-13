"""Geographic and component CPI rates, calculated from the StatsCan full table."""
import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO, TextIOWrapper
from zipfile import ZipFile
from drawers import get, now, row


def read_table(raw, vectors):
    """Use exact vectors and verify their geography, measure and index base."""
    records = {v: {} for v in vectors}
    with ZipFile(BytesIO(raw)) as z:
        table = z.getinfo("18100004.csv")
        if table.file_size > 600_000_000:
            raise ValueError("Unexpected CPI file size")
        with z.open(table) as src:
            rows = csv.reader(TextIOWrapper(src, encoding="utf-8-sig", newline=""))
            fields = next(rows)
            if fields[:12] != ["REF_DATE", "GEO", "DGUID", "Products and product groups",
                               "UOM", "UOM_ID", "SCALAR_FACTOR", "SCALAR_ID", "VECTOR",
                               "COORDINATE", "VALUE", "STATUS"]:
                raise ValueError("CPI schema changed")
            for r in rows:
                v, month = r[8], r[0]
                if v not in vectors or month < vectors[v]["first"]:
                    continue
                spec = vectors[v]
                if (r[1] != spec["geo"] or r[3] != spec["product"] or r[4] != "2002=100"
                        or r[6] != "units" or r[11] or month in records[v]):
                    raise ValueError("Unexpected CPI scope, status or duplicate for " + v)
                n = Decimal(r[10])
                if not n.is_finite() or n <= 0:
                    raise ValueError("Invalid CPI index for " + v)
                records[v][month] = n
    return records


def rates(meta, series):
    batches = defaultdict(list)
    latest = set()
    for vector, indexed in series.items():
        spec = meta["vectors"][vector]
        key = spec["id"]
        dates = sorted(indexed)
        if len(dates) < 13 or dates[0] != spec["first"]:
            raise ValueError("Truncated CPI history for " + vector)
        latest.add(dates[-1])
        previous = None
        for i, t in enumerate(dates):
            d = date.fromisoformat(t + "-01")
            number = 12*d.year + d.month
            if previous is not None and previous + 1 != number:
                raise ValueError("CPI gap for " + vector)
            previous = number
            if i < 12:
                continue
            old, new = indexed[dates[i-12]], indexed[t]
            change = (100*(new-old)/old).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
            batches[t].append(row(key, meta["labels"][key], float(change) or 0.0,
                                  f"{vector} · {old} in {dates[i-12]} to {new} in {t} (2002=100)",
                                  prior=float(old), current=float(new), vector=vector))
    if len(latest) != 1 or {x["id"] for x in batches[max(batches)]} != set(meta["labels"]):
        raise ValueError("Canadian CPI areas and categories are out of sync")
    return batches


def collect_source(meta, seed, index, errors):
    raw = (seed / "cpi.zip").read_bytes() if seed else get(meta["feed"])
    batches = rates(meta, read_table(raw, meta["vectors"]))
    observed = now()
    for t, items in sorted(batches.items()):
        yield t, meta["url"], items, observed
