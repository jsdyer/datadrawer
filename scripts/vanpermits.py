"""Check Vancouver's rollup against the individual permits before accepting revisions."""

from collections import Counter
from datetime import date, datetime
import json
import re

from archive import get, read, sha
from drawers import row

CATALOGUE = "https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/issued-building-permits"
SOURCE = CATALOGUE + "/exports/json?select=permitnumber%2Cyearmonth%2Cgeolocalarea%2Cissuedate&limit=-1"
LOG = "permit-log.json"
UNNAMED = "Area unspecified"


def area_name(area):
    if area is None:
        return UNNAMED
    if not isinstance(area, str) or not area or " ".join(area.split()) != area or area in ("city", UNNAMED):
        raise ValueError("Invalid Vancouver local area")
    return area


def verify(records, catalogue, incoming):
    """Require identical month/area membership and counts, including null-area permits."""
    info = catalogue["metas"]["default"]
    if (catalogue["dataset_id"] != "issued-building-permits" or not isinstance(records, list)
            or not records or type(info["records_count"]) is not int or len(records) != info["records_count"]):
        raise ValueError("Vancouver permit export does not match the catalogue count")
    if datetime.fromisoformat(info["data_processed"]).tzinfo is None:
        raise ValueError("Missing Vancouver processing time zone")
    counts = Counter()
    state = {}
    for item in records:
        number, day, area = item["permitnumber"], item["issuedate"], item["geolocalarea"]
        if not isinstance(number, str) or not re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", number):
            raise ValueError("Invalid Vancouver permit number")
        if number in state:
            raise ValueError("Duplicate Vancouver permit number")
        if date.fromisoformat(day).isoformat() != day or day[:7] != item["yearmonth"]:
            raise ValueError("Vancouver permit issue date does not match its month")
        state[number] = (day, area)
        counts[day[:7], area_name(area)] += 1
        counts[day[:7], "city"] += 1
    grouped = {(period, r["id"]): r["value"] for period, _, rows, _ in incoming
               for r in rows if r["value"] is not None}
    if dict(counts) != grouped:
        raise ValueError("Vancouver individual permits disagree with the grouped export")
    return state


def replay(log):
    """Rebuild the previous checked state. An absent ID says nothing about cancellation."""
    if log["version"] != 1 or log["source"] != SOURCE or log["catalogue"] != CATALOGUE:
        raise ValueError("Unexpected Vancouver permit log format or provenance")
    state = {}
    for edition in log["editions"]:
        for number, day, area in edition["changes"]:
            if day is None:
                del state[number]
            else:
                state[number] = (day, area)
        if len(state) != edition["count"]:
            raise ValueError("Vancouver permit log count mismatch")
    return state


def reconcile(folder, index, incoming, pending, seed):
    def download(key, url):
        return (seed / ("src-vanpermits-" + key)).read_bytes() if seed is not None else get(url)

    raw = download("rows", SOURCE)
    catalogue = json.loads(download("meta", CATALOGUE))
    state = verify(json.loads(raw), catalogue, incoming)
    observed = incoming[0][3]
    log = read(folder / LOG, dict(version=1, source=SOURCE, catalogue=CATALOGUE, editions=[]))
    previous = replay(log)
    processed = catalogue["metas"]["default"]["data_processed"]
    if log["editions"]:
        last = log["editions"][-1]
        if (datetime.fromisoformat(processed) < datetime.fromisoformat(last["processed"])
                or datetime.fromisoformat(observed) < datetime.fromisoformat(last["observed"])):
            raise ValueError("Vancouver permit export went backwards in time")
    if previous != state:
        changes = [[key, *state.get(key, (None, None))] for key in sorted(previous.keys() | state.keys())
                   if previous.get(key) != state.get(key)]
        log["editions"].append(dict(observed=observed, processed=processed, count=len(state),
                                    source_sha256=sha(raw), changes=changes))
        pending[LOG] = log

    # Only a verified absence in BOTH exports may become a gap. Keep the generic
    # archive checks for disappearing months, lost IDs and partial series intact.
    files = {}
    for period, _, rows, _ in incoming:
        ref = index["latest"].get(period)
        if not ref:
            continue
        filename = ref["file"]
        if filename not in files:
            files[filename] = {v["period"]: v["rows"] for v in read(folder / filename)}
        present = {r["id"] for r in rows}
        for prior in files[filename][period]:
            if prior["id"] != "city" and prior["id"] not in present:
                rows.append(row(prior["id"], prior["name"], None,
                                "No area row or matching individual permits in the checked City exports."))
