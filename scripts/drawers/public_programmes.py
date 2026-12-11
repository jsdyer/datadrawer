"""Public recalls, opportunities, education, surveillance and research metadata."""
import csv
import io
import json
from collections import Counter, defaultdict
from datetime import date, datetime
from urllib.parse import urlencode, urlsplit
from zipfile import ZipFile

from drawers.civic_files import canadian_statistics
from drawers.overseas import datapoint


def recalls(meta, fetch):
    for year in range(meta["start_year"], date.today().year):
        url = meta["feed"] + "?" + urlencode({"format": "json", "RecallDateStart": f"{year}-01-01",
                                               "RecallDateEnd": f"{year}-12-31"})
        records = json.loads(fetch(f"cpsc-{year}", url))
        if not isinstance(records, list) or not records:
            raise ValueError("Missing annual CPSC recall response")
        ids = set()
        partners = 0
        for record in records:
            ident = record["RecallID"]
            if not ident or ident in ids or date.fromisoformat(record["RecallDate"][:10]).year != year:
                raise ValueError("Unexpected or duplicate CPSC recall")
            ids.add(ident)
            partners += any(urlsplit(p["URL"]).hostname in meta["canadian_hosts"]
                            for p in record["Inconjunctions"] if p.get("URL"))
        for key, count in (("all", len(ids)), ("canadian", partners)):
            yield str(year), datapoint(meta, key, count, f"Distinct RecallID · recall announcement year {year}", url)


def opportunities(meta, fetch):
    for agency in meta["labels"]:
        offset = 0
        ids = set()
        counts = Counter()
        total = None
        while total is None or offset < total:
            body = dict(meta["request"]["body"], agencies=agency, startRecordNum=offset)
            reply = json.loads(fetch(f"grants-{agency}-{offset}", meta["feed"], body))
            if reply["errorcode"] != 0 or reply["data"].get("errorMsgs"):
                raise ValueError("Grants.gov search failed")
            data = reply["data"]
            hits, expected = data["oppHits"], data["hitCount"]
            if (total is not None and total != expected or data["startRecord"] != offset
                    or len(hits) != min(body["rows"], expected - offset)):
                raise ValueError("Grants.gov page or result total changed")
            total = expected
            for hit in hits:
                key = hit["id"]
                if (key in ids or hit["agencyCode"] != agency or hit["oppStatus"] not in body["oppStatuses"].split("|")
                        or hit["docType"] not in {"synopsis", "forecast"}):
                    raise ValueError("Unexpected or repeated funding opportunity")
                ids.add(key)
                if hit["docType"] == "synopsis":
                    counts[datetime.strptime(hit["openDate"], "%m/%d/%Y").year] += 1
            offset += len(hits)
        if not counts:
            raise ValueError("No agency synopsis records")
        for year in range(max(meta["start_year"], min(counts)), date.today().year):
            yield str(year), datapoint(meta, agency, counts[year], f"{agency} · openDate in {year} · distinct opportunity IDs",
                                      meta["request"]["documentation"])


def enrolment(meta, fetch):
    for year, url in sorted(meta["editions"].items()):
        with ZipFile(io.BytesIO(fetch("ipeds-" + year, url))) as z:
            members = {n.rsplit("/", 1)[-1].lower(): n for n in z.namelist()}
            stem = "effy" + year
            name = members.get(stem + "_rv.csv") or members[stem + ".csv"]
            seen = set()
            with z.open(name) as f:
                for record in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline="")):
                    unit = record["UNITID"]
                    if unit not in meta["institutions"] or record["EFFYLEV"].strip() != "1":
                        continue
                    count = int(record["EFYTOTLT"])
                    if unit in seen or count < 0:
                        raise ValueError("Invalid IPEDS all-students row")
                    seen.add(unit)
                    detail = (f"UNITID {unit} · {name} · EFYTOTLT, EFFYLEV 1 · reporting year ends {year}"
                              + " · reporting flag " + record["XEYTOTLT"])
                    yield year, datapoint(meta, meta["institutions"][unit], count, detail, url)
            if seen != set(meta["institutions"]):
                raise ValueError("Missing configured IPEDS institution")


def flu_volume(meta, fetch):
    through = date.today().year - 1
    query = dict(meta["parameters"])
    query["$filter"] = (f"COUNTRY_CODE eq '{meta['country']}' and ORIGIN_SOURCE eq '{meta['stream']}' "
                        f"and ISO_YEAR ge {meta['start_year']} and ISO_YEAR le {through}")
    # The example and the collector retain the same parameter order.
    url = meta["feed"] + "?" + urlencode({"$filter": query.pop("$filter"), **query})
    merged = defaultdict(dict)
    page = url
    visited = set()
    while page:
        if page.split("?", 1)[0] != meta["feed"] or page in visited:
            raise ValueError("Invalid FluNet continuation")
        key = "flu-volume" if not visited else f"flu-volume-{len(visited) + 1}"
        visited.add(page)
        response = json.loads(fetch(key, page))
        for record in response["value"]:
            year, week = record["ISO_YEAR"], record["ISO_WEEK"]
            if (record["COUNTRY_CODE"] != meta["country"] or record["ORIGIN_SOURCE"] != meta["stream"]
                    or not meta["start_year"] <= year <= through or week in merged[year]):
                raise ValueError("FluNet geography, surveillance stream or week changed")
            merged[year][week] = record
        page = response.get("@odata.nextLink")
    for year, weeks in sorted(merged.items()):
        expected = set(range(1, date(year, 12, 28).isocalendar().week + 1))
        if weeks.keys() - expected:
            raise ValueError("Invalid ISO reporting week")
        if weeks.keys() != expected:
            continue
        for key, field in meta["fields"].items():
            values = [r[field] for r in weeks.values()]
            if any(v is None for v in values):
                continue
            if not all(isinstance(v, int) and v >= 0 for v in values):
                raise ValueError("Invalid national specimen count")
            detail = f"{meta['country']} · {meta['stream']} · {len(weeks)} ISO weeks · {field}"
            yield str(year), datapoint(meta, key, sum(values), detail, url)


def wave_research(meta, fetch):
    for year in range(meta["start_year"], date.today().year):
        counts = Counter()
        ids = set()
        page = 1
        while True:
            url = meta["feed"] + "?" + urlencode({
                "title": meta["search_title"], "publication_date_start": f"01/01/{year}",
                "publication_date_end": f"12/31/{year}", "rows": meta["page_size"], "page": page})
            records = json.loads(fetch(f"osti-{year}-{page}", url, accept="application/json"))
            if not isinstance(records, list) or len(records) > meta["page_size"]:
                raise ValueError("Unexpected OSTI metadata response")
            if page == 1:
                first = url
            for record in records:
                ident = record["osti_id"]
                if not ident or ident in ids or int(record["publication_date"][:4]) != year:
                    raise ValueError("Unexpected OSTI record year or repeated page")
                ids.add(ident)
                # The publisher search can also return titles containing the terms in a different order.
                if meta["search_title"] in " ".join(record["title"].casefold().split()):
                    counts["all"] += 1
                    counts[record["product_type"]] += 1
            if len(records) < meta["page_size"]:
                break
            page += 1
        for key, category in meta["types"].items():
            yield str(year), datapoint(meta, key, counts[category], f"Title phrase · publication year {year} · {category}", first)


def records(meta, fetch):
    readers = {
        "cpscrecalls": recalls, "artsgrants": opportunities, "ipedsheadcounts": enrolment,
        "flunetcanada": flu_volume, "ostiwaves": wave_research, "studyenrol": canadian_statistics,
    }
    yield from readers[meta["id"]](meta, fetch)
