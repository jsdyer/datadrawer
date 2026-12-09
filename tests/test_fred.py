import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from drawers.fred import observations, parse


class Fred(unittest.TestCase):
    def test_matches_dates_before_averaging(self):
        a = parse([("2020-01-01", "2"), ("2020-01-02", "."), ("2020-01-03", "4")])
        b = {"2020-01-01": 3, "2020-01-02": 7}
        self.assertEqual(list(observations("yieldgap", [a, b])), [("2020-01", -1, 1)])

    def test_rejects_duplicates_and_missing(self):
        for data in [[], [("2020-01-01", "NaN")], [("2020-01-01", "2")] * 2]:
            with self.assertRaises(ValueError):
                parse(data)

    def test_monthly_series_preserve_units_and_gaps(self):
        from drawers.fred import SERIES
        for k in ("uscoffee", "uspower", "ushours", "usemployed"):
            self.assertEqual(len(SERIES[k]), 1)
            self.assertEqual(list(observations(k, [{"1990-01-01": .123, "1990-03-01": .145}])), [("1990-01", .123, 1), ("1990-03", .145, 1)])
