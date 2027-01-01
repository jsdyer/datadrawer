"""Source-specific transformations for the longer public time series."""

from drawers import *
from collections import defaultdict
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
import csv, io, re, zipfile


def csvrows(b):
    return csv.DictReader(io.StringIO(b.decode("utf-8-sig")))


# NOAA state codes differ from postal and Census FIPS codes. See state-readme.txt.
STATES = (
    "Alabama|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming|Hawaii|Alaska"
).split("|")


def statewide(directory, fetch, url, temperature):
    field = "tmpcst" if temperature else "pcpnst"
    filenames = re.findall(
        r'href="(climdiv-' + field + r'-v[\d.]+-\d{8})"', directory.decode()
    )
    file = max(filenames, key=lambda x: x[-8:])
    covered = set()
    for line in fetch(file, url + file).decode().splitlines():
        key = line[:3]
        if not 1 <= int(key) <= len(STATES):
            continue
        if line[3:6] != ("002" if temperature else "001"):
            raise ValueError("NOAA variable changed")
        months = [float(line[i : i + 7]) for i in range(10, 94, 7)]
        if (-99.90 if temperature else -9.99) in months:
            continue
        value = (sum(months) / 12 - 32) * 5 / 9 if temperature else sum(months) * 25.4
        covered.add(key)
        yield line[6:10], row(
            key,
            STATES[int(key) - 1],
            round(value, 2),
            "12 months · NOAA state " + key,
            source=url,
        )
    if len(covered) != len(STATES):
        raise ValueError("Missing NOAA states")


# The WDI 2026-12-16 CSV and source 2 JSON both explicitly blanked these
# former readings. Pin the first transition to the uncompressed source file.
# Later editions may keep a blank, but a restored value must be reviewed again
# if it disappears. A missing year, row or truncated cell is never a blank.
WDI_REVIEW = {
    "IT.NET.USER.ZS": (
        "acaf2c9e967557bd5bbdaf9c0100b8aec12bde0a31ed762932522b3f1576523c",
        {"ZMB": (2019, 2020, 2021, 2023, 2024)},
    ),
    "IT.MLT.MAIN.P2": (
        "e28c7d33466e4c2ad824792e640e2a841eaf5d4ee118d715de48a0d0e6c06c09",
        {"NER": range(2019, 2023), "BGD": range(2021, 2024), "FJI": (2021, 2022),
         "PLW": (2023,), "IRQ": (2023,)},
    ),
    "IT.NET.BBND.P2": (
        "4dbc0d8d6463ef35a57fe3c769e66a22c6ed4f79e2f741a0c708cb6426e05200",
        {"GBR": (2010,), "TZA": range(2016, 2022), "LBR": (2019, 2020)},
    ),
    "FP.CPI.TOTL.ZG": (
        "da40493a9c5c4a7c3c6cb123089906ae9e86486387dba9a3841207f8c2cf5780",
        {"THA": (1963,), "JOR": (1986,), "NPL": range(2017, 2026), "LBY": (2025,)},
    ),
    "NV.IND.MANF.ZS": (
        "a907522f03da1d4e540bb4eacf24c11ddd72bf2770510a761d510e9469ca8062",
        {"BRA": range(1960, 1979), "TZA": range(1990, 2004), "LDC": range(1993, 1996),
         "LIC": range(1996, 2026), "CAF": (*range(2009, 2019), 2022, 2023),
         "MKD": range(2018, 2026)},
    ),
    "BX.TRF.PWKR.DT.GD.ZS": (
        "9b07887ee54c2b4db39f1a23310aceec83c06b5be718a804c6beed28bbeeab2a",
        {"TZA": (1978,), "IBD": (1988,), "ARB": (2008,), "TMN": (2017,)},
    ),
}


def records(meta, fetch, *, offline=False, wdi_blanks=None):
    if meta.get("reader") == "canadian_life":
        from drawers.canadian_life import records as life_records
        yield from life_records(meta, fetch)
        return
    k = meta["id"]
    url = meta["feed"]
    if meta.get("reader") == "provider_series":
        from drawers.provider_series import records as provider_series
        yield from provider_series(meta, fetch)
        return
    if meta.get("reader") == "catalogue_decades":
        from drawers.catalogue_decades import records as catalogue_decades
        yield from catalogue_decades(meta, fetch)
        return
    if meta.get("reader") == "regional_sources":
        from drawers.regional_sources import records as regional_records

        yield from regional_records(meta, fetch)
        return
    if meta.get("reader") == "agency_statistics":
        from drawers.agency_statistics import emergency_activity, short_positions, tri_releases
        from drawers.aviation_reports import intake
        from drawers.transport_records import model_recalls, recall_campaigns, waterborne
        readers = {"englandae": emergency_activity, "tristates": tri_releases, "asicshorts": short_positions,
                   "asrsintake": intake, "usrecallcamp": recall_campaigns, "usmodelrecalls": model_recalls,
                   "uswaterfreight": waterborne}
        yield from readers[k](meta, fetch)
        return
    if meta.get("reader") == "federal_series":
        from drawers.federal_series import records as federal_records

        yield from federal_records(meta, fetch)
        return
    if meta.get("reader") == "public_catalogues":
        from drawers.public_catalogues import records as catalogue_records

        yield from catalogue_records(meta, fetch)
        return
    if meta.get("reader") == "public_programmes":
        from drawers.public_programmes import records as public_programmes

        yield from public_programmes(meta, fetch)
        return
    if meta.get("reader") == "marine_safety":
        from drawers.marine_safety import records as marine_safety

        yield from marine_safety(meta, fetch)
        return
    if meta.get("reader") == "civic_files":
        from drawers.civic_files import records as civic_files

        yield from civic_files(meta, fetch)
        return
    if meta.get("reader") == "civic_queries":
        from drawers.civic_queries import records as civic_queries

        yield from civic_queries(meta, fetch)
        return
    if meta.get("reader") == "regulatory_series":
        from drawers.regulatory_series import records as regulatory_records

        yield from regulatory_records(meta, fetch)
        return
    if meta.get("reader") == "overseas":
        from drawers.overseas import records as overseas_records

        yield from overseas_records(meta, fetch)
        return
    if meta.get("reader") == "agency_series":
        from drawers.agency_series import records as agency_records

        yield from agency_records(meta, fetch)
        return
    if meta.get("reader") == "world_data":
        from drawers.world_data import records as world_records

        yield from world_records(meta, fetch, offline=offline)
        return
    if meta.get("reader") == "networks":
        from drawers.networks import records as network_records

        yield from network_records(meta, fetch)
        return
    if meta.get("reader") == "global_series":
        from drawers.global_series import records as global_records

        yield from global_records(meta, fetch)
        return
    if meta.get("reader") == "crawl":
        from drawers.crawl import records as crawl

        yield from crawl(meta, fetch)
        return
    if meta.get("reader") == "international":
        from drawers.international import records as international

        yield from international(meta, fetch)
        return
    if meta.get("reader") == "tool_exports":
        from drawers.tool_exports import records as tool_records
        yield from tool_records(meta, fetch)
        return
    if meta.get("reader") == "fields_and_books":
        from drawers.fields_and_books import read as series
        yield from series(meta, fetch)
        return
    if meta.get("reader") == "economy":
        from drawers.economy import records as economic_records

        yield from economic_records(meta, fetch, offline=offline)
        return
    if meta.get("reader") == "discovery":
        from drawers.discovery import read as discover
        yield from discover(meta, fetch)
        return
    if meta.get("reader") == "culture":
        from drawers.culture import read

        yield from read(meta, fetch)
        return
    if meta.get("reader") == "public_series":
        from drawers.public_series import read_series

        yield from read_series(k, fetch(k, url))
        return
    if k == "lakeice":
        # NOAA's undated table identifies Ontario explicitly in the header.
        lakes = dict(
            sup="Lake Superior",
            mic="Lake Michigan",
            hur="Lake Huron",
            eri="Lake Erie",
            ont="Lake Ontario",
            bas="Great Lakes combined",
        )
        lines = [
            line.split()
            for line in fetch(k, url).decode("ascii").splitlines()
            if line.strip()
        ]
        if not lines or lines[0] != ["year", *lakes]:
            raise ValueError("Unexpected NOAA ice columns")
        for expected, fields in enumerate(lines[1:], 1973):
            if len(fields) != len(lines[0]) or fields[0] != str(expected):
                raise ValueError("Missing or incomplete NOAA ice year")
            for (key, name), raw in zip(lakes.items(), fields[1:]):
                v = float(raw)
                if not 0 <= v <= 100:
                    raise ValueError("Invalid ice percentage")
                yield fields[0], row(
                    key, name, v, "NOAA annual maximum ice cover · " + key
                )
        return
    if k == "halifax":
        totals = defaultdict(lambda: [0, 0, set()])
        offset = 0
        seen = set()
        while True:
            params = dict(
                where="1=1",
                outFields="OBJECTID,ROUTE_NUMBER,ROUTE_NAME,RIDERSHIP_TOTAL,ROUTE_DATETIME",
                orderByFields="OBJECTID",
                resultOffset=offset,
                resultRecordCount=2000,
                returnGeometry="false",
                f="json",
            )
            raw = json.loads(fetch("f" + str(offset), url + "?" + urlencode(params)))
            if not raw.get("features"):
                raise ValueError("Missing ferry page")
            for f in raw["features"]:
                x = f["attributes"]
                oid = x["OBJECTID"]
                if oid in seen:
                    raise ValueError("Overlapping ferry pages")
                seen.add(oid)
                t = datetime.fromtimestamp(
                    x["ROUTE_DATETIME"] / 1000, ZoneInfo("America/Halifax")
                )
                if x["RIDERSHIP_TOTAL"] is None:
                    continue
                if x["RIDERSHIP_TOTAL"] < 0:
                    raise ValueError("Unexpected negative boarding count")
                v = totals[t.strftime("%Y-%m"), x["ROUTE_NUMBER"], x["ROUTE_NAME"]]
                v[0] += int(x["RIDERSHIP_TOTAL"])
                v[1] += 1
                v[2].add(t.date())
            offset += len(raw["features"])
            if not raw.get("exceededTransferLimit"):
                break
        expected = json.loads(
            fetch("fcount", url + "?where=1%3D1&returnCountOnly=true&f=json")
        )["count"]
        if len(seen) != expected:
            raise ValueError("Incomplete Halifax ferry download")
        for (month, key, name), (n, hours, days) in totals.items():
            yield month, row(
                key, name, n, f"{hours:,} source records on {len(days)} dates · {key}"
            )
        return
    b = fetch(k, url)
    if k in ("ustemp", "usrain"):
        yield from statewide(b, fetch, url, k == "ustemp")
    elif k == "move":
        pairs = defaultdict(dict)
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            for x in csvrows(z.read("17100020.csv")):
                if x["UOM"] != "Persons" or x["SCALAR_FACTOR"] != "units":
                    raise ValueError("Migration unit changed")
                if x["GEO"] == "Canada":
                    continue
                pair = pairs[x["REF_DATE"], x["GEO"]]
                kind = x["Interprovincial migration"]
                if kind in pair:
                    raise ValueError("Duplicate migration component")
                pair[kind] = (int(x["VALUE"]) if x["VALUE"] else None, x["VECTOR"])
        for (t, place), pair in pairs.items():
            a, av = pair["In-migrants"]
            b, bv = pair["Out-migrants"]
            yield t, row(
                place,
                place,
                a - b if a is not None and b is not None else None,
                "Net moves · " + av + " minus " + bv,
            )
            yield t, row(place + "-in", place + " · arrivals", a, av)
            yield t, row(place + "-out", place + " · departures", b, bv)
    elif k == "pop":
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            for x in csvrows(z.read("17100009.csv")):
                if x["UOM"] != "Persons" or x["SCALAR_FACTOR"] != "units":
                    raise ValueError("Population unit changed")
                yield x["REF_DATE"][:7], row(
                    x["GEO"],
                    x["GEO"],
                    int(x["VALUE"]) if x["VALUE"] else None,
                    x["VECTOR"] + " · " + x["REF_DATE"],
                )
    elif k == "bcmun":
        for x in csvrows(b):
            if x["Gender"] == "T" and x["Type"] == "Estimate":
                yield x["Year"], row(
                    x["Region"],
                    x["Region.Name"],
                    int(x["Total"]),
                    "BC Stats region " + x["Region"],
                )
    elif k == "vanpermits":
        # The revised Oct 2022 export removed South Cambie. On 2026-12-23
        # the 476 distinct underlying permits independently matched all 22
        # groups. Pin the complete grouped month, independent of file order.
        from vanpermits import area_name
        reviewed, seen = [], set()
        totals = defaultdict(int)
        for x in json.loads(b):
            t, n = x["yearmonth"], x["n"]
            name = area_name(x["geolocalarea"])
            if (not re.fullmatch(r"[0-9]{4}-(?:0[1-9]|1[0-2])", t)
                    or type(n) is not int or n < 1 or (t, name) in seen):
                raise ValueError("Invalid or duplicate Vancouver permit group")
            seen.add((t, name))
            totals[t] += n
            if t == "2022-10":
                reviewed.append((name, n))
            yield t, row(name, name, n, "Vancouver · local area")
        if sha(dump(sorted(reviewed))) == "1f2268fc1b1f7b2b3b63f93d73c2245fb98a242dd6ea5bb926bfc3eaa99dbeff":
            yield "2022-10", row("South Cambie", "South Cambie", None,
                                 "No local-area entry in the revised 476-permit export")
        for t, n in totals.items():
            yield t, row("city", "Vancouver · all areas", n, "Sum across local areas")
    elif k in ("tpl", "loans", "cards"):
        names = {
            x["BranchCode"]: x["BranchName"]
            for x in csvrows(fetch("names", meta["lookup"]))
        }
        for x in csvrows(b):
            key = x["BranchCode"]
            v = x[dict(tpl="Visits", loans="Circulation", cards="Registrations")[k]]
            yield x["Year"], row(
                key,
                names.get(key, key) + " · " + key if key in names else key,
                float(v) if v else None,
                "Toronto Public Library · " + key,
            )
    elif k == "boc":
        d = json.loads(b)
        for x in d["observations"]:
            for key, series in d["seriesDetail"].items():
                v = x.get(key, {}).get("v")
                yield x["d"][:7], row(
                    key, series["label"], float(v) if v else None, series["description"]
                )
    elif meta.get("indicator"):
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            name = next(
                n
                for n in z.namelist()
                if n.startswith("API_" + meta["indicator"] + "_")
            )
            raw = z.read(name)
            digest, reviewed = WDI_REVIEW.get(meta["indicator"], (None, {}))
            reviewed_file = bool(reviewed) and sha(raw) == digest
            lines = raw.decode("utf-8-sig").splitlines()
            start = next(
                i for i, l in enumerate(lines) if l.startswith('"Country Name"')
            )
            for x in csv.DictReader(lines[start:]):
                if x["Indicator Code"] != meta["indicator"]:
                    raise ValueError("Wrong indicator")
                code = x["Country Code"]
                if wdi_blanks is not None:
                    for year in reviewed.get(code, ()):
                        if x.get(str(year)) == "":
                            key = (f"{year}-01", code)
                            if key in wdi_blanks:
                                raise ValueError("Duplicate World Bank blank")
                            wdi_blanks[key] = (x["Country Name"], reviewed_file)
                for t, v in x.items():
                    if t and re.fullmatch(r"\d{4}", t) and v:
                        yield t, row(
                            x["Country Code"],
                            x["Country Name"],
                            float(v),
                            x["Indicator Code"] + " · " + x["Country Code"],
                        )
    elif k == "temp":
        for x in csv.DictReader(b.decode().splitlines()[1:]):
            if x["J-D"] != "***":
                yield x["Year"], row(
                    "global",
                    "Earth · land and ocean",
                    float(x["J-D"]),
                    "January–December · relative to 1951–1980",
                )
    elif k == "co2":
        for line in b.decode().splitlines():
            if re.match(r"^\s*\d{4}\s", line):
                year, value, uncertainty = line.split()[:3]
                yield year, row(
                    "mlo",
                    "Mauna Loa, Hawaii",
                    float(value),
                    "Reported uncertainty ±" + uncertainty + " ppm",
                )
    elif k == "sun":
        for x in csv.reader(b.decode().splitlines(), delimiter=";"):
            if x:
                yield x[0][:4], row(
                    "sun",
                    "Sun · annual mean",
                    float(x[1]) if float(x[1]) >= 0 else None,
                    "SILSO v2 · "
                    + ("provisional" if x[4].strip() == "0" else "definitive"),
                )
    else:
        raise ValueError("Unknown historical source")


def collect_source(meta, seed, index, errors):
    import municipal_csv
    def fetch(key, url, body=None, *, accept=None, credential=None):
        if municipal_csv.EXPORT.fullmatch(url):
            if seed:
                return municipal_csv.validated_csv((seed / ("src-" + key)).read_bytes())
            return municipal_csv.download(url, get)
        if seed:
            return (seed / ("src-" + key)).read_bytes()
        if credential:
            from provider_access import fetch as provider_fetch
            return provider_fetch(credential, url, body)
        if accept:
            return get(url, 120000000, body=body, accept=accept)
        return get(url, 120000000) if body is None else get(url, 120000000, body=body)

    groups = defaultdict(list)
    wdi_blanks = {}
    for t, r in records(meta, fetch, offline=seed is not None, wdi_blanks=wdi_blanks):
        if meta["period"] == "year":
            t += "-01"
        groups[t].append(r)
    if len(groups) < meta.get("minimum_periods", 2) or (
        not meta.get("rolling_history") and len(groups) < len(index["latest"]) * 0.8
    ):
        raise ValueError("Incomplete series")
    if meta.get("reader") == "fields_and_books":
        # Reject a partial import even when another series covers the missing date.
        configured = set(meta.get("books") or meta["crops"])
        seen = {r["id"] for rows in groups.values() for r in rows}
        if configured != seen:
            raise ValueError("Missing configured series")
    if meta.get("retain_coverage") or meta.get("indicator") in WDI_REVIEW or meta.get("reader") in (
        "fields_and_books", "tool_exports", "international"
    ):
        files = {}
        first = min(groups) if groups and meta.get("rolling_history") else ""
        for t, v in index["latest"].items():
            if t < first:
                continue
            name = v["file"]
            if name not in files:
                files[name] = {x["hash"]: x for x in read(DATA / meta["id"] / name)}
            if meta["id"] == "petlicences" and t in groups:
                # Both complete rankings were validated. A name may leave the list.
                continue
            previous = files[name][v["hash"]]["rows"]
            if wdi_blanks:
                for prior in previous:
                    code = prior["id"]
                    blank = wdi_blanks.get((t, code))
                    if blank and (blank[1] or prior["value"] is None):
                        groups[t].append(row(code, blank[0], None,
                            f"{meta['indicator']} · {code} · Blank in World Bank file"))
            if meta.get("reader") == "crawl":
                current = {r["id"]: {x[0] for x in r["profile"]} for r in groups.get(t, [])}
                for r in previous:
                    if not {x[0] for x in r["profile"]} <= current.get(r["id"], set()):
                        raise ValueError("Missing previously included crawl in " + t)
            if {r["id"] for r in previous} - {r["id"] for r in groups.get(t, [])}:
                raise ValueError("Missing previously recorded reading in " + t)
    observed = now()
    for period, rows in sorted(groups.items()):
        yield period, meta["feed"], rows, observed
