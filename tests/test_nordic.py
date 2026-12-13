"""Offline tests for the international birth-season comparison."""

import calendar
import csv
import io
import sys
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import nordic as n


BASE = ROOT / "web/data/nordicbirths"
META = n.read(BASE / "about.json")
SOURCES = {s["key"]: s for s in META["sources"]}


def cube(axes, values):
    # Reverse key insertion order within each axis, preserving positions.
    return dict(
        id=list(axes), size=[len(values) for values in axes.values()],
        dimension={
            key: {"category": {"index": {x: p for p, x in reversed(list(enumerate(values)))}}}
            for key, values in axes.items()
        },
        value=values,
    )


def export(months):
    csv_data = io.StringIO()
    writer = csv.writer(csv_data)
    writer.writerow(["Country or Area", "Year", "Area", "Month", "Record Type",
                     "Reliability", "Source Year", "Value", "Value Footnotes"])
    for month in months:
        writer.writerow(["Canada", "2028", "Total", month,
                         "Data tabulated by year of occurrence", "Provisional figure",
                         "2029", 100, "42,3"])
    writer.writerows([["footnoteSeqID", "Footnote"], ["42", "Excluding data for Yukon."],
                      ["3", "Rounded for privacy."]])
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("UN.csv", csv_data.getvalue())
    return out.getvalue()


class BirthSeasonTest(unittest.TestCase):
    def test_swedish_change_in_reporting_and_both_sexes(self):
        old = cube(dict(Manad=n.PADDED, Kon=["2", "1"], Tid=["2024"],
                        ContentsCode=["000000NG"]), list(range(1, 25)))
        [(y, counts, _)] = n.px_years(SOURCES["se1"], old)
        self.assertEqual((y, counts), (2024, list(range(3, 48, 4))))
        new = cube(dict(Tid=["2025"], Manad=n.PADDED, Kon=["TotSa"],
                        ContentsCode=["00000878"]), [55] * 12)
        [(y, counts, note)] = n.px_years(SOURCES["se2"], new)
        self.assertEqual((y, counts), (2025, [55] * 12))
        self.assertIn("privacy", note)
        with self.assertRaisesRegex(ValueError, "Unexpected categories"):
            list(n.px_years(SOURCES["se2"], old))

    def test_norwegian_month_major_order_and_bad_cells(self):
        doc = cube(dict(Maaned=n.PADDED, ContentsCode=["Fodte"], Tid=["2023", "2024"]),
                   list(range(1, 25)))
        readings = list(n.px_years(SOURCES["no"], doc))
        self.assertEqual(readings[1][:2], (2024, list(range(2, 25, 2))))
        for values in ([None] * 24, [1] * 23, [1] * 25, [1.2] * 24):
            with self.assertRaises(ValueError):
                list(n.px_years(SOURCES["no"], dict(doc, value=values)))

    def test_iceland_starts_when_only_live_births_are_counted(self):
        doc = cube({"Ár": ["1877", "1878"], "Mánuður": [str(i) for i in n.MONTHS]},
                   list(range(1, 25)))
        [(y, counts, _)] = n.px_years(SOURCES["is"], doc)
        self.assertEqual((y, counts), (1878, list(range(13, 25))))
        for key in ("is", "fi"):
            query = n.query(key)["query"]
            self.assertEqual(query[0]["selection"]["filter"], "all")
            self.assertEqual(len(query[1]["selection"]["values"]), 12)

    def test_un_data_excludes_unknown_and_total_and_preserves_cautions(self):
        months = [calendar.month_name[i] for i in n.MONTHS]
        [(y, counts, note)] = n.canada(export(["Total", "Unknown", *months]))
        self.assertEqual((y, counts), (2028, [100] * 12))
        for label in ("Provisional", "Yukon", "Rounded"):
            self.assertIn(label, note)
        self.assertEqual(list(n.canada(export(months[:11]))), [])
        with self.assertRaisesRegex(ValueError, "Repeated"):
            list(n.canada(export(months + months)))

    def test_same_births_per_day_in_leap_and_non_leap_february(self):
        for year in (1900, 2000, 2024, 2025):
            counts = [7 * calendar.monthrange(year, m)[1] for m in n.MONTHS]
            rows = dict(n.monthly(SOURCES["fi"], year, counts, ""))
            self.assertEqual({r["value"] for r in rows.values()}, {100})
            self.assertEqual(rows[f"{year}-02"]["births"], counts[1])
            self.assertEqual(rows[f"{year}-02"]["annual_births"], sum(counts))

    def test_other_places_cannot_hide_a_lost_canadian_year(self):
        source = dict(SOURCES["no"], minimum_years=1)
        index = {"latest": {"2024-02": {"file": "test", "hash": "old"}}}
        previous = [dict(hash="old", rows=[dict(id="CAN"), dict(id="NOR")])]
        with patch.object(n, "observations", return_value=[(2024, [1] * 12, "")]), \
                patch.object(n, "read", return_value=previous), \
                self.assertRaisesRegex(ValueError, "Missing previously published"):
            list(n.collect_source(dict(id="nordicbirths", sources=[source]), None, index, []))

    def test_archive_has_complete_years_and_coherent_daily_indices(self):
        latest = n.read(BASE / "index.json")["latest"]
        years = {}
        for name in {r["file"] for r in latest.values()}:
            for edition in n.read(BASE / name):
                date = edition["period"]
                if latest[date]["hash"] != edition["hash"]:
                    continue
                for item in edition["rows"]:
                    year, month = map(int, date.split("-"))
                    readings = years.setdefault((item["id"], year), {})
                    self.assertNotIn(month, readings)
                    readings[month] = item
        self.assertEqual({code for code, y in years}, META["labels"].keys())
        self.assertTrue(all(("CAN", 2024) in years and (k, 2024) in years
                            for k in META["labels"]))
        for (_, year), months in years.items():
            self.assertEqual(set(months), set(n.MONTHS))
            total = sum(r["births"] for r in months.values())
            for month, r in months.items():
                self.assertEqual(r["annual_births"], total)
                self.assertEqual(r["days"], calendar.monthrange(year, month)[1])
                expected = 100 * r["births"] * (365 + calendar.isleap(year)) / (r["days"] * total)
                self.assertAlmostEqual(r["value"], expected, delta=0.005001)


if __name__ == "__main__":
    unittest.main()
