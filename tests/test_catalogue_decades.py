import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.catalogue_decades import digitalnz, openlibrary


class CatalogueDecades(unittest.TestCase):
    def test_missing_ranked_facet_is_not_zero(self):
        meta = read(DATA / "nzdecades/about.json")
        meta.update(first_decade=1900, last_decade=1910)
        page = {"search": {"result_count": 4, "results": [], "facets": {"decade": {"1900": 3, "1910": 0}}}}
        fetch = lambda *args: json.dumps(page)
        self.assertEqual([r["value"] for _, r in digitalnz(meta, fetch)], [3, 0, 3, 0])
        del page["search"]["facets"]["decade"]["1910"]
        with self.assertRaisesRegex(ValueError, "decade"):
            list(digitalnz(meta, fetch))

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
