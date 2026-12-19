"""Independently check the published numbers, missing values and source selection."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.reviewed import collect_source
from review_canadian_exports import extract, programs, standards


def rows(key):
    meta = read(DATA / key / "about.json")
    return {period: (url, {r["id"]: r["value"] for r in data}, data[0]["detail"])
            for period, url, data, *_ in collect_source(meta, None, None, [])}


class CanadianExports(unittest.TestCase):
    def test_price_and_original_cell(self):
        data = rows("iqaluiteggs")
        self.assertEqual(len(data), 6)
        self.assertEqual(data["2017-01"][1], {"iqaluit": 4.12, "nunavut": 4.20})
        self.assertTrue(data["2013-01"][0].endswith(".xlsx"))
        self.assertIn("F7", data["2013-01"][2])

    def test_hundredths_and_missing_readings(self):
        data = rows("borderstandards")
        self.assertEqual(len(data), 79)
        self.assertEqual(data["2025-08"][1]["douglas"], 86.83)
        self.assertEqual(data["2024-08"][1]["douglas"], 85.75)
        meta = {"labels": {"a": "A"}}
        src = b'{"files":{"standards.csv":{"url":"https://example.org/data"}}}'
        results = list(standards(meta, b'{"months":["1","2"],"ports":[{"name":"A","values":[0,null]}]}', src))
        self.assertEqual([r[2]["a"] for r in results], [0, None])

    def test_target_is_independent_of_monthly_result(self):
        data = rows("ssctarget")
        self.assertEqual(len(data), 91)
        self.assertEqual(data["2019-05"][1], {"monthly": None, "target": 60})
        self.assertEqual(data["2026-10"][1], {"monthly": 44.44, "target": 60})
        self.assertIn("row 349", data["2026-10"][2])

    def test_distinct_dates(self):
        data = rows("bcclosures")
        self.assertEqual(len(data), 20)
        self.assertEqual(data["2021-01"][1], {"closed": 13})
        self.assertEqual(data["2025-01"][1], {"closed": 4})
        self.assertIn("29 dates", data["2010-01"][2])

    def test_program_counts_have_three_gaps_and_no_facility_history(self):
        data = rows("albertaprograms")
        self.assertEqual(len(data), 23)
        self.assertEqual([k for k, r in data.items() if r[1]["programs"] is None],
                         ["2021-07", "2026-01", "2026-04"])
        self.assertEqual(data["2026-07"][1], {"programs": 3087})
        self.assertIn("202609.csv", data["2026-07"][0])
        sample = b'{"editions":[{"month":"2020-12"},{"month":"2026-12","programs":3,"url":"new","rows":14}]}'
        self.assertEqual(list(programs({}, sample))[0][:3], ("2026-10", "new", {"programs": 3}))

    def test_pin_rejects_any_new_export_before_parsing(self):
        meta = read(DATA / "iqaluiteggs" / "about.json")
        with self.assertRaisesRegex(ValueError, "requires review"):
            extract(meta, lambda url: b"revised")


if __name__ == "__main__":
    unittest.main()
