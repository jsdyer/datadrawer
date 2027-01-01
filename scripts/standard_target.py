"""Keep the published denominator, result and target for one federal standard."""
import csv
from datetime import datetime
import io
import math
import re

from archive import dump, read, sha


LOG = "target-log.json"
DATASET = "https://open.canada.ca/data/dataset/3ac0d080-6149-499a-8b06-7ce5f00ec56c/resource/"
SOURCE = DATASET + "8736cd7e-9bf9-4a45-9eee-a6cb3c43c07e/download/service-std.csv"
KEY = {"owner_org": "cnsc-ccsn", "service_id": "918", "service_standard_id": "766"}
FIELDS = {"fiscal_yr", "target", "performance", "volume_meeting_target", "total_volume",
          "target_met", "channel", "service_standard_en", "service_name_en", *KEY}
BASELINE = "2594173a43fdf44a2869c89a10998b91155871d5675cde2597e31a3c3b192001"


def validate_year(year, item):
    if not re.fullmatch(r"20\d\d-20\d\d", year) or int(year[:4]) + 1 != int(year[5:]):
        raise ValueError("Invalid standard fiscal year")
    for field in ("target", "actual"):
        n = item[field]
        if n is not None and (type(n) not in (int, float) or not math.isfinite(n) or not 0 <= n <= 1):
            raise ValueError("Invalid standard fraction")
    for field in ("count", "total"):
        n = item[field]
        if n is not None and (type(n) is not int or n < 0):
            raise ValueError("Invalid standard count")
    if item["met"] not in ("Y", "N", "NA", ""):
        raise ValueError("Unexpected standard assessment")
    if any(not isinstance(item[k], str) or len(item[k]) > 3000 for k in ("channel", "name", "wording")):
        raise ValueError("Invalid standard text")


def extract(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    header = reader.fieldnames or []
    if len(header) != len(set(header)) or not FIELDS.issubset(header):
        raise ValueError("Review changed federal service standard columns")
    rows = {}
    has_data = False
    for r in reader:
        has_data = True
        if any(r.get(k) != v for k, v in KEY.items()):
            continue
        year = r["fiscal_yr"]
        if year in rows or None in r or None in r.values():
            raise ValueError("Duplicate or incomplete standard 766 row")
        # Keep the source's flag independently of the measured fraction and target.
        rows[year] = dict(name=r["service_name_en"], wording=r["service_standard_en"],
                          channel=r["channel"], met=r["target_met"].strip())
        for key, field, convert in (("target", "target", float), ("actual", "performance", float),
                                    ("count", "volume_meeting_target", int), ("total", "total_volume", int)):
            value = r[field].strip()
            rows[year][key] = convert(value) if value else None
        validate_year(year, rows[year])
    if not has_data:
        raise ValueError("Empty federal service standard export")
    return rows


def validate(log):
    editions = log["editions"]
    if (log["version"] != 1 or log["identity"] != KEY
            or sha(dump(editions[:2])) != BASELINE or sha(dump(editions)) != log["sha256"]):
        raise ValueError("Unexpected or damaged standard 766 history")
    previous = None
    for edition in editions:
        stamp = datetime.fromisoformat(edition["observed"])
        if stamp.tzinfo is None or previous and stamp < previous:
            raise ValueError("Missing time zone or out-of-order standard edition")
        if (not re.fullmatch(re.escape(DATASET) + r"[a-f0-9-]+/download/service-std\.csv", edition["source"])
                or not re.fullmatch("[0-9a-f]{64}", edition["source_sha256"])):
            raise ValueError("Invalid standard source")
        for year, item in edition["rows"].items():
            validate_year(year, item)
        previous = stamp


def reconcile(folder, targets, pending):
    """Stage the sidecar with the same successful download as the aggregate."""
    sources = [(url, raw, t) for url, raw, t in targets if url.endswith("/service-std.csv")]
    if not sources or not (folder / LOG).exists():
        return  # Older, aggregate-only fixtures and the legacy 2018–23 export.
    if len(sources) != 1:
        raise ValueError("Ambiguous federal standard export")
    source, raw, observed = sources[0]
    log = read(folder / LOG)
    validate(log)
    editions = log["editions"]
    rows = extract(raw)
    if rows != editions[-1]["rows"]:
        editions.append(dict(observed=observed, source=source, source_sha256=sha(raw), rows=rows))
        log["sha256"] = sha(dump(editions))
        validate(log)
        pending[LOG] = log


def changes(log):
    """Detect changed targets even with identical performance and unchanged aggregate."""
    validate(log)
    last = log["editions"][0]
    seen = set(last["rows"])
    for n, edition in enumerate(log["editions"][1:], 1):
        a, b = last["rows"], edition["rows"]
        hits = []
        for year in sorted(a.keys() | b.keys()):
            x, y = a.get(year, {}), b.get(year, {})
            tags = []
            if not y:
                tags.append("standard_missing")
            elif not x:
                if year in seen:
                    tags.append("standard_back")
            else:
                if x["target"] != y["target"]:
                    tags.append("standard_target")
                if x["met"] != y["met"]:
                    tags.append("standard_met")
                if any(x[k] != y[k] for k in ("name", "wording", "channel")):
                    tags.append("standard_wording")
            if tags:
                hits.append(dict(id=year, name=f"CNSC · licence acknowledgement · {year}",
                                 flags=tags, unit="%",
                                 x=None if x.get("target") is None else round(x["target"] * 100, 10),
                                 y=None if y.get("target") is None else round(y["target"] * 100, 10),
                                 old_met=x.get("met"), met=y.get("met"), old_count=x.get("count"),
                                 count=y.get("count"), old_total=x.get("total"), total=y.get("total")))
        if hits:
            yield dict(drawer="standards", period="targets", file=LOG, earlier=n-1, later=n,
                       observed=last["observed"], saved=edition["observed"], hits=hits,
                       before=last["source_sha256"], after=edition["source_sha256"],
                       prior_source=last.get("inventory", last["source"]), source=edition["source"])
        seen.update(b)
        last = edition
