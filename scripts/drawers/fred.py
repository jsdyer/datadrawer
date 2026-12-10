"""Only the reviewed public-domain series. Credentials never enter archive metadata."""

from drawers import row
from archive import due, read, save
import csv, datetime as dt, math, os, json, urllib.parse, urllib.request
from pathlib import Path
from collections import defaultdict
from statistics import mean

SERIES = {
    "useggs": ["APU0000708111"],
    "usgas": ["APU000074714"],
    "usstarts": ["HOUST"],
    "uswomen": ["LNS11300002"],
    "uscoffee": ["APU0000717311"],
    "uspower": ["APU000072610"],
    "ushours": ["AWHMAN"],
    "usemployed": ["EMRATIO"],
    "factory": ["INDPRO"],
    "usjobs": ["UNRATE"],
    "loonie": ["DEXCAUS"],
    "yieldgap": ["DGS10", "DGS2"],
}


def parse(pairs):
    out = {}
    for date, s in pairs:
        dt.date.fromisoformat(date)
        if s in ("", "."):
            continue
        if date in out or not math.isfinite(float(s)):
            raise ValueError("Invalid FRED observation")
        out[date] = float(s)
    if not out:
        raise ValueError("Missing FRED observations")
    return out


def download(root, output):
    # Record the exact selection so crossing the daily boundary between the
    # download and collection steps cannot create a false missing-input error.
    at = dt.datetime.now(dt.timezone.utc)
    selected = []
    output.mkdir(parents=True, exist_ok=True)
    for k, ids in SERIES.items():
        for code in ids:
            (output / code).unlink(missing_ok=True)
        if due(read(root / k / "about.json"), read(root / k / "index.json", {}), at):
            selected.append(k)
    save(output / "selected.json", selected)
    for code in dict.fromkeys(code for k in selected for code in SERIES[k]):
        try:
            key = os.environ["FRED_API_KEY"].strip()
            if not key:
                raise ValueError()
            query = urllib.parse.urlencode(
                dict(series_id=code, api_key=key, file_type="json", limit=100000)
            )
            with urllib.request.urlopen(
                "https://api.stlouisfed.org/fred/series/observations?" + query,
                timeout=45,
            ) as response:
                data = json.load(response)
            if int(data["count"]) != len(data["observations"]):
                raise ValueError()
            values = parse((r["date"], r["value"]) for r in data["observations"])
            (output / code).write_text(json.dumps(values))
            print("FRED API", code, len(values), "observations through", max(values))
        except Exception:
            # Even HTTP exceptions can include the credential-bearing URL.
            print(
                "::warning::FRED download failed for "
                + code
                + ". Previous edition retained."
            )


def observations(k, series):
    monthly = defaultdict(list)
    first, *rest = series
    for date, v in sorted(first.items()):
        if rest:
            if date not in rest[0]:
                continue
            v -= rest[0][date]
        monthly[date[:7]].append(v)
    for m, values in sorted(monthly.items()):
        if k not in ("loonie", "yieldgap") and len(values) != 1:
            raise ValueError("Unexpected frequency")
        yield m, round(mean(values), 5), len(values)


def records(meta):
    k = meta["id"]
    try:
        series = [
            json.loads((Path(os.environ["FRED_INPUT"]) / code).read_text())
            for code in SERIES[k]
        ]
    except (KeyError, OSError, ValueError):
        raise ValueError(
            "Reviewed FRED data unavailable. Keeping the last successful edition."
        ) from None
    for month, value, count in observations(k, series):
        detail = (
            "Monthly release"
            if k not in ("loonie", "yieldgap")
            else str(count) + " reported trading days averaged"
        )
        yield month, row(
            k,
            meta["name"],
            value,
            detail + " · " + " and ".join(SERIES[k]) + " via FRED",
            source=meta["url"],
        )


if __name__ == "__main__":
    download(Path("web/data"), Path(os.environ["FRED_INPUT"]))
