"""Counting, date and source checks for financial, geological and administrative series."""
import io
import json
import sys
import unittest
from pathlib import Path

from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.regulatory_series import bank_balance, cn_codes, inflation, recent_quakes, request_milestones
from inputs import inventory


def metadata(collection):
    return read(DATA / collection / "about.json")


def archive_edition(collection, period):
    folder = DATA / collection
    latest = read(folder / "index.json")["latest"][period]
    return next(entry for entry in read(folder / latest["file"]) if entry["hash"] == latest["hash"])


class RegulatorySeriesTests(unittest.TestCase):
    def test_commercial_bank_aggregation_and_units(self):
        cb = dict(ID="CB_1934_USA", YEAR="1934", STALP="USA", ASSET=4_000_000, DEP=2_000_000, LNLSNET=500_000)
        data = {"data": [{"data": cb}, {"data": dict(cb, ID="SI_1934_USA")}], "meta": {"total": 2}}
        fetch = lambda *_: json.dumps(data)
        values = {r["id"]: r["value"] for _, r in bank_balance(metadata("fdicbalance"), fetch)}
        self.assertEqual(values, dict(assets=4, deposits=2, loans=0.5, ratio=25))
        data["meta"]["total"] = 3
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            list(bank_balance(metadata("fdicbalance"), fetch))

    def test_hicp_flags_units_and_signed_values(self):
        header = "ICP_ITEM,KEY,OBS_VALUE,UNIT,UNIT_MULT,TIME_PERIOD,OBS_STATUS\n"
        values = ("000000,HICP.M.U2.N.000000.4D0.ANR,1.5,PCCH,0,2020-04,A\n"
                  "NRGY00,HICP.M.U2.N.NRGY00.4D0.ANR,-4.2,PCCH,0,2020-04,E\n"
                  "NRGY00,HICP.M.U2.N.NRGY00.4D0.ANR,,PCCH,0,2020-03,M\n")
        records = dict((r["id"], r) for _, r in inflation(metadata("eurohicp"), lambda *_: (header + values).encode()))
        self.assertEqual(records["energy"]["value"], -4.2)
        self.assertIn("estimate", records["energy"]["detail"])
        with self.assertRaisesRegex(ValueError, "unit"):
            list(inflation(metadata("eurohicp"), lambda *_: (header + values.replace("PCCH", "LEVEL")).encode()))

    def test_only_interior_earthquake_days_and_distinct_event_ids(self):
        def event(day, hour, magnitude):
            return (f"<item><category>EQUK</category><link>https://quakes.bgs.ac.uk/earthquakes/recent_events/"
                    f"202612{day:02}{hour:02}0000.html</link><pubDate>{day} Dec 2026 {hour:02}:00:00 GMT</pubDate>"
                    f"<description>Magnitude: {magnitude}</description></item>")

        def readings(items):
            rss = "<rss><channel><title>Recent earthquakes around the UK</title>" + items + "</channel></rss>"
            return {(t, r["id"]): r for t, r in recent_quakes(metadata("bgsquakes"), lambda *_: rss.encode())}
        items = event(1, 9, 1) + event(2, 4, 2.0) + event(2, 8, 1.9) + event(4, 2, 2)
        rows = readings(items)
        self.assertEqual({k: r["value"] for k, r in rows.items()}, {("2026-12-02", "events"): 2,
                         ("2026-12-02", "m2"): 1, ("2026-12-03", "events"): 0, ("2026-12-03", "m2"): 0})
        self.assertIn("20261202040000", rows["2026-12-02", "m2"]["detail"])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            readings(items + event(2, 4, 2.0))

    def test_commodity_codes_preserve_leading_zeros_and_ignore_sorting_keys(self):
        book = Workbook()
        sheet = book.active
        sheet.append(["CNKEY", "CN_CODE", "PARENT_CODE"])
        for code in ["I", "01", "0101", "0101 29", "", "0101 21 00", "8501 10 10", "8801 00 10"]:
            sheet.append(["010121000080", code, "0101 21 00"])

        def codes():
            output = io.BytesIO()
            book.save(output)
            return cn_codes(output.getvalue())
        self.assertEqual(codes(), {"01012100", "85011010", "88010010"})
        sheet.append(["x", "0101 21 00", "y"])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            codes()

    def test_new_milestone_needs_a_confirming_article(self):
        meta = metadata("wdtkmilestones")
        meta["milestones"] = {"new-announcement": {"count": 1234000, "match": "1,234,000"}}
        article = dict(slug="new-announcement", date="2030-02-03T09:00:00",
                       link="https://www.mysociety.org/2030/02/03/new-announcement/",
                       content={"rendered": "<p>1,234,000 published requests</p>"})
        def points():
            return list(request_milestones(meta, lambda *_: json.dumps([article])))
        (month, r), = points()
        self.assertEqual((month, r["value"], r["source"]), ("2030-02", 1234000, article["link"]))
        article["content"]["rendered"] = "Page unavailable"
        with self.assertRaisesRegex(ValueError, "confirmed"):
            points()

    def test_reporting_populations_and_reusable_requests(self):
        for key, period, measure, expected, link in [
            ("ukfos", "2026-03", "resolved", 224261, "#page=19"),
            ("uklobbyists", "2026-03", "registered", 247, "#page=6"),
            ("eucrashares", "2025-01", "sp", 50.42, "#page=8"),
            ("eeaindustry", "2010-01", "sox", 100, "@@download/file"),
            ("eucncodes", "2026-01", "all", 9791, ".xlsx"),
            ("wdtkmilestones", "2023-12", "requests", 1000000, "million-public-requests"),
        ]:
            edition = archive_edition(key, period)
            r = next(r for r in edition["rows"] if r["id"] == measure)
            self.assertEqual(r["value"], expected)
            self.assertIn(link, r.get("source", edition["source"]))
        directory = inventory(read(DATA / "status.json")["drawers"], [])
        for key in ("fdicbalance", "bankdoors", "usfailures", "bgsquakes", "eurohicp", "wdtkmilestones"):
            spec = directory[key]["request"]
            self.assertEqual(directory[key]["links"][spec["service"]], spec["url"])
            self.assertEqual((spec["method"], spec["access"]), ("GET", "No key"))
