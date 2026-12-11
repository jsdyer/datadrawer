"""Inventory the connections actually used by the collectors, independently of credit."""

from collections import Counter
from drawers.global_series import commons_url
from urllib.parse import urlsplit, parse_qsl
from archive import read, save

# A service is a named provider interface, not an observation, URL or credential.
# Catalogue lookups count even when they lead to CSV files. Fixed file exports
# (including fixed Socrata downloads) stay under files.
SERVICES = {
    "Bank of Canada Valet": "boc",
    "CMS Medicare Data API": "medicare",
    "CMS Open Payments catalogue": "openpayments",
    "NHS England statistics publication directory": "nhsrtt",
    "Canada Open Government (CKAN)": "jobbank provincialland standards publicjobs cropmaps",
    "Agriculture Canada crop imagery (ArcGIS)": "cropmaps",
    "BC Data Catalogue (CKAN)": "bcsnow",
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
    "US FDIC BankFind": "usfailures bankdoors",
    "US National Transit Database (Socrata)": "transitmodes",
    "US National Transit Map catalogue": "seattleroutes",
    "CAIDA AS Rank": "routegrowth",
    "Google Open Source Insights (deps.dev)": "releasecalendar",
    "US CFPB complaints": "uscomplaints",
    "US Treasury Fiscal Data": "usdebt treasuryrates",
    "Eurostat dissemination": "euenergy leavinghome",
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
    (
        "pop bcmun tpl loans cards temp co2 sun ustemp usrain move cal cstation eia gb gblocal "
        "honey maple ns nsbirth drivein movies music radio sam tapes tv particles lakeice pantry "
        "hadcet islands ozone sown moonlight fremont dayclock gdprevisions solarplaces solarradio "
        "webweight usfood mapanchors websize webprotocol webfetch weblanguages areacodes netnumbers"
    ).split()
)
PAGES = set("checkpointtime eclipse usnotes gaobids firecost ukcomplaints oshainspections".split())
COPIES = set(
    (
        "webeditions webcookies webdomains ports radar mergers outages petitions streets glow "
        "clocks christmassnow parkcounts petlicences fees grocer"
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
    "hotdays": "https://open-meteo.com/en/docs/historical-weather-api",
    "usagencies": "https://api.usaspending.gov/api/v2/agency/080/budgetary_resources/",
    "onlinesales": "https://www.ons.gov.uk/businessindustryandtrade/retailindustry/timeseries/ms6y/drsi/data",
    "releasecalendar": "https://docs.deps.dev/api/v3/",
    "dropday": "https://api.ca.fury.ca/api/tbr/lastSessionResults",
    "licences": "https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/business-licences/records",
    "parkingspaces": "https://fn-dbpkdta-g5is5uz3rgyo2.azurewebsites.net/api/GetParkadesData",
    "ports": "https://coolcode.ca/ix-ledger/data/vanix-history.json",
}
AG = "https://agriculture.canada.ca/imagery-images/rest/services/annual_crop_inventory?f=json"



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
    if d.get("adapter") == "reviewed":
        return "review", {"Reviewed record": d["url"]}
    if k in COPIES:
        return "copy", {"CoolCode collection": url}
    if k in PAGES:
        return "page", {"Publisher page": url}
    if k in FILES:
        return "file", {"Published file": url}
    raise ValueError(f"Classify the actual collection method for {k} in scripts/inputs.py")


def inventory(drawers, cards):
    counts = Counter(c["k"] for c in cards)
    result = {}
    for k, d in sorted(drawers.items()):
        kind, links = classify(k, d)
        result[k] = dict(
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
    return result


def generate(stage):
    status = stage / "data/status.json"
    if status.exists():
        cards = read(stage / "feed/index.json", {"cards": []})["cards"]
        save(stage / "data/inputs.json", inventory(read(status)["drawers"], cards))
