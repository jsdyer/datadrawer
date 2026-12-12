import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.catalogue_decades import records, openlibrary


class CatalogueDecades(unittest.TestCase):
    def test_retired_catalogue_has_no_collector_or_public_copy(self):
        self.assertFalse((DATA / "nzdecades").exists())
        self.assertNotIn("nzdecades", read(DATA / "status.json")["drawers"])
        with self.assertRaises(KeyError):
            list(records({"id": "nzdecades"}, lambda *args: self.fail("Unexpected request")))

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
