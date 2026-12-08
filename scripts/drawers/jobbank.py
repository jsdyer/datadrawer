from drawers import *
from collections import Counter
import csv, io, re


def count(b):
    if b.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = b.decode("utf-16")
        sep = "\t"
    else:
        try:
            text = b.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = b.decode("cp1252")
        sep = ","
    out = Counter()
    for r in csv.DictReader(io.StringIO(text), delimiter=sep):
        if None in r or r.get("Province/Territory") is None:
            raise ValueError("Malformed posting row")
        out[r["Province/Territory"].strip() or "Unspecified"] += 1
    if sum(out.values()) < 1000:
        raise ValueError("Unexpectedly small monthly file")
    return out


def collect(seed, index, errors):
    resources = (
        read(seed / "jobmeta")["result"]["resources"]
        if seed
        else package("ea639e28-c0fc-48bf-b5dd-b8899bd43072")
    )
    seen = set()
    for x in resources:
        m = re.match(r"^(\w+ 20\d\d) Job Postings", x["name"])
        if not m or "en" not in x["language"]:
            continue
        period = datetime.strptime(m[1], "%B %Y").strftime("%Y-%m")
        if period in seen:
            raise ValueError("Duplicate English monthly export")
        seen.add(period)
        rev = x.get("last_modified") or x.get("hash") or x["url"]
        if index["latest"].get(period, {}).get("revision") == rev:
            continue
        try:
            f = seed / ("job-" + m[1].replace(" ", "-") + ".json") if seed else None
            if f and f.exists():
                data = read(f)
                if data["url"] != x["url"]:
                    raise ValueError("Source mismatch")
                counts = data["counts"]
                t = data["checked"]
            elif seed:
                raw = seed / ("english" + m[1])
                counts = count(raw.read_bytes())
                t = mtime(raw)
            else:
                counts = count(get(x["url"], 280000000))
                t = now()
            rows = [row(k, k, v) for k, v in counts.items()] + [
                row("all", "Canada · all rows", sum(counts.values()))
            ]
            yield period, x["url"], rows, t, rev
        except Exception as e:
            errors.append(period + " · " + str(e)[:120])
    if not seen:
        raise ValueError("No English posting files found")
