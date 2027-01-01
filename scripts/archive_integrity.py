"""Check each drawer against its own saved editions before replacing a release."""

from collections import Counter
from datetime import datetime
import hashlib
import math
from pathlib import Path
import re
from urllib.parse import urlsplit

from archive import dump, read, save, sha
from municipal_csv import previous_download


PERIOD = re.compile(r"[0-9]{4}-[0-9]{2}(?:-[0-9]{2}(?:T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)?)?")
BUCKET = re.compile(r"(?:[0-9]{4}(?:-[0-9]{2}|s)?)\.json")


def historical(meta):
    return meta.get("adapter") in ("historical", "profiles", "experiments") or meta.get("complete_history")


def bucket_for(meta, period):
    if not isinstance(period, str) or not PERIOD.fullmatch(period):
        raise ValueError("Invalid archive period")
    # A matching string like 2025-02-29 need not be a real calendar date.
    day = datetime.fromisoformat(period + "-01" if len(period) == 7 else period)
    cadence = meta.get("period")
    if ((cadence == "day" and len(period) != 10)
            or (cadence == "year" and meta.get("adapter") == "historical" and day.month != 1)
            or (cadence in ("year", "month", "quarter") and len(period) != 7)
            or (cadence == "quarter" and day.month not in (1, 4, 7, 10))):
        raise ValueError(f"{period} has the wrong period format for {cadence}")
    if historical(meta):
        return (period[:7] if cadence == "day" else period[:3] + "0s") + ".json"
    return (period[:7] if "T" in period else period[:4]) + ".json"


def check_spacing(meta, periods):
    # "month" alone is a label, not a promise that every month was published.
    # Require continuity only where the drawer specifies its reporting interval.
    step = meta.get("interval_months")
    if step is None:
        return
    if type(step) is not int or step <= 0:
        raise ValueError("Invalid reporting interval")
    dates = sorted(periods)
    for left, right in zip(dates, dates[1:]):
        distance = (int(right[:4]) - int(left[:4])) * 12 + int(right[5:7]) - int(left[5:7])
        if distance != step:
            raise ValueError(f"Unexpected reporting interval between {left} and {right}")


def valid_source(source):
    url = urlsplit(source) if isinstance(source, str) else None
    if not url or url.scheme != "https" or not url.hostname or url.username is not None:
        raise ValueError("Expected a public HTTPS source URL")


def validate(rows, signed=False):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Empty edition or invalid row list")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or not all(
            isinstance(row.get(field), str) and row[field].strip() for field in ("id", "name")
        ):
            raise ValueError("Missing identifier or display name")
        if row["id"] in seen:
            raise ValueError("Duplicate row identifier")
        seen.add(row["id"])
        if "value" not in row:
            raise ValueError("Missing value field")
        value = row["value"]
        if value is not None and (
            type(value) not in (float, int) or not math.isfinite(value) or (not signed and value < 0)
        ):
            raise ValueError("Invalid value")


def check_edition(meta, period, source, rows, observed):
    bucket = bucket_for(meta, period)
    valid_source(source)
    if not isinstance(observed, str) or datetime.fromisoformat(observed).tzinfo is None:
        raise ValueError(f"{period} has no zoned observation time")
    validate(rows, meta.get("signed", False))
    if meta.get("id") == "banknotes":
        from drawers.bojcompare import JAPAN, japan_share
        # Check archived revisions as well as new captures before publication.
        source_jp = next(s["source"] for s in meta["sources"] if s["key"] == "JP")
        for item in rows:
            key = item["id"]
            if key.startswith("JP-"):
                code, share = item.get("series"), item["value"]
                if (code not in JAPAN or share is None or share > 100
                        or item != japan_share(code, period[:4], share, meta["labels"][key], source_jp)):
                    raise ValueError("Japanese banknotes must contain only calculated shares and source references")
    return bucket


def check_feed(meta, source):
    # Historical readers record the configured feed for every period. Other
    # adapters can have distinct release files, even on different domains.
    if meta.get("adapter") == "historical" and meta.get("feed"):
        feed = meta["feed"]
        if source not in (feed, meta.get("url"), previous_download(feed)):
            raise ValueError("Edition source does not match the configured feed")


def check_replacement(before, after, period):
    """Detect lost series, shifted identities and unit changes in a revised period."""
    old = {r["id"]: r for r in before}
    new = {r["id"]: r for r in after}
    if old.keys() - new.keys():
        raise ValueError(f"Previously published row missing in {period}")
    # A renamed series, or multiple series sharing a label, is not an ID swap.
    labels = Counter(row["name"] for row in before)
    latest = Counter(row["name"] for row in after)
    owners = {r["name"]: r["id"] for r in before}
    for rid, previous in old.items():
        row = new[rid]
        label = row["name"]
        if labels[label] == latest[label] == 1 and owners[label] != rid:
            raise ValueError(f"Unique series label moved between identifiers in {period}")
        if previous.get("unit") and previous["unit"] != row.get("unit"):
            raise ValueError(f"Series unit changed or disappeared in {period}")
    # A provider may legitimately suppress a figure. Preserve the new gap
    # and count transitions by date and ID, including zero becoming absent.
    return sum(r["value"] is not None and new[i]["value"] is None for i, r in old.items())


def check_batch(folder, index, meta, incoming):
    """Exhaust and check all candidate periods before writing even the first one."""
    periods, files, feeds = set(), {}, set()
    newly_blank = 0
    history = historical(meta)
    for period, source, rows, observed, *rest in incoming:
        if len(rest) > 1 or (rest and not isinstance(rest[0], str)):
            raise ValueError("Invalid source revision token")
        if period in periods:
            raise ValueError(f"Duplicate incoming period {period}")
        periods.add(period)
        bucket = check_edition(meta, period, source, rows, observed)
        check_feed(meta, source)
        feeds.add(source)
        ref = index["latest"].get(period)
        if not ref or not history or meta.get("id") == "petlicences":
            # Membership in a published ranking can change between downloads.
            continue
        if ref["file"] != bucket:
            raise ValueError(f"Stored bucket does not match {period}")
        if bucket not in files:
            files[bucket] = {x["period"]: x for x in read(folder / bucket)}
        prior = files[bucket].get(period)
        if not prior or prior["hash"] != ref["hash"]:
            raise ValueError(f"Stored edition is missing for {period}")
        if datetime.fromisoformat(observed) < datetime.fromisoformat(prior["observed"]):
            raise ValueError(f"Observation time moved backwards in {period}")
        newly_blank += check_replacement(prior["rows"], rows, period)
    check_spacing(meta, periods.union(index["latest"]))
    if meta.get("adapter") == "historical" and len(feeds) > 1:
        raise ValueError("Mixed feeds in one historical download")
    if not history:
        return 0
    if not periods or (meta.get("complete_history") and len(periods) < meta["minimum_periods"]):
        raise ValueError("Incomplete history")
    required = set(index["latest"])
    if meta.get("rolling_history"):
        required = {t for t in required if t >= min(periods)}
    if not meta.get("exhibit") and required - periods:
        raise ValueError("A previously published period is missing. Check source coverage.")
    return newly_blank


def check_drawer(folder, meta, index, summary):
    key = folder.name
    if not (meta.get("id") == summary.get("id") == key):
        raise ValueError("Folder, metadata and status identify different collections")
    latest = index["latest"]
    expected = {field: index.get(field) for field in
                ("checked", "attempted", "checked_run", "checked_method", "checked_access", "errors", "newly_blank")}
    expected.update(first=min(latest, default=""), last=max(latest, default=""), periods=len(latest),
                    rows=sum(ref["count"] for ref in latest.values()))
    if not latest and not index.get("errors"):
        raise ValueError("No archived periods or reported failure")
    for field, value in expected.items():
        if value != summary.get(field):
            raise ValueError(f"Status {field} disagrees with the archive index")

    for field in ("checked", "attempted"):
        if index.get(field) and datetime.fromisoformat(index[field]).tzinfo is None:
            raise ValueError(f"Missing timezone in {field}")
    grouped = {}
    for period, ref in latest.items():
        bucket = bucket_for(meta, period)
        if ref["file"] != bucket or type(ref["count"]) is not int:
            raise ValueError(f"Wrong bucket or invalid row count for {period}")
        grouped.setdefault(bucket, {})[period] = ref
    check_spacing(meta, latest)
    saved = {p.name for p in folder.glob("*.json") if BUCKET.fullmatch(p.name)}
    if saved != grouped.keys():
        raise ValueError("Missing or unindexed archive bucket")

    # Versioned checksum binds the collection, bucket names and full ordered
    # editions (including dates and previous versions omitted by the row hash).
    seal = hashlib.sha256(dump(["Data Drawer archive 1", key]).encode())
    editions = archived_rows = 0
    for bucket, refs in sorted(grouped.items()):
        path = folder / bucket
        records = read(path)
        if not isinstance(records, list) or not records:
            raise ValueError(f"Missing or empty bucket {bucket}")
        seal.update(dump([bucket, sha(path.read_bytes())]).encode())
        current = {}
        for entry in records:
            period = entry["period"]
            rows, source = entry["rows"], entry["source"]
            if period not in refs:
                raise ValueError(f"Orphan or displaced edition {period} in {bucket}")
            check_edition(meta, period, source, rows, entry["observed"])
            if sha(dump([rows, source])) != entry["hash"]:
                raise ValueError(f"Stored data or source hash mismatch in {period}")
            if period in current:
                prior = current[period]
                if prior["hash"] == entry["hash"]:
                    raise ValueError(f"Repeated unchanged edition in {period}")
                if datetime.fromisoformat(entry["observed"]) < datetime.fromisoformat(prior["observed"]):
                    raise ValueError(f"Stored revisions out of order in {period}")
            current[period] = entry
            editions += 1
            archived_rows += len(rows)
        if current.keys() != refs.keys():
            raise ValueError(f"Indexed period missing in {bucket}")
        for period, ref in refs.items():
            entry = current[period]
            # A publisher can advance the revision token without changing any
            # records. Only the final stored content and its count must match.
            if entry["hash"] != ref["hash"] or len(entry["rows"]) != ref["count"]:
                raise ValueError(f"Latest edition hash or row count mismatch in {period}")
            check_feed(meta, entry["source"])
    if key == "vanpermits":
        from vanpermits import LOG
        # Legacy aggregate-only editions retain their original seal until the first baseline.
        if (folder / LOG).exists():
            seal.update(dump([LOG, sha((folder / LOG).read_bytes())]).encode())
    digest = seal.hexdigest()
    if "archive_sha256" in summary and summary["archive_sha256"] != digest:
        raise ValueError("Archive checksum mismatch. Review changed or missing history.")
    return digest, dict(buckets=len(grouped), periods=len(latest), rows=expected["rows"],
                        editions=editions, archived_rows=archived_rows)


def audit_archive(data_root, *, seal=False, status=None):
    """Read-only by default. Record missing checksums only after every check passes."""
    data_root = Path(data_root)
    on_disk = status is None
    if on_disk:
        status = read(data_root / "status.json")
    drawers = status["drawers"]
    folders = {p.parent.name for p in data_root.glob("*/about.json")}
    indexed = {p.parent.name for p in data_root.glob("*/index.json")}
    if not drawers or set(drawers) != indexed or not indexed <= folders or (on_disk and indexed != folders):
        raise ValueError("Collection folders disagree with status.json")
    totals = Counter(collections=len(drawers))
    digests = {}
    for key, summary in drawers.items():
        folder = data_root / key
        try:
            digests[key], counts = check_drawer(folder, read(folder / "about.json"),
                                                read(folder / "index.json"), summary)
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            raise ValueError(f"{key} archive: {exc}") from exc
        totals.update(counts)
    if seal:
        for key, digest in digests.items():
            drawers[key]["archive_sha256"] = digest
        if on_disk:
            save(data_root / "status.json", status)
    return dict(totals)
