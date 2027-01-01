"""Federal fiscal files. Preserve the published denominator and fiscal start year."""

from drawers import *
import csv, io, re, collections
from urllib.parse import urljoin


def summarize(kind, raw):
    years = collections.defaultdict(list)
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        y = r["fiscal_yr" if kind == "standards" else "FISCAL_YEAR"].strip()
        if not re.fullmatch(r"20\d\d-20\d\d", y) or int(y[:4]) + 1 != int(y[-4:]):
            raise ValueError("Unexpected fiscal year " + y)
        years[y].append(r)
    if not years:
        raise ValueError("Empty fiscal file")
    for y, records in years.items():
        detail = "FY " + y + " · "
        if kind == "publicjobs":
            counts = collections.Counter()
            for r in records:
                flags = (
                    r["INTERNAL_INDICATOR"].strip(),
                    r["EXTERNAL_INDICATOR"].strip(),
                )
                if flags not in [("1", "0"), ("0", "1")]:
                    raise ValueError("Review advertisement categories")
                counts["internal" if flags[0] == "1" else "external"] += 1
            rows = [
                row(
                    k,
                    k.title() + " federal advertisements",
                    counts[k],
                    detail + "Public Service Commission",
                )
                for k in ("internal", "external")
            ]
            rows.append(
                row(
                    "all",
                    "All federal advertisements",
                    len(records),
                    detail + "Internal and external",
                )
            )
        else:
            groups = collections.defaultdict(collections.Counter)
            rows = []
            for r in records:
                org = (
                    (r.get("owner_org_title") or r.get("department_name_en", ""))
                    .split("|")[0]
                    .strip()
                )
                flag = r["target_met"].strip()
                if flag not in ("Y", "N", "NA", "") or not org:
                    raise ValueError("Unknown department or assessment")
                for key in ["All departments", org]:
                    groups[key][flag] += 1
                # Use the newer fractional schema only. A stable ID keeps the pair together.
                if (
                    r.get("owner_org") == "dfatd-maecd"
                    and r.get("service_standard_id") == "9061"
                    and r.get("service_id") == "4019"
                ):
                    for metric, col in [
                        ("target", "target"),
                        ("actual", "performance"),
                    ]:
                        v = float(r[col]) if r[col] else None
                        if v is not None and not 0 <= v <= 1:
                            raise ValueError("Unexpected passport scale")
                        rows.append(
                            row(
                                "passport-" + metric,
                                "Global Affairs Canada · regular passports · " + metric,
                                None if v is None else round(100 * v, 2),
                                detail + r["service_standard_en"],
                            )
                        )
            for org, c in groups.items():
                n = c["Y"] + c["N"]
                if n:
                    rows.append(
                        row(
                            (
                                "all"
                                if org == "All departments"
                                else sha(org.casefold())[:14]
                            ),
                            org + " · assessed standards met",
                            round(100 * c["Y"] / n, 2),
                            detail
                            + f"{c['Y']:,} met out of {n:,} assessed. {sum(c.values())-n:,} unassessed.",
                        )
                    )
        if rows:
            yield y[:4] + "-01", rows


def collect_source(meta, seed, index, errors, *, targets=None):
    kind = meta["id"]
    key = meta["url"].split("/")[-1]
    if seed:
        d = read(seed / ("service" if kind == "standards" else "psc"))["result"]
        resources = (
            d if "resources" in d else next(x for x in d["results"] if x["id"] == key)
        )["resources"]
    else:
        resources = package(key)
    out = {}
    for i, x in enumerate(resources):
        u = urljoin("https://open.canada.ca", x["url"])
        if kind == "standards":
            if (
                not x["name"].startswith("Service Standards & Performance Results")
                or ".csv" not in u.lower()
            ):
                continue
        elif not re.search(r"/adv_20\d\d_20\d\d[^/]*\.csv", u, re.I):
            continue
        if not u.startswith("https://open.canada.ca/"):
            raise ValueError("Review changed source host")
        if seed:
            p = seed / (("service" if kind == "standards" else "psc") + str(i))
            raw = p.read_bytes()
            t = mtime(p)
        else:
            raw = get(u, 100000000)
            t = now()
        if targets is not None and kind == "standards":
            targets.append((u, raw, t))
        for period, rows in summarize(kind, raw):
            if period in out:
                raise ValueError("Conflicting fiscal sources")
            out[period] = (period, u, rows, t, sha(raw))
    if not out or set(index["latest"]) - out.keys():
        raise ValueError("Missing federal fiscal edition")
    return list(out.values())
