from datetime import date, timedelta
from pathlib import Path
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from drawers.seasonpairs import bookings, daily, daylabel, melt, spring


class SeasonPairTests(unittest.TestCase):
    def test_dates_and_minimum(self):
        self.assertEqual(daylabel(60.5), "Feb 29–Mar 01")
        rows = [[2025, 5, 122, 121, 124], [2026, 6, 120.5, 115, 130]]
        doc = dict(minimum=5, edition="2026-08-31", regions=dict(ON="Ontario"),
                   series=[dict(kind="ice", name="Ice off", regions=dict(ON=rows))])
        self.assertEqual([r["value"] for _, r in spring(doc)], [0, -1.5])
        rows[0][1] = 4
        with self.assertRaises(ValueError):
            list(spring(doc))

    def test_missing_weekend(self):
        r = dict(monday="2024-09-02", name="Labour Day", holiday=dict(days=14,n=12),
                 previous=dict(days=5,n=6), following=dict(days=12,n=5), adjacent=None,
                 park="All parks", equipment="all")
        self.assertEqual(list(bookings(dict(rows=[r]))), [])
        r["adjacent"] = dict(days=7,n=11)
        self.assertEqual(next(bookings(dict(rows=[r])))[1]["value"], 7)
        r["following"]["n"] = 4
        with self.assertRaises(ValueError):
            list(bookings(dict(rows=[r])))

    def test_complete_window_first_peak_and_flags(self):
        days = [(date(2023,3,1)+timedelta(days=i)).isoformat() for i in range(153)]
        snow = dict(site=dict(name="Site", mode="Automated station",
                    readings=[[d,None,None, 20 if i in (18,21) else 10, ""] for i,d in enumerate(days)]))
        water = dict(station="08MF005", flags={days[40]:"E"},
                     readings=[[d,100 if i in (40,70) else 50] for i,d in enumerate(days)][::-1])
        peak = next(melt(snow,water))[1]
        self.assertEqual(peak["value"], 22)
        self.assertEqual(peak["pair"][-1], "E")
        with self.assertRaises(ValueError):
            daily(water["readings"]*2)
        water["readings"].pop()
        self.assertFalse(list(melt(snow,water)))
