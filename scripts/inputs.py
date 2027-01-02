"""Inventory the connections actually used by the collectors, independently of credit."""

from collections import Counter
from drawers.global_series import commons_url
from urllib.parse import urlsplit, parse_qsl
from archive import read, save

# A service is a named provider interface, not an observation, URL or credential.
# Catalogue lookups count even when they lead to CSV files. Fixed file exports
# (including fixed Socrata downloads) stay under files.
SERVICES = {
    "City of Cape Town Open Data catalogue (ArcGIS)": "capedams",
    "Banco Central do Brasil Pix Open Data (Olinda)": "brazilpix",
    "Bank of Canada Valet": "boc",
    "CMS Medicare Data API": "medicare",
    "CMS Open Payments catalogue": "openpayments",
    "NHS England statistics publication directory": "nhsrtt englandae",
    "NHTSA Vehicle Recalls API": "usmodelrecalls",
    "EPA Envirofacts TRI basic data downloads": "tristates",
    "Canada Open Government (CKAN)": "jobbank provincialland standards publicjobs cropmaps castudypermits chsareas cerincidents canrecallupdates federalworkforce cafcreports pspchistory crtcradio npriprovince chinmuseums tcvehiclefile canmethanol",
    "Health Canada Drug Product Database": "dinmarketdates",
    "CHIN and AASLH Nomenclature SPARQL": "chinclasses",
    "Crossref REST API": "crossrefjournals",
    "EPA ECHO Water Pollutant Loading Tool": "echowater",
    "OONI measurement aggregation": "oonivolume",
    "Agriculture Canada crop imagery (ArcGIS)": "cropmaps",
    "BC Data Catalogue (CKAN)": "bcsnow bclibvisits",
    "Statistics Canada Web Data Service": "cacsi cahealthspend studyenrol",
    "CPSC Recalls API": "cpscrecalls",
    "Grants.gov Opportunity Search": "artsgrants",
    "ADMIRALTY Marine Data Portal (ArcGIS)": "ukrouteing",
    "WHO FluNet public xMart": "flunetcanada",
    "DOE OSTI.GOV Records API": "ostiwaves",
    "Toronto Police Open Data (ArcGIS)": "torontocsi",
    "UK Police Data API": "uksearches",
    "CMS Medicaid data catalogue": "wamedicaid",
    "NOAA ENC Direct to GIS (ArcGIS)": "encsource",
    "NOAA Historical Chart Catalogue search": "noaacharts",
    "GLEIF LEI API": "leiregistrations",
    "Ontario Data Catalogue (CKAN)": "ontariomonths",
    "CIRA dropped domains": "dropday",
    "Vancouver Open Data Explore": "licences vanpermits",
    "Victoria parkade feed": "parkingspaces",
    "Halifax Open Data (ArcGIS)": "halifax",
    "Environment Canada GeoMet (OGC)": "freezing",
    "Natural Resources Canada TRX": "landmotion",
    "Natural Resources Canada elevation profiles": "terrainlines",
    "Canadian Astronomy Data Centre (TAP)": "telescopeweek",
    "NASA Exoplanet Archive (TAP)": "planets",
    "NASA JPL Fireball": "fireballs",
    "Seattle Open Data (Socrata)": "seattle",
    "FCC Open Data (Socrata)": "fcc",
    "US FDIC BankFind": "usfailures bankdoors fdicbalance",
    "ECB Data Portal SDMX": "eurohicp",
    "BGS earthquake GeoRSS": "bgsquakes",
    "mySociety publications (WordPress REST)": "wdtkmilestones",
    "US National Transit Database (Socrata)": "transitmodes",
    "US National Transit Map catalogue": "seattleroutes",
    "CAIDA AS Rank": "routegrowth",
    "Google Open Source Insights (deps.dev)": "releasecalendar",
    "US CFPB complaints": "uscomplaints cfpbnorthwest",
    "US Treasury Fiscal Data": "usdebt treasuryrates",
    "Eurostat dissemination": "euenergy leavinghome euaviation",
    "OECD SDMX Data Explorer": "oecdhours",
    "TED Search API": "tednotices",
    "Home Affairs FOI disclosure list": "audisclosures",
    "US Treasury USAspending": "usagencies",
    "UK Office for National Statistics time series": "onlinesales",
    "Open-Meteo Historical Weather": "hotdays",
    "IMF DataMapper": "inflation realgrowth",
    "UN Statistics Division SDG API": "waterstress researchshare youthwork signal4 signal5",
    "UN System Data Commons": "researchers uniondensity disasterimpact",
    "WHO Global Health Observatory (OData)": "healthyears",
    "UNHCR Refugee Population Statistics": "displacement",
    "OpenAlex Works": "papertitles",
    "Google Books Ngram JSON": "wordhistory",
}
FILES = set(
    "dayminutes socialtime railfreight wastedisposal wastediversion wasteearlier wastesectors cametals camineraltrade onbuildingenergy onbuildingghg debtservice caemissions ".split() +
    (
        "pwtoutput pwtlabour pwtliving cahousing carents cavacancy cawages nsboardings nsroomnights nscruise nsvisits "
        "localcpi jmasakura usrecallcamp asicshorts npideactivations pop bcmun tpl loans cards temp co2 sun ustemp usrain move cal cstation eia gb gblocal "
        "honey maple ns nsbirth drivein movies music radio sam tapes tv particles lakeice pantry "
        "hadcet islands ozone sown moonlight fremont dayclock gdprevisions solarplaces solarradio phmsaincidents atlanticseasons ipedsheadcounts "
        "webweight usfood mapanchors websize webprotocol webfetch weblanguages areacodes netnumbers gbroaddeaths gbvehicles ukgamingduty eeaindustry eucncodes imlsvisits"
    ).split()
)
PAGES = set("measures uswaterfreight asrsintake asrssamples checkpointtime eclipse usnotes gaobids firecost ukcomplaints oshainspections federalturnout".split())
COPIES = set(
    (
        "webeditions webcookies webdomains ports radar mergers outages petitions streets glow scititles medtitles routetables "
        "springdates campdays fraserpeaks clocks christmassnow parkcounts petlicences fees grocer localmovements canolashare cordisstarts uslobbyreports"
    ).split()
)
ALIASES = {
    "internet": "ITU",
    "phones": "ITU",
    "mobile": "ITU",
    "broadband": "ITU",
    "infantmortality": "UNICEF UN IGME",
    "air": "ICAO",
    "forest": "FAO",
    "rail": "UIC OECD",
    "visitors": "UN Tourism",
    "researchshare": "UIS",
    "youthwork": "ILOSTAT",
    "fireballs": "CNEOS",
}
SPECIAL = {
    "hotdays": "https://archive-api.open-meteo.com/v1/archive",
    "usagencies": "https://api.usaspending.gov/api/v2/agency/080/budgetary_resources/",
    "onlinesales": "https://www.ons.gov.uk/businessindustryandtrade/retailindustry/timeseries/ms6y/drsi/data",
    "releasecalendar": "https://api.deps.dev/v3/systems/",
    "dropday": "https://api.ca.fury.ca/api/tbr/lastSessionResults",
    "licences": "https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/business-licences/records",
    "parkingspaces": "https://fn-dbpkdta-g5is5uz3rgyo2.azurewebsites.net/api/GetParkadesData",
    "ports": "https://coolcode.ca/ix-ledger/data/vanix-history.json",
}
AG = "https://agriculture.canada.ca/imagery-images/rest/services/annual_crop_inventory?f=json"



# Geography follows the observations. A publisher's headquarters can be elsewhere.
COVERAGE = {
    "Canada": (
        "cahousing carents cavacancy cawages nsboardings nsroomnights nscruise nsvisits "
        "checkpointtime dropday jobbank licences parkingspaces provincialland webeditions pop bcmun "
        "vanpermits tpl loans cards boc halifax move cal cstation honey maple ns nsbirth drivein "
        "movies music radio sam tapes tv webcookies webdomains standards publicjobs particles ports "
        "swim courses radar mergers outages petitions streets pantry glow islands christmassnow perimeter "
        "sown parkcounts petlicences fees grocer ontariomonths bcsnow cropmaps dayclock freezing "
        "gdprevisions landmotion papertitles solarplaces solarradio terrainlines"
    ),
    "United States": (
        "co2 ustemp usrain eia factory usjobs yieldgap useggs usgas usstarts uswomen uscoffee "
        "uspower ushours usemployed seattle usnotes fremont usfailures usfood uscomplaints usdebt "
        "treasuryrates fcc gaobids bankdoors firecost transitmodes seattleroutes usagencies uspatents "
        "medicare openpayments oshainspections fcastats farareports"
    ),
    "United Kingdom": "gb gblocal hadcet ukcomplaints onlinesales nhsrtt",
    "Europe": "euenergy leavinghome",
    "Cross-country / worldwide": (
        "pwtoutput pwtlabour pwtliving "
        "internet lifecsv renew temp mobile fertility air forest rail visitors lakeice phones broadband "
        "mapanchors clocks loonie worldpop poweraccess inflation realgrowth urban infantmortality waterstress "
        "displacement healthyears homiciderate dptcoverage importtariffs seaparks researchshare youthwork "
        "signal4 signal5 researchers uniondensity disasterimpact areacodes hotdays"
    ),
    "Antarctica": "ozone",
    "Space / other non-geographic": (
        "sun eclipse rackrates planets moonlight telescopeweek webweight wordhistory websize "
        "webprotocol webfetch weblanguages fireballs orbitpace netnumbers routegrowth releasecalendar"
    ),
}
REGION = {key: region for region, keys in COVERAGE.items() for key in keys.split()}

# Federal publishers already represented in older collection manifests.
FEDERAL_PUBLISHERS = (
    "Agriculture and Agri-Food Canada", "Bank of Canada", "Canada Energy Regulator",
    "Canadian Air Transport Security Authority", "Competition Bureau Canada", "Dominion Bureau of Statistics",
    "Employment and Social Development Canada", "Environment and Climate Change Canada",
    "Fisheries and Oceans Canada", "House of Commons of Canada",
    "Immigration, Refugees and Citizenship Canada", "Natural Resources Canada", "Parks Canada",
    "Public Service Commission of Canada", "Statistics Canada", "Treasury Board of Canada Secretariat",
)


def scope(key, meta):
    region = meta.get("region") or REGION.get(key)
    if not region:
        raise ValueError(f"Choose a geographic scope for {key}")
    return region


def safe(url):
    parts = urlsplit(url)
    private = {
        "key",
        "token",
        "access_token",
        "api_key",
        "apikey",
        "app_token",
        "$$app_token",
        "signature",
        "username", "userid", "email", "x-api-key", "registrationkey",
    }
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.username
        or parts.password
        or any(k.lower() in private for k, _ in parse_qsl(parts.query, keep_blank_values=True))
    ):
        raise ValueError("Use an anonymous public source link")
    return url


def classify(k, d):
    if d.get("sources"):
        links = {}
        for source in d["sources"]:
            links.setdefault(source["service"], source["url"])
        return "open", links
    if d.get("api_access") in {"open", "key"}:
        request = d["request"]
        return d["api_access"], {request["service"]: request["url"]}
    services = [name for name, keys in SERVICES.items() if k in keys.split()]
    url = SPECIAL.get(k, d.get("feed") or d["url"])
    if k in ("jobbank", "provincialland", "standards", "publicjobs"):
        url = "https://open.canada.ca/data/api/3/action/package_show?id=" + d["url"].split("/")[-1]
    if d.get("indicator") and urlsplit(url).hostname == "api.worldbank.org":
        services.append("World Bank Indicators")
    if d.get("reader") == "economy":
        return "file", {"Published file": url}
    if d.get("format") == "commons":
        url = commons_url(d)
    if services:
        return "open", {s: AG if s.startswith("Agriculture Canada") else url for s in services}
    if d.get("figures_sha256") and d.get("exports"):
        return "copy", {"CoolCode collection": url}
    if d.get("adapter") == "reviewed":
        return "review", {"Reviewed record": d["url"]}
    if k in COPIES:
        return "copy", {"CoolCode collection": url}
    if k in PAGES:
        return "page", {"Publisher page": url}
    if k in FILES:
        if k == "eucncodes":
            url = d["editions"][max(d["editions"])]
        return "file", {"Published file": url}
    raise ValueError(f"Classify the actual collection method for {k} in scripts/inputs.py")


def inventory(drawers, cards):
    counts = Counter(c["k"] for c in cards)
    result = {}
    for k, d in sorted(drawers.items()):
        kind, links = classify(k, d)
        result[k] = dict(
            region=scope(k, d),
            method=kind,
            links={s: safe(url) for s, url in links.items()},
            aliases=ALIASES.get(k, ""),
            charts=counts[k],
            collection=d["name"],
            publisher=d["publisher"],
            source=safe(d["url"]),
            terms=d["terms"],
            licence=safe(d["licence"]),
            checked=d.get("checked"),
            attempted=d.get("attempted"),
            incomplete=bool(d.get("errors")),
            first=d.get("first"),
            last=d.get("last"),
            minutes=None if kind == "review" else d["minutes"],
            archive="?drawer=" + k + "#explore",
            pictures="?group=" + k,
        )
        if d.get("sources"):
            providers = result[k]["providers"] = {}
            for s in d["sources"]:
                provider = providers.setdefault(s["service"], dict(
                    source=safe(s["source"]), terms=s["terms"],
                    licence=safe(s["licence"]), kind=s.get("kind", "api")))
                if k == "asiaprices" and s["key"] == "ph":
                    provider["request"] = dict(service=s["service"], method="POST", url=safe(s["url"]),
                                               documentation=safe(s["source"]), access="No key", selection=s["selection"])
                if s.get("key") in {"is", "fi", "ee"} and k == "nordicbirths":
                    from drawers.nordic import query
                    provider["request"] = dict(service=s["service"], method="POST", url=safe(s["url"]),
                                               documentation=safe(s["source"]), body=query(s["key"]),
                                               access="No key", selection=d["name"])
                if links[s["service"]] != s["url"]:
                    provider.setdefault("additional_requests", []).append(dict(
                        name=s["service"], method=s.get("method", "GET"), url=safe(s["url"]),
                        documentation=safe(s["source"]), selection=s.get("selection", d["name"])))
        if d.get("checked_access"):
            result[k]["checked_access"] = d["checked_access"]
        if "request" in d:
            spec = d["request"]
            if spec["service"] not in links or spec["method"] not in {"GET", "POST"}:
                raise ValueError(f"Request does not match the registered service for {k}")
            if set(spec.get("headers", {})) - {"Accept"}:
                raise ValueError(f"Only publish the response format header for {k}")
            result[k]["request"] = dict(spec, url=safe(spec["url"]), documentation=safe(spec["documentation"]))
            result[k]["links"][spec["service"]] = safe(spec["url"])
        agencies = list(d.get("federal_agencies", []))
        if not agencies:
            agencies = [name for name in FEDERAL_PUBLISHERS if d["publisher"].startswith(name)]
        if k == "telescopeweek":
            agencies = ["National Research Council Canada"]
        if agencies:
            result[k]["federal_agencies"] = sorted(set(agencies))
        if d.get("additional_requests"):
            steps = []
            for spec in d["additional_requests"]:
                if spec["method"] not in {"GET", "POST"} or not spec["name"] or not spec["selection"]:
                    raise ValueError(f"Incomplete request step for {k}")
                steps.append(dict(spec, url=safe(spec["url"]), documentation=safe(spec["documentation"])))
            result[k]["additional_requests"] = steps
        if d.get("connections"):
            connections = []
            for c in d["connections"]:
                url = safe(c["url"])
                if (url != "https://coolcode.ca/" + c["tool"] + "/" or not c["fields"]
                        or not all(c.get(field) for field in ("title", "status", "use", "limit"))):
                    raise ValueError(f"Incomplete tool connection for {k}")
                connections.append(dict(c, url=url))
            result[k]["connections"] = connections
    return result


def api_register(directory, guides):
    services = {}
    awaiting = []
    for key, item in directory.items():
        if item["method"] not in {"open", "key"}:
            continue
        for name, url in item["links"].items():
            collection = dict(id=key, name=item["collection"], region=item["region"], url=url,
                              source=item["source"], terms=item["terms"], licence=item["licence"])
            if name in item.get("providers", {}):
                collection.update(item["providers"][name])
            if item.get("request", {}).get("service") == name:
                collection["request"] = item["request"]
            for field in ("additional_requests", "connections", "federal_agencies", "checked_access", "checked", "first", "last", "archive"):
                if item.get(field):
                    collection[field] = item[field]
            # A reviewed table can supply real rows before an API has passed.
            if item.get("request") and (not item.get("first") or
                                        key == "thaidebt" and not item.get("checked_access")):
                awaiting.append(dict(service=name, **collection))
                continue
            access = item.get("request", {}).get("access") or ("No key" if item["method"] == "open" else "Credentials required")
            entry = services.setdefault(name, dict(name=name, access=access, collections=[]))
            entry["collections"].append(collection)
    candidates = []
    for guide in guides:
        if "candidate_api" in guide:
            spec = dict(guide["candidate_api"])
            if "url" in spec:
                spec["url"] = safe(spec["url"])
            if not spec["access"] or any(k not in directory for k in guide["collections"]):
                raise ValueError("Incomplete candidate API registration")
            candidates.append(dict(**spec, name=guide["title"], documentation=safe(guide["url"]),
                                   use=guide["use"], collections=guide["collections"]))
    return {"schema": "coolcode.api-register.v1", "active": [services[k] for k in sorted(services)],
            "awaiting_first_capture": awaiting, "candidates": sorted(candidates, key=lambda item: item["name"])}


def generate(stage):
    status = stage / "data/status.json"
    if status.exists():
        cards = read(stage / "feed/index.json", {"cards": []})["cards"]
        drawers = read(status)["drawers"]
        directory = inventory(drawers, cards)
        for key, d in drawers.items():
            if (d.get("reader") == "overseas" and d.get("table")) or key in (
                    "bclibvisits", "castudypermits", "chsareas", "imlsvisits", "wamedicaid",
                    "phmsaincidents", "cerincidents", "atlanticseasons", "ipedsheadcounts",
                    "canrecallupdates", "federalworkforce", "cafcreports", "pspchistory", "crtcradio",
                    "npriprovince", "canmethanol", "npideactivations", "englandae", "uswaterfreight", "asicshorts", "capedams"):
                folder = stage / "data" / key
                latest = read(folder / "index.json")["latest"][d["last"]]
                edition, = [e for e in read(folder / latest["file"]) if e["hash"] == latest["hash"]]
                directory[key]["file"] = safe(edition["rows"][0]["source"])
        save(stage / "data/inputs.json", directory)
        agencies = {}
        for key, item in directory.items():
            for agency in item.get("federal_agencies", []):
                agencies.setdefault(agency, []).append(dict(id=key, name=item["collection"], source=item["source"],
                    method=item["method"], charts=item["charts"], links=item["links"], licence=item["licence"]))
        save(stage / "data/canadian-agencies.json", dict(sorted(agencies.items())))
        guides = read(stage / "data/source-guides.json", [])
        register = api_register(directory, guides)
        companions = read(stage / "data/companion-apis.json", [])
        for api in companions:
            safe(api["endpoint"])
            safe(api["view"])
        from registers import publish
        publish(stage, directory, register)
