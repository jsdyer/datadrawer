"""Small selections from authenticated statistical APIs. Receipts contain only public references."""
from datetime import date, datetime, timezone
from decimal import Decimal
import csv
import io
import json
import math
import re
from urllib.parse import urlencode, urlsplit

from drawers import row


def require(ok, message):
    if not ok:
        raise ValueError(message)


def query(url, params):
    return url + "?" + urlencode(params, doseq=True)


def reading(meta, series, value, detail, source=None, **extras):
    return row(series, meta["labels"][series], value, detail, source=source or meta["url"], **extras)


def response(meta, fetch, fixture, url, body=None):
    return json.loads(fetch(fixture, url, body, credential=meta["credential_provider"]))


def census(meta, fetch):
    catalogue = json.loads(fetch("acs-vintages", "https://api.census.gov/data.json"))
    years = sorted({int(d["c_vintage"]) for d in catalogue["dataset"]
                    if d.get("c_dataset") == ["acs", "acs5"] and int(d["c_vintage"]) >= meta["start_year"]})
    require(years and years == list(range(meta["start_year"], years[-1] + 1)), "Incomplete ACS vintage catalogue")
    for year in years:
        base = f"https://api.census.gov/data/{year}/acs/acs5"
        fields = ["NAME", "B25064_001E", "B25064_001M", "state"]
        data = response(meta, fetch, "acs-" + str(year), query(base, {"get": ",".join(fields[:-1]), "for": "state:*"}))
        require(isinstance(data, list) and data[0] == fields, "ACS fields changed")
        seen = set()
        for name, estimate, margin, code in data[1:]:
            if code not in meta["labels"]:
                continue
            estimate, margin = int(estimate), int(margin)
            require(name == meta["labels"][code] and code not in seen and estimate > 0 and margin >= 0,
                    "Missing or suppressed ACS estimate")
            seen.add(code)
            detail = f"{year-4}–{year} ACS · 90% margin of error ±US${margin} · state FIPS {code}"
            yield str(year), reading(meta, code, estimate, detail, base + "/groups/B25064.html",
                                     margin_of_error=margin, survey_start=year-4, survey_end=year)
        require(seen == meta["labels"].keys(), "Missing selected ACS state")


def datacommons(meta, fetch):
    for code in meta["labels"]:
        params = {"variable.dcids": "Count_Person", "entity.dcids": "country/" + code,
                  "select": ["date", "value"], "filter.facet_ids": meta["documented_facet"]}
        data = response(meta, fetch, "population-change-" + code, query(meta["feed"], params))
        def world_bank(source):
            if source.get("observationPeriod", "P1Y") != "P1Y":
                return False
            host = urlsplit(source.get("provenanceUrl", "")).hostname or ""
            name = re.sub(r"[^a-z0-9]", "", source.get("importName", "").lower())
            return (name in {"worlddevelopmentindicators","worldbankwdi","worldbankworlddevelopmentindicators"}
                    or host == "worldbank.org" or host.endswith(".worldbank.org"))
        def matching(result):
            require(not result.get("nextPageToken"), "Incomplete Data Commons population response")
            facets = result.get("facets", {})
            groups = result.get("byVariable", {}).get("Count_Person", {}).get("byEntity", {})
            return [entry for entry in groups.get("country/" + code, {}).get("orderedFacets", [])
                    if world_bank(facets.get(entry["facetId"], {}))]
        matches = matching(data)
        if not matches:
            # A new import can change the identifier. Look up the published World Bank provenance.
            params.pop("filter.facet_ids")
            params["filter.domains"] = "datacatalog.worldbank.org"
            data = response(meta, fetch, "population-domain-" + code, query(meta["feed"], params))
            matches = matching(data)
        require(len(matches) == 1, "No unique annual World Bank population facet in Data Commons for " + code)
        selected, = matches
        facet = selected["facetId"]
        observations = selected["observations"]
        require(observations and len(observations) == selected.get("obsCount", len(observations)), "Incomplete population response")
        counts = {}
        for item in observations:
            year = item["date"]
            require(re.fullmatch(r"[0-9]{4}", year) and int(year) not in counts and
                    int(item["value"]) == item["value"] > 0, "Invalid annual population observation")
            counts[int(year)] = int(item["value"])
        produced = 0
        for year, population in sorted(counts.items()):
            if year < meta["start_year"] or year-1 not in counts:
                continue
            previous = counts[year-1]
            rate = round(1000 * (population - previous) / previous, 3)
            source = "https://datacommons.org/browser/country/" + code
            yield str(year), reading(meta, code, rate, f"{year-1}: {previous:,} residents · {year}: {population:,}",
                                     source, population=population, previous_population=previous, facet=facet)
            produced += 1
        require(produced >= meta["minimum_periods"], "Incomplete country population history")


def openaq(meta, fetch):
    station_url = f"https://api.openaq.org/v3/locations/{meta['station']}"
    locations = response(meta, fetch, "aq-station", station_url)["results"]
    require(len(locations) == 1 and locations[0]["id"] == meta["station"], "Unexpected OpenAQ station")
    station = locations[0]
    licences = [lic for lic in station["licenses"] if lic["id"] == meta["licence_id"]]
    require(licences and any(s["id"] == meta["sensor"] and s["parameter"]["id"] == 2 for s in station["sensors"]),
            "Review station licence or PM2.5 sensor")
    today = datetime.now(timezone.utc).date()
    seen = set()
    for year in range(meta["start_year"], today.year + 1):
        url = query(meta["feed"], {"date_from": f"{year}-01-01", "date_to": f"{year}-12-31", "limit": 100})
        items = response(meta, fetch, "aq-" + str(year), url)["results"]
        require(len(items) < 100, "Unexpected OpenAQ paging")
        for item in items:
            period = item["period"]
            start = period["datetimeFrom"].get("local") or period["datetimeFrom"]["utc"]
            month = start[:7]
            if month >= today.isoformat()[:7] or int(month[:4]) != year or item["value"] is None:
                continue
            first = date.fromisoformat(month + "-01")
            last = date(first.year + (first.month == 12), first.month % 12 + 1, 1).toordinal() - 1
            require(any((not lic["dateFrom"] or lic["dateFrom"] <= first.isoformat()) and
                        (not lic["dateTo"] or lic["dateTo"] >= date.fromordinal(last).isoformat()) for lic in licences),
                    "Review OpenAQ licence for this month")
            p, cov = item["parameter"], item["coverage"]
            require(p["id"] == 2 and p["units"].replace("μ", "µ") in ("µg/m³", "µg/m3")
                    and month not in seen and math.isfinite(item["value"]), "Unexpected monthly PM2.5 observation")
            coverage = cov.get("percentCoverage")
            require(coverage is None or 0 <= coverage <= 100, "Invalid OpenAQ coverage")
            seen.add(month)
            detail = "Mean of available daily readings · " + (f"{coverage:g}% coverage" if coverage is not None else "coverage unpublished")
            yield month, reading(meta, "pm25", item["value"], detail, coverage_pct=coverage,
                                 observed=cov.get("observedCount"), expected=cov.get("expectedCount"))


def bls(meta, fetch):
    end = datetime.now(timezone.utc).year
    key = meta["default"]
    use_public = False
    for year in range(meta["start_year"], end + 1, 10):
        body = {"seriesid": [key], "startyear": str(year), "endyear": str(min(end, year + 9))}
        if not use_public:
            data = response(meta, fetch, "bls-" + str(year), meta["feed"], body)
            use_public = data["status"] != "REQUEST_SUCCEEDED"
        access = "Repository credential"
        if use_public:
            # BLS also publishes this series anonymously in ten-year windows.
            url = query(meta["feed"] + key, {"startyear": year, "endyear": min(end, year + 9)})
            data = json.loads(fetch("bls-public-" + str(year), url))
            require(data["status"] == "REQUEST_SUCCEEDED", "BLS could not return its registered or public series")
            access = "Public API after BLS declined the registered request"
        series, = data["Results"]["series"]
        require(series["seriesID"] == key, "Unexpected BLS series")
        for item in series["data"]:
            if item["period"] == "M13":
                continue
            require(re.fullmatch(r"M(0[1-9]|1[0-2])", item["period"]) and year <= int(item["year"]) <= min(end, year+9),
                    "Unexpected BLS reporting period")
            if str(item["value"]).strip() in ("-", "–", "--", "", "N/A"):
                continue
            value = float(item["value"])
            require(0 <= value <= 100, "Invalid participation percentage")
            footnotes = [n["text"] for n in item.get("footnotes", []) if n.get("text")]
            yield item["year"] + "-" + item["period"][1:], reading(meta, key, value, " · ".join([key, *footnotes]), access=access)


def eia(meta, fetch):
    params = {"frequency": "monthly", "data[0]": "price", "facets[sectorid][]": "RES",
              "facets[stateid][]": list(meta["labels"]), "start": str(meta["start_year"]) + "-01",
              "sort[0][column]": "period", "sort[0][direction]": "asc", "length": 5000}
    data = response(meta, fetch, "eia-prices", query(meta["feed"], params))["response"]
    require(len(data["data"]) == int(data["total"]) > 0, "Incomplete EIA price response")
    for item in data["data"]:
        require(str(item["sectorid"]).strip().upper() == "RES" and item["stateid"] in meta["labels"],
                "EIA returned a different state or sector selection")
        unit = re.sub(r"[\s-]", "", item["price-units"].lower())
        require(unit in {"centsperkilowatthour", "centsperkwh", "cents/kwh", "cents/kilowatthour", "¢/kwh"},
                "Review EIA residential price unit")
        if item["price"] is not None:
            yield item["period"], reading(meta, item["stateid"], float(item["price"]), "Residential sector · EIA retail sales")


def bea(meta, fetch):
    params = {"method": "GetData", "datasetname": "NIPA", "TableName": "T10105", "Frequency": "A", "Year": "X", "ResultFormat": "JSON"}
    data = response(meta, fetch, "bea-gdp", query(meta["feed"], params))["BEAAPI"]["Results"]["Data"]
    for item in data:
        if str(item["LineNumber"]) != "1" or int(item["TimePeriod"]) < meta["start_year"]:
            continue
        require(item["LineDescription"].strip().lower() == "gross domestic product" and str(item["UNIT_MULT"]) == "6"
                and item["CL_UNIT"].lower() in ("level","millions of dollars"), "Review BEA GDP line or units")
        value = Decimal(str(item["DataValue"]).replace(",", "")) / 1000
        yield item["TimePeriod"], reading(meta, "gdp", float(value), "NIPA table 1.1.5 · line 1 · millions of current dollars divided by 1,000")


def usda(meta, fetch):
    for state in meta["labels"]:
        params = {"source_desc": "SURVEY", "commodity_desc": "CORN", "agg_level_desc": "STATE", "state_alpha": state,
                  "freq_desc": "ANNUAL", "reference_period_desc": "YEAR", "domain_desc": "TOTAL", "year__GE": meta["start_year"],
                  "short_desc": "CORN, GRAIN - PRODUCTION, MEASURED IN BU", "format": "JSON"}
        items = response(meta, fetch, "corn-" + state, query(meta["feed"], params))["data"]
        require(0 < len(items) < 50000, "Missing or truncated Quick Stats selection")
        for item in items:
            require(item["state_alpha"] == state and item["unit_desc"] == "BU" and
                    item["short_desc"] == params["short_desc"] and item["domain_desc"] == "TOTAL", "Unexpected USDA series")
            value = item["Value"].replace(",", "").strip()
            if value.startswith("("):
                continue
            require(value.isdigit(), "Unexpected USDA production value")
            yield str(item["year"]), reading(meta, state, int(value), "USDA NASS · survey · annual grain production · bushels")


def openfda(meta, fetch):
    end = datetime.now(timezone.utc).year
    for year in range(meta["start_year"], end):
        params = {"search": f"report_date:[{year}0101 TO {year}1231]", "count": "classification.exact", "limit": 100}
        url = query(meta["feed"], params)
        data = response(meta, fetch, "fda-" + str(year), url)
        counts = {r["term"]: int(r["count"]) for r in data["results"]}
        require(len(counts) == len(data["results"]) < 100 and all(v >= 0 for v in counts.values()), "Incomplete FDA classification counts")
        for key, label in meta["labels"].items():
            yield str(year), reading(meta, key, counts.get(label, 0), f"FDA report date in {year} · enforcement records classified {label}", url)


def geonames(meta, fetch):
    day = datetime.now(timezone.utc).date().isoformat()
    for code in meta["labels"]:
        url = query(meta["feed"], {"country": code, "featureClass": "P", "maxRows": 1})
        data = response(meta, fetch, "geonames-" + code, url)
        count = data["totalResultsCount"]
        require(type(count) is int and count > 0 and len(data["geonames"]) == 1
                and data["geonames"][0]["countryCode"] == code, "Incomplete GeoNames result")
        yield day, reading(meta, code, count, f"Feature class P · {code} · catalogue count on {day}")


def unpopulation(meta, fetch):
    info, = json.loads(fetch("un-life-indicator", meta["catalogue"]))
    require(info["id"] == 61 and info["sourceYear"] == 2024 and info["unitShortLabel"] == "years"
            and info["defaultSexId"] == 3 and info["defaultVariantId"] == 4, "Review UN indicator or WPP revision")
    places = json.loads(fetch("un-country-ids", "https://population.un.org/dataportalapi/api/v1/locations/"
                              + ",".join(meta["labels"]) + "?format=json"))
    location_ids = {v["iso3"]: int(v["id"]) for v in places}
    require(meta["labels"].keys() == location_ids.keys(), "Incomplete UN country dictionary")
    for key in meta["labels"]:
        url = f"{meta['feed']}/{location_ids[key]}/start/{meta['start_year']}/end/{meta['end_year']}"
        result = response(meta, fetch, "un-life-" + key, query(url, {"pageSize": 100, "format": "json"}))
        items = result if isinstance(result, list) else result["data"]
        seen = set()
        for item in items:
            if int(item["sexId"]) != 3:
                continue
            year = int(item["timeLabel"])
            require(item["iso3"] == key and int(item["indicatorId"]) == 61 and int(item["sexId"]) == 3
                    and int(item["variantId"]) == 4 and int(item["sourceId"]) == info["sourceId"]
                    and year not in seen and 0 < float(item["value"]) < 125, "Unexpected UN life expectancy series")
            seen.add(year)
            yield str(year), reading(meta, key, float(item["value"]), "WPP 2024 · both sexes · life expectancy at birth · " + key)
        require(seen == set(range(meta["start_year"], meta["end_year"] + 1)), "Incomplete historical WPP series")


def aqs(meta, fetch):
    for year in range(meta["start_year"], datetime.now(timezone.utc).year):
        params = {"param":"88101", "state":"53", "county":"033", "site":"0080",
                  "bdate":f"{year}0101", "edate":f"{year}1231"}
        data = response(meta, fetch, "aqs-" + str(year), query(meta["feed"], params))
        header, = data["Header"]
        if header["status"] == "No data matched your selection":
            continue
        require(header["status"] == "Success" and int(header["rows"]) == len(data["Data"]), "Incomplete EPA AQS response")
        candidates = [r for r in data["Data"] if str(r["poc"]) == "1" and r["sample_duration"] == "24 HOUR"
                      and r["pollutant_standard"] == "PM25 Annual 2012"
                      and r["event_type"] in ("No Events", "Events Included")]
        if not candidates:
            continue
        item, = candidates
        require(item["parameter_code"] == "88101" and str(item["site_number"]).zfill(4) == "0080"
                and int(item["year"]) == year and item["units_of_measure"].lower().startswith("micrograms/cubic meter"),
                "Unexpected Seattle monitor series or unit")
        yield str(year), reading(meta, "pm25", float(item["arithmetic_mean"]),
                                 f"POC 1 · 24-hour samples · {item['event_type']} · {item['observation_count']} observations",
                                 sample_count=int(item["observation_count"]))


def dol(meta, fetch):
    day = datetime.now(timezone.utc).date().isoformat()
    for series, endpoint in meta["tables"].items():
        url = meta["feed"] + "/" + endpoint + "/csv/metadata"
        raw = fetch("dol-schema-" + series, url, credential="dol").decode("utf-8-sig")
        parsed = csv.reader(io.StringIO(raw))
        cols = next(parsed, [])
        require(len(cols) >= 2 and len(set(cols)) == len(cols) and all(c.strip() for c in cols),
                "Unexpected DOL metadata columns")
        rows = [r for r in parsed if r]
        require(0 < len(rows) < 1000 and all(len(r) == len(cols) for r in rows)
                and len(set(map(tuple, rows))) == len(rows), "Incomplete DOL field dictionary")
        yield day, reading(meta, series, len(rows), "Published dictionary fields · " + endpoint, url)


def comtrade(meta, fetch):
    current = datetime.now(timezone.utc).year
    partners = {"0", *meta["labels"]}
    # A single registered call can select several reporting periods, in addition to partners.
    for start in range(meta["start_year"], current, 5):
        years = list(range(start, min(start + 5, current)))
        params = {"reporterCode": 124, "period": ",".join(map(str, years)), "cmdCode": "TOTAL", "flowCode": "X",
                  "partnerCode": ",".join(sorted(partners, key=int)), "partner2Code": 0,
                  "customsCode": "C00", "motCode": 0, "maxRecords": len(partners)*len(years)+1}
        data = response(meta, fetch, "comtrade-" + str(start), query(meta["feed"], params))
        require(not data.get("error") and len(data["data"]) == int(data["count"]) < params["maxRecords"],
                "Incomplete Comtrade partner selection")
        grouped = {year: {} for year in years}
        for entry in data["data"]:
            year, partner = int(entry["period"]), str(entry["partnerCode"])
            require(year in grouped and partner in partners and partner not in grouped[year] and
                    int(entry["reporterCode"]) == 124 and entry["cmdCode"] == "TOTAL" and entry["flowCode"] == "X"
                    and int(entry["partner2Code"]) == 0 and entry["customsCode"] == "C00" and int(entry["motCode"]) == 0,
                    "Unexpected Comtrade dimensions")
            grouped[year][partner] = (Decimal(str(entry["primaryValue"])), entry["classificationCode"])
        for year, entries in grouped.items():
            if not entries and year == current-1:
                continue
            require(entries.keys() == partners, "Incomplete Comtrade partner selection")
            world = entries["0"][0]
            revisions = {rev for _, rev in entries.values()}
            require(world > 0 and all(0 <= v <= world for v,_ in entries.values()) and len(revisions) == 1,
                    "Invalid trade denominator or release")
            revision, = revisions
            for partner in meta["labels"]:
                pct = round(100 * entries[partner][0] / world, 4)
                yield str(year), reading(meta, partner, float(pct),
                                         f"Canadian merchandise exports · partner {partner} / world total · HS {revision}",
                                         hs_revision=revision, reporter_m49="124", partner_m49=partner)


READERS = {"comtrade": comtrade, "unpopulation": unpopulation, "epa": aqs, "dol": dol, "census": census, "datacommons": datacommons, "openaq": openaq, "bls": bls, "eia": eia,
           "bea": bea, "usda": usda, "openfda": openfda, "geonames": geonames}


def records(meta, fetch):
    yield from READERS[meta["credential_provider"]](meta, fetch)
