"""Small catalogue queries. Each date denotes the start of a publication decade."""
import json
from urllib.parse import urlencode

from archive import _unique_fields
from drawers.overseas import datapoint


def digitalnz(meta, fetch):
    """Two category totals by decade. Never request, save or republish item records."""
    feed = "https://api.digitalnz.org/v3/records.json"
    if (meta["feed"] != feed or meta["categories"] != {"images": "Images", "newspapers": "Newspapers"}
            or (meta["first_decade"], meta["last_decade"]) != (1850, 2010)):
        raise ValueError("DigitalNZ selection exceeds the reviewed scope")
    rows = []
    for key, category in meta["categories"].items():
        query = {"and[category]": category, "facets": "decade", "facets_per_page": 150, "per_page": 0}
        url = feed + "?" + urlencode(query)
        result = json.loads(fetch("nz-decades-" + key, url), object_pairs_hook=_unique_fields)["search"]
        counts = result["facets"]["decade"]
        total = result["result_count"]
        if (type(total) is not int or total <= 0 or result["results"] != [] or not isinstance(counts, dict)
                or result.get("per_page", 0) != 0 or result.get("request_url", url) != url):
            raise ValueError("Unexpected DigitalNZ facet response")
        for year in range(meta["first_decade"], meta["last_decade"] + 1, 10):
            count = counts.get(str(year))
            # An omitted decade in ranked facets does not establish a zero.
            if type(count) is not int or not 0 <= count <= total:
                raise ValueError("Missing or invalid DigitalNZ decade count")
            rows.append((str(year), datapoint(meta, key, count, f"DigitalNZ {category} category, {year}–{year+9}", url)))
    return rows


def openlibrary(meta, fetch):
    works = meta["works"]
    url = meta["feed"] + "?" + urlencode({
        "q": "key:(" + " OR ".join("/works/" + k for k in works) + ")",
        "fields": "key,title,publish_year", "limit": len(works),
    })
    result = json.loads(fetch("openlibrary-work-years", url))
    docs = {d["key"]: d for d in result["docs"]}
    if (result.get("numFoundExact") is not True or result["numFound"] != len(works)
            or len(result["docs"]) != len(works) or set(docs) != {"/works/" + k for k in works}):
        raise ValueError("Incomplete Open Library work selection")
    for key, first_year in works.items():
        doc = docs["/works/" + key]
        years = doc["publish_year"]
        if not years or any(type(year) is not int for year in years) or not any(y >= first_year for y in years):
            raise ValueError("Open Library work has no usable edition years")
        years = set(years)
        for year in range((first_year // 10) * 10, meta["last_decade"] + 1, 10):
            observed = sorted(y for y in years if max(year, first_year) <= y < year + 10)
            detail = ", ".join(map(str, observed)) or "No edition year indexed in this decade"
            yield str(year), datapoint(meta, key, len(observed), detail, "https://openlibrary.org/works/" + key)


def records(meta, fetch):
    reader = {"nzdecades": digitalnz, "anneeditions": openlibrary}[meta["id"]]
    yield from reader(meta, fetch)
