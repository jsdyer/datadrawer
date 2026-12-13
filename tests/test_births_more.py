"""Validate the calendar and table conventions in BEV3A, RV10 and CBS 83474ENG."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import nordic as n

SOURCES = {s["key"]: s for s in n.read(ROOT / "web/data/nordicbirths/about.json")["sources"]}


def dk(records):
    doc = "BEVÆGELSEV;TID;INDHOLD\r\n" + "".join(f"{r}\r\n" for r in records)
    return list(n.calendar_years(SOURCES["dk"], doc.encode("utf-8-sig")))


def nl(records, **kwargs):
    doc = json.dumps(dict(value=[dict(Periods=k, LiveBirths_2=v) for k, v in records], **kwargs))
    return list(n.calendar_years(SOURCES["nl"], doc))


class AddedBirthsTest(unittest.TestCase):
    def test_denmark_check_movement_and_partial_calendar_year(self):
        year = [f"Livebirths;1901M{m:02};{m}" for m in n.MONTHS]
        [(y, months, _)] = dk([*reversed(year), "Livebirths;1902M01;100"])
        self.assertEqual((y, months), (1901, list(n.MONTHS)))
        for extra in ("Livebirths;1902M02;10", "Deaths;1902M01;100", year[1]):
            with self.assertRaises(ValueError):
                dk([*year, extra])
        with self.assertRaises(ValueError):
            dk([*year[:-1], "Livebirths;1902M01;123"])

    def test_cbs_excludes_annual_totals_and_rejects_unexpected_formats(self):
        year = [(f"1995MM{m:02}", 100 + m) for m in n.MONTHS]
        [(y, months, _)] = nl([*year, ("1995JJ00", 1278)])
        self.assertEqual((y, sum(months)), (1995, 1278))
        for extra in (("1996MM01", None), ("1996MM01", 1.1), ("1996Q101", 42), year[1]):
            with self.assertRaises(ValueError):
                nl([*year, extra])
        with self.assertRaises(ValueError):
            nl(year, **{"odata.nextLink": "more"})

    def test_rv10_month_codes_skip_total_and_keep_missing_years_out(self):
        months = n.query("ee")["query"][1]["selection"]["values"]
        self.assertEqual(months, [str(m + 1) for m in n.MONTHS])
        dates = ["1940", "1941", "1942"]
        doc = dict(
            id=["Aasta", "Sünnikuu"], size=[3, 12],
            dimension={
                key: {"category": {"index": {v: i for i, v in enumerate(vals)}}}
                for key, vals in [("Aasta", dates), ("Sünnikuu", months)]
            },
            value=[*n.MONTHS] + [None] * 12 + [100] * 12,
        )
        years = list(n.px_years(SOURCES["ee"], doc))
        self.assertEqual([y for y, _, _ in years], [1940, 1942])
        self.assertEqual(years[0][1], list(n.MONTHS))
        self.assertIn("CC BY-SA", years[0][2])
        doc["value"][12] = 100
        with self.assertRaises(ValueError):
            list(n.px_years(SOURCES["ee"], doc))


if __name__ == "__main__":
    unittest.main()
