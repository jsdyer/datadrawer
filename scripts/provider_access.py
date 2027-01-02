"""Attach repository credentials only to a named provider's HTTPS endpoint."""
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

# Provider, authorized host, carrier and the repository binding for each field.
ACCESS = {
    "bot": ("gateway.api.bot.or.th", "header", {"Authorization": "BOT_STATS_TOKEN"}),
    "comtrade": ("comtradeapi.un.org", "header", {"Ocp-Apim-Subscription-Key": "UN_COMTRADE_API_KEY"}),
    "unpopulation": ("population.un.org", "bearer", {"Authorization": "UN_POPULATION_TOKEN"}),
    "epa": ("aqs.epa.gov", "query", {"email": "EPA_AQS_EMAIL", "key": "EPA_AQS_API_KEY"}),
    "dol": ("apiprod.dol.gov", "query", {"X-API-KEY": "DOL_DATA_API_KEY"}),
    "openaq": ("api.openaq.org", "header", {"X-API-Key": "OPENAQ_API_KEY"}),
    "census": ("api.census.gov", "query", {"key": "US_CENSUS_API_KEY"}),
    "datacommons": ("api.datacommons.org", "query", {"key": "DATA_COMMONS_API_KEY"}),
    "openalex": ("api.openalex.org", "query", {"api_key": "OPENALEX_API_KEY"}),
    "eia": ("api.eia.gov", "query", {"api_key": "EIA_API_KEY"}),
    "bls": ("api.bls.gov", "body", {"registrationkey": "BLS_REGISTRATION_KEY"}),
    "bea": ("apps.bea.gov", "query", {"UserID": "BEA_API_KEY"}),
    "usda": ("quickstats.nass.usda.gov", "query", {"key": "USDA_NASS_API_KEY"}),
    "openfda": ("api.fda.gov", "query", {"api_key": "DATA_GOV_API_KEY"}),
    "geonames": ("secure.geonames.org", "query", {"username": "GEONAMES_USERNAME"}),
}


class QuotaWait(ValueError):
    def __init__(self, provider, seconds):
        self.retry_after = (datetime.now(timezone.utc) + timedelta(seconds=max(1, seconds))).isoformat(timespec="seconds")
        super().__init__(f"{provider} quota reached. Retry after {self.retry_after}")


class NoCredentialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(provider, url, body=None):
    host, carrier, bindings = ACCESS[provider]
    parts = urlsplit(url)
    if (parts.scheme, parts.netloc) != ("https", host) or parts.fragment:
        raise ValueError("Unexpected destination for " + provider)
    fields = {name: os.getenv(binding, "").strip() for name, binding in bindings.items()}
    if not all(fields.values()):
        raise ValueError("Missing repository credential for " + provider)
    headers = {"Accept": "application/json", "User-Agent": "CoolCode.ca Data Drawer (+https://coolcode.ca/about/)"}
    if carrier == "header":
        headers.update(fields)
    elif carrier == "bearer":
        headers["Authorization"] = "Bearer " + fields["Authorization"]
    elif carrier == "query":
        url += ("&" if parts.query else "?") + urlencode(fields)
    else:
        body = {**body, **fields}
    payload = None
    if body is not None:
        payload = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    if provider in ("epa", "comtrade"):
        time.sleep(5 if provider == "epa" else 2)
    opener = build_opener(NoCredentialRedirect())
    request = Request(url, data=payload, headers=headers)
    for attempt in range(2):
        try:
            with opener.open(request, timeout=35) as response:
                data = response.read(8_000_001)
            break
        except HTTPError as exc:
            if provider != "comtrade" or exc.code != 429:
                raise ValueError(f"{provider} returned HTTP {exc.code}") from None
            after = exc.headers.get("Retry-After", "30")
            if after.isdecimal():
                delay = int(after)
            else:
                try:
                    delay = max(1, int((parsedate_to_datetime(after) - datetime.now(timezone.utc)).total_seconds())+1)
                except (TypeError, ValueError, OverflowError):
                    delay = 30
            if attempt or delay > 90:
                raise QuotaWait("Comtrade", delay) from None
            time.sleep(max(2, delay))
        except (OSError, URLError):
            raise ValueError(provider + " request did not complete") from None
    if not 0 < len(data) <= 8_000_000:
        raise ValueError(provider + " returned an empty or oversized response")
    return data
