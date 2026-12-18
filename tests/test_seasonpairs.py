from datetime import date, timedelta
from pathlib import Path
import json
import tempfile
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive_integrity import check_replacement
from drawers.seasonpairs import bookings, daily, daylabel, melt, publish, spring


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

    def test_reviewed_neighbour_gap_retains_archive_id_and_excludes_unavailable_pair(self):
        def record(kind, previous):
            return dict(monday="2011-09-05", name="Labour Day", park="Battery", equipment=kind,
                        holiday=dict(days=10, n=20), following=dict(days=10, n=5),
                        previous=dict(days=10, n=previous) if previous else None,
                        adjacent=dict(days=10, n=5+previous) if previous else None)
        total, tent, rv = record("all", 23), record("Tent", 20), record("RV", None)
        doc = dict(rows=[total, tent, rv])
        previous = [r for _, r in bookings(dict(rows=[record("RV", 6)]))]
        updated = [r for _, r in bookings(doc)]
        self.assertEqual(check_replacement(previous, updated, "2011-01"), 1)
        gap, = [r for r in updated if r["id"] == "battery-rv-labour-day"]
        self.assertIsNone(gap["value"])
        self.assertNotIn("pair", gap)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            publish(root, "campdays", {"2011-01": dict(rows=updated)})
            pairs = json.loads((root/"paired/campdays.json").read_text())
            # A measured zero difference remains distinct from missing data.
            self.assertEqual({p[1] for p in pairs}, {"battery-all-labour-day", "battery-tent-labour-day"})
            self.assertTrue(all(p[5] == p[6] for p in pairs))
        # Sufficient counts, missing source rows or an unrelated park cannot
        # turn an unexpected disappearance into a reviewed suppression.
        for invalid in ([record("all", 25), tent, rv], [total, tent],
                        [dict(r, park="Another Park") for r in doc["rows"]]):
            rows = [r for _, r in bookings(dict(rows=invalid))]
            self.assertFalse(any(r["value"] is None for r in rows))
            with self.assertRaisesRegex(ValueError, "missing"):
                check_replacement(previous, rows, "2011-01")

    def test_reviewed_holiday_gap_requires_supporting_totals(self):
        base = dict(monday="2015-08-03", name="Natal Day", park="Boylston",
                    previous=None, following=None, adjacent=None)
        total = dict(base, equipment="all", holiday=dict(days=9, n=11))
        tent = dict(base, equipment="Tent", holiday=dict(days=7, n=7))
        doc = dict(rows=[total, tent])
        (year, item), = bookings(doc)
        self.assertEqual((year, item["id"], item["value"]), (2015, "boylston-rv-natal-day", None))
        total["holiday"]["n"] = 12
        self.assertEqual(list(bookings(doc)), [])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            list(bookings(dict(rows=[total, tent, tent])))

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
