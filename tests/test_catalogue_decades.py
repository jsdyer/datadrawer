import json
from pathlib import Path
import sys
import unittest
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.catalogue_decades import records, openlibrary


class CatalogueDecades(unittest.TestCase):
    def test_recordless_digitalnz_search(self):
        meta = read(DATA / "nzdecades/about.json")
        seen = []
        def fetch(key, url):
            parsed = urlsplit(url)
            self.assertEqual((parsed.scheme, parsed.netloc, parsed.path),
                             ("https", "api.digitalnz.org", "/v3/records.json"))
            name = key.removeprefix("nz-decades-")
            self.assertEqual(parse_qs(parsed.query), {
                "and[category]": [meta["categories"][name]], "facets": ["decade"],
                "facets_per_page": ["150"], "per_page": ["0"]})
            seen.append(name)
            return json.dumps({"search": {"results": [], "per_page": 0, "request_url": url,
                "result_count": 10000, "facets": {"decade": {str(y): y - 1850
                    for y in range(1850, 2030, 10)}}}})
        rows = list(records(meta, fetch))
        self.assertEqual(seen, ["images", "newspapers"])
        self.assertEqual(len(rows), 34)
        self.assertEqual({(int(y), r["id"], r["value"]) for y, r in rows},
                         {(y, k, y-1850) for y in range(1850, 2020, 10) for k in seen})
        self.assertTrue(all(set(r) == {"id", "name", "value", "detail", "source"} for _, r in rows))

    def test_digitalnz_rejects_partial_captures_and_changed_queries(self):
        meta = read(DATA / "nzdecades/about.json")
        counts = {str(y): 42 for y in range(1850, 2020, 10)}
        good = dict(results=[], per_page=0, result_count=2000, facets={"decade": counts})
        missing = dict(counts)
        del missing["2010"]
        for bad in [dict(results=[{}]), dict(results=None), dict(per_page=1),
                    dict(request_url="https://digitalnz.org/"), dict(result_count=True),
                    dict(facets={"decade": missing})] + [
                dict(facets={"decade": dict(counts, **{"1960": x})})
                for x in [None, -1, False, 1.25, "7", 2001]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                # Never return one category when the second response is malformed.
                next(records(meta, lambda k, _: json.dumps({"search": good if k.endswith("images") else good | bad})))
        for invalid in [{"first_decade": 1840}, {"last_decade": 2020},
                        {"categories": {"images": "Images"}}, {"feed": meta["feed"] + "?key=invalid"}]:
            with self.assertRaises(ValueError):
                list(records(meta | invalid, lambda *_: self.fail("Unexpected request")))

    def test_both_saved_categories_and_original_chart_link(self):
        d = read(DATA / "status.json")["drawers"]["nzdecades"]
        self.assertEqual((d["periods"], d["rows"], d["minutes"]), (17, 34, 43200))
        self.assertEqual(d["publisher"], "DigitalNZ, National Library of New Zealand")
        cfg = read(DATA.parent / "stories.json")
        self.assertEqual(cfg["publicSources"]["nzdecades"], d["url"])
        self.assertEqual({c["id"]: c["slug"] for c in cfg["stories"] if c["k"] == d["id"]},
                         {"images": "new-zealand-catalogue-decades", "newspapers": "new-zealand-newspapers-decades"})
        folder = DATA / "nzdecades"
        for y in range(1850, 2020, 10):
            editions = read(folder / f"{y}s.json")
            self.assertEqual(editions[0]["observed"][:10], "2026-12-11")
            self.assertIn("2026-12-18", [e["observed"][:10] for e in editions])
            for edition in editions:
                self.assertEqual([r["id"] for r in edition["rows"]], ["images", "newspapers"])
                for r in edition["rows"]:
                    self.assertEqual(set(r), {"id", "name", "value", "source", "detail"})
                    self.assertEqual(parse_qs(urlsplit(r["source"]).query)["per_page"], ["0"])

    def test_distinct_years_and_missing_work(self):
        meta = read(DATA / "anneeditions/about.json")
        meta.update(last_decade=1920)
        works = [{"key": "/works/"+k, "publish_year": [1890, first, first, 1925]} for k,first in meta["works"].items()]
        def fetch(*args):
            return json.dumps({"docs": works, "numFound": len(works), "numFoundExact": True})
        rows = {(y, r["id"]): r["value"] for y,r in openlibrary(meta, fetch)}
        self.assertEqual(rows["1900","OL77746W"], 1)
        self.assertEqual(rows["1910","OL77746W"], 0)
        self.assertNotIn(("1910","OL77781W"), rows)
        works.pop()
        with self.assertRaisesRegex(ValueError, "selection"):
            list(openlibrary(meta, fetch))
