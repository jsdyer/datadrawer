"""Published Common Crawl counts only. Keep the inputs to each annual calculation."""
import csv
import io
import re
from collections import defaultdict
from decimal import Decimal
from drawers import row


def count(raw):
    number = Decimal(raw)
    if not number.is_finite() or number < 0 or number != int(number):
        raise ValueError("Expected a non-negative whole count")
    return int(number)


def records(meta, fetch):
    key = meta["id"]
    reader = csv.DictReader(io.StringIO(fetch(key, meta["feed"]).decode("utf-8-sig")))
    by_year = defaultdict(dict)
    for item in reader:
        crawl = item["crawl"]
        if crawl in ("CC-MAIN-2008-2009", "CC-MAIN-2009-2010", "CC-MAIN-2012"):
            continue
        if not re.fullmatch(r"CC-MAIN-20\d\d-\d\d", crawl):
            raise ValueError("Review crawl identifier " + crawl)
        if crawl < meta["start"]:
            continue
        year = crawl[8:12]
        bucket = by_year[year]
        if key == "weblanguages":
            languages = bucket.setdefault(crawl, {})
            code = item["primary_language"]
            if not code or code in languages:
                raise ValueError("Missing or repeated language in " + crawl)
            languages[code] = (count(item["pages"]), Decimal(item["%pages/crawl"]))
        else:
            if crawl in bucket:
                raise ValueError("Repeated crawl " + crawl)
            bucket[crawl] = item

    if not by_year or min(by_year) != meta["start"][8:12]:
        raise ValueError("Missing early crawls")
    for year, batch in sorted(by_year.items()):
        samples = defaultdict(list)
        for crawl, item in sorted(batch.items()):
            if key == "weblanguages":
                denominator = sum(n for n, _ in item.values())
                # Validate the denominator against the publisher's four-decimal
                # shares, including languages that do not get a chart.
                if not denominator or any(
                    abs(Decimal(n * 100) / denominator - pct) > Decimal("0.00005")
                    for n, pct in item.values()
                ):
                    raise ValueError("Incomplete language counts in " + crawl)
                counts = {code: item[code][0] for code in meta["series"]}
            elif key == "webprotocol":
                counts = {s: count(item[s]) for s in ("http", "https")}
                denominator = sum(counts.values())
            elif key == "webfetch":
                denominator = count(item["fetch total"])
                counts = {s: count(item["fetch " + s]) for s in meta["series"] if s != "other"}
                # Some releases have more outcomes than the named categories cover.
                counts["other"] = denominator - sum(counts.values())
            elif key == "websize":
                denominator = 1
                counts = {s: count(item[s]) for s in meta["series"]}
            else:
                raise ValueError("Unknown Common Crawl table")
            if denominator <= 0 or any(n < 0 or (key != "websize" and n > denominator)
                                       for n in counts.values()):
                raise ValueError("Invalid Common Crawl totals in " + crawl)
            for code, n in counts.items():
                samples[code].append([crawl, n, denominator])
        for code, values in samples.items():
            n = sum(x[1] for x in values)
            total = sum(x[2] for x in values)
            share = key != "websize"
            detail = (f"{n:,} of {total:,}" if share else f"{n:,} across {total} crawls")
            detail += f" · {len(values)} releases from {values[0][0]} to {values[-1][0]}"
            yield year, row("unknown" if code == "<unknown>" else code, meta["series"][code],
                            (100 if share else 1) * n / total, detail, profile=values)
