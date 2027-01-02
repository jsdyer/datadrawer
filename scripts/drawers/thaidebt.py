"""Bank of Thailand household leverage, EC_FS_001_S2 rows 28 and 29."""
from datetime import date, datetime, timezone
from decimal import Decimal
import json
import re
from urllib.parse import urlencode

from archive import now, read
from drawers import row
from provider_access import fetch


# Only these two percentages share a numerator. Never treat one as the other.
CODES = {"gdp": "ECFSHH00ADDTQ000053", "income": "ECFSHH00ADDTQ000054"}
ERRORS = {
    "missing": "Bank of Thailand Statistics credential missing.",
    "rejected": "Bank of Thailand declined Statistics access. Check the subscription.",
    "quota": "Bank of Thailand Statistics request limit reached.",
    "upstream": "Bank of Thailand Statistics service unavailable.",
    "invalid": "Bank of Thailand Statistics returned incomplete or unexpected series.",
}
# https://www.bot.or.th/en/maintenance-notice.html (Bangkok is UTC+7).
PAUSE_START = "2026-12-31T03:00:00Z"
PAUSE_END = "2027-01-04T01:00:00Z"


def diagnostics(index):
    """A reviewed table is useful evidence, but never a successful API check."""
    last = index.get("checked") if index.get("checked_access") == "Repository credential" else None
    if index.get("errors"):
        status = next((code for code, message in ERRORS.items() if message in index["errors"]), "invalid")
    else:
        status = "ok" if last else "pending"
    return dict(key="BOT_STATS_TOKEN", status=status,
                checkedAt=index["attempted"] if status != "pending" else None, lastSuccessAt=last)


def planned_pause(index):
    return (PAUSE_START <= index["attempted"] < PAUSE_END and index["latest"]
            and diagnostics(index)["status"] == "upstream")


def period_key(period):
    match = re.fullmatch(r"(20\d\d)-Q([1-4])", period)
    if not match:
        raise ValueError("Invalid quarter")
    return f"{match[1]}-{3 * int(match[2])-2:02d}"


def parse(payload, today):
    """Reject wrong identities, swapped units, blanks, overlap and partial pages."""
    doc = json.loads(payload)
    result = doc["result"]
    series = result["series"]
    if doc.get("error") or result.get("error") or result.get("api") != "Observations" or len(series) != 2:
        raise ValueError("Wrong response")
    lookup = {s["series_code"].strip(): s for s in series}
    if set(lookup) != set(CODES.values()):
        raise ValueError("Wrong series")
    values = {}
    for key, code in CODES.items():
        item = lookup[code]
        if item["frequency"].strip().lower() != "quarterly" or item["unit_th"].strip() != "ร้อยละ":
            raise ValueError("Wrong unit or frequency")
        seen = set()
        for observation in item["observations"]:
            period = period_key(observation["period_start"])
            first = date.fromisoformat(period + "-01")
            if period in seen or first.year*12 + first.month + 3 > today.year*12 + today.month:
                raise ValueError("Duplicate or unfinished quarter")
            seen.add(period)
            value = observation["value"]
            if not re.fullmatch(r"\d{1,3}(?:\.\d+)?", str(value)) or not 0 < Decimal(str(value)) < 1000:
                raise ValueError("Invalid ratio")
            values.setdefault(period, {})[key] = float(value)
    if not values or any(r.keys() != CODES.keys() for r in values.values()):
        raise ValueError("Need both ratios in every quarter")
    return values


def request(meta):
    url = "https://gateway.api.bot.or.th/observations/?" + urlencode(
        {"series_code": ",".join(CODES.values()), "start_period": meta["start_period"]})
    if url != meta["request"]["url"]:
        raise ValueError("Review the documented Bank of Thailand request")
    try:
        body = fetch("bot", url)
    except Exception as exc:
        # Never retain a request, response body, provider message or exception text.
        state = {"Missing repository credential for bot": "missing",
                 "bot returned HTTP 401": "rejected", "bot returned HTTP 403": "rejected",
                 "bot returned HTTP 429": "quota"}.get(str(exc), "upstream")
        raise ValueError(ERRORS[state]) from None
    if body.lstrip().startswith(b"<"):
        raise ValueError(ERRORS["upstream"])
    try:
        return parse(body, datetime.now(timezone.utc).date())
    except Exception:
        raise ValueError(ERRORS["invalid"]) from None


def collect_source(meta, seed, index, errors):
    if seed:
        # Reproducible bootstrap from the published table during API maintenance.
        if index["latest"]:
            raise ValueError("The initial table can only seed an empty archive")
        reviewed = read(seed / "thai-debt-dec-2026.json")
        if reviewed["source"] != meta["url"] or reviewed["released"] != "2026-12-30":
            raise ValueError("Review the source table")
        values = {period_key(q): item for q, item in reviewed["quarters"].items()}
    else:
        values = request(meta)
    if len(values) < meta["minimum_periods"] or not set(index["latest"]) <= values.keys():
        raise ValueError(ERRORS["invalid"])
    # Discontinued series can keep returning a successful HTTP response. Allow
    # one publication quarter plus a month after the normal quarterly lag.
    today = datetime.now(timezone.utc).date()
    newest = date.fromisoformat(max(values) + "-01")
    if not seed and (today.year-newest.year)*12 + today.month-newest.month > 9:
        raise ValueError("Bank of Thailand household series have stopped advancing. Review the series codes.")
    observed = now()
    for period, readings in sorted(values.items()):
        q = f"{period[:4]} Q{int(period[-2:]) // 3 + 1}"
        details = (("Preliminary" if period == "2026-07" else "Revised") + " · 30 Dec 2026 table"
                   if seed else "Statistics API · subject to revision")
        rows = [row(k, meta["labels"][k], readings[k], f"{q} · {details} · {code}",
                    source=meta["url"], series_code=code) for k, code in CODES.items()]
        yield period, meta["url"], rows, observed
