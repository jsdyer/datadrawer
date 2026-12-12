import json
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.provider_series import eia
from earth_scenes import ASSET, count_at


class NewCharts(unittest.TestCase):
    def test_full_coverage_and_duplicate_page(self):
        first = {"name": ASSET + "/a", "startTime": "2024-01-02T12:00:00Z"}
        last = {"name": ASSET + "/b", "startTime": "2024-03-02T12:00:00Z"}
        def run(second):
            fetch = Mock(side_effect=[{"images": [first], "nextPageToken": "2"}, {"images": [second]}])
            return count_at([-123, 49], date(2024, 1, 1), date(2024, 4, 1), fetch)
        self.assertEqual(run(last), {"2024-01": 1, "2024-02": 0, "2024-03": 1})
        with self.assertRaisesRegex(ValueError, "duplicate"):
            run(first)

    def test_industrial_prices_reject_household_prices(self):
        meta = read(DATA / "industrialpower/about.json")
        row = {"stateid": "WA", "sectorid": "IND", "period": "2024-01",
               "price": "6.54", "price-units": "cents per kilowatt-hour"}
        def fetch(name, url, *args, **kw):
            self.assertIn("=IND", url)
            return json.dumps({"response": {"total": 1, "data": [row]}})
        self.assertEqual(list(eia(meta, fetch))[0][1]["value"], 6.54)
        row["sectorid"] = "RES"
        with self.assertRaisesRegex(ValueError, "sector"):
            list(eia(meta, fetch))
