import pathlib, sys, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from findings import find


class Discoveries(unittest.TestCase):
    def test_full_series_skips_missing_year_and_uses_latest_tie(self):
        dates = [
            "2000-01",
            "2001-01",
            "2002-01",
            "2004-01",
            "2005-01",
            "2006-01",
            "2007-01",
        ]
        rows = {"a": {0: 0, 1: 2, 2: 1, 3: 100, 4: 99, 6: 100}}
        events = {e[0]: e[2:4] for e in find("x", dates, rows, {}, 12)}
        self.assertEqual(events["high"], [dates[6]] * 2)
        self.assertEqual(events["low"], [dates[0]] * 2)
        self.assertEqual(events["rise"], dates[:2])
        self.assertEqual(events["fall"], dates[3:5])
        self.assertFalse(find("x", dates, rows, {}, 12, True))

    def test_overtake_requires_two_consecutive_complete_dates_and_equal_units(self):
        dates = ["2014-01", "2016-01", "2018-01", "2020-01", "2022-01"]
        a, b = "v1045572999", "v98179223"
        rows = {a: {0: 1, 1: 3, 2: 3, 3: 0, 4: 5}, b: {0: 2, 1: 2, 2: 3, 4: 2}}
        same = {a: "CAD", b: "CAD"}
        crosses = lambda step, units: [
            e for e in find("music", dates, rows, units, step) if e[0] == "cross"
        ]
        self.assertEqual(crosses(24, same), [["cross", a, *dates[:2], 1, 3, b, 2, 2]])
        self.assertFalse(crosses(12, same))
        self.assertFalse(crosses(24, {a: "CAD", b: "copies"}))

    def test_downsampling_cannot_hide_the_biggest_change(self):
        dates = [f"{1800+i}-01" for i in range(200)]
        values = {i: i for i in range(200)}
        values[81] = -8
        rise = next(
            e for e in find("x", dates, {"a": values}, {}, 12) if e[0] == "rise"
        )
        self.assertEqual(rise[2:], [dates[81], dates[82], -8, 82])
