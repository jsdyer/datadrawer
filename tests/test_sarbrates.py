"""Offline checks for the central banks in the month-end comparison."""

import csv
from datetime import date
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import sarbrates as rates


META = json.loads((ROOT / "web/data/sarbrates/about.json").read_text())


def observation(area="ZA", month="2024-02", value="8.25", **changes):
    code, bank, _ = rates.AREAS[area]
    name = META["labels"][code]
    return {
        "DATAFLOW": "BIS:WS_CBPOL(1.0)", "FREQ": "M", "REF_AREA": area,
        "TIME_PERIOD": month, "OBS_VALUE": value, "UNIT_MEASURE": "368",
        "UNIT_MULT": "0", "SOURCE_REF": bank,
        "TITLE": f" Central bank policy rates - {name} - Monthly - End of period",
        "OBS_STATUS": "A", "OBS_CONF": "F", **changes,
    }


def payload(*records):
    buf = StringIO()
    writer = csv.DictWriter(buf, records[0].keys())
    writer.writeheader()
    writer.writerows(records)
    return buf.getvalue().encode("utf-8-sig")


def parse(*records):
    return rates.read_rates(payload(*records), date(2024, 3, 31), META["labels"])


class MonthEndTest(unittest.TestCase):
    def test_month_end_zero_gap_and_open_month(self):
        rows = parse(observation(), observation("CA", value="0"),
                     observation("AR", value="NaN", OBS_STATUS="M"),
                     observation("ZA", "2024-03"))
        self.assertEqual(list(rows), ["2024-02"])
        feb = rows["2024-02"]
        self.assertEqual(set(feb), {"CAN", "ZAF"})
        self.assertEqual(feb["CAN"]["value"], 0)
        self.assertEqual(feb["ZAF"]["value"], 8.25)
        self.assertEqual(feb["ZAF"]["as_of"], "2024-02-29")
        self.assertTrue(feb["ZAF"]["source"].endswith("/M.ZA"))

    def test_rejects_duplicates_wrong_units_and_nonpublic_values(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            parse(observation(), observation())
        for bad in ({"FREQ": "D"}, {"REF_AREA": "GB"}, {"UNIT_MEASURE": "USD"},
                    {"UNIT_MULT": "2"}, {"OBS_CONF": "C"}, {"DATAFLOW": "other"},
                    {"TITLE": "Monthly average"}, {"SOURCE_REF": "Unknown"},
                    {"OBS_STATUS": "M"}, {"OBS_VALUE": "2,5"}, {"OBS_VALUE": ""},
                    {"TIME_PERIOD": "2024-13"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse(observation(**bad))

    def test_history_integrity_and_rolling_latest(self):
        # A missing country can be invisible in the total number of periods.
        next_month = {'JP': '2000-08', 'ID': '2005-07', 'TR': '2002-02', 'TH': '2000-05'}
        records = []
        for year in range(2000, 2027):
            for number in range(1, 13):
                month = f"{year}-{number:02d}"
                for area in rates.AREAS:
                    if (month < next_month.get(area, "2000-01") or
                        (area == "JP" and ("2001-03" < month < "2006-03" or "2013-04" < month < "2016-09"))):
                        continue
                    if ((area == "AR" and (month == "2001-12" or month > "2025-06"))
                            or (area == "MA" and month < "2001-01")
                            or (area == "PE" and month < "2003-09")):
                        continue
                    records.append(observation(area, month))
        with patch.object(rates, "now", return_value="2026-03-01T13:40:00Z"), \
             patch.object(rates, "get", return_value=payload(*records)) as get:
            result = list(rates.collect_source(META, None, {}, []))
        get.assert_called_once_with(META["feed"], accept="application/vnd.sdmx.data+csv;version=1.0.0")
        history = {month: {row["id"]: row for row in rows} for month, _, rows, _ in result}
        self.assertEqual(max(history), "2026-02")
        self.assertEqual(len(history["2026-02"]), len(rates.AREAS) - 1)
        self.assertNotIn("ARG", history["2001-12"])
        self.assertNotIn("JPN", history["2016-08"])
        self.assertIn("JPN", history["2016-09"])
        self.assertIn("EUR", history["2000-01"])
        del history["2026-02"]["MAR"]
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "2020s.json").write_text('[{"hash":"abc","rows":[{"id":"MAR"}]}]')
            previous = {"2026-02": {"file": "2020s.json", "hash": "abc"}}
            rates.check_coverage(history, base, {})  # unseen month for Morocco
            with self.assertRaisesRegex(ValueError, "Previously reported"):
                rates.check_coverage(history, base, previous)
            del history["2010-12"]["PER"]
            with self.assertRaisesRegex(ValueError, "gap for PER"):
                rates.check_coverage(history, base, {})

class BulkReleaseTests(unittest.TestCase):
    @staticmethod
    def archive(*rows, filename="WS_CBPOL_csv_flat.csv"):
        import zipfile
        from io import BytesIO
        data = BytesIO()
        labelled = []
        for raw in rows:
            item = {**raw, "STRUCTURE": "dataflow", "ACTION": "I",
                    "STRUCTURE_ID": raw["DATAFLOW"] + ": Central bank policy rates"}
            del item["DATAFLOW"]
            labelled.append({k + ":Label": (v + ": Description" if k in
                ("FREQ", "REF_AREA", "UNIT_MEASURE", "UNIT_MULT", "OBS_STATUS", "OBS_CONF") else v)
                for k, v in item.items()})
        with zipfile.ZipFile(data, "w") as z:
            z.writestr(filename, payload(*labelled))
        return data.getvalue()

    def test_fallback_is_exactly_the_monthly_series_and_records_its_origin(self):
        body = self.archive(observation(FREQ="D"), observation(REF_AREA="GB"),
                            observation(month="1999-12"), observation())
        self.assertEqual(rates.read_rates(body, date(2024, 3, 31), META["labels"], bulk=True),
                         parse(observation()))
        index = {}
        error = rates.HTTPError("https://stats.bis.org/", 503, "Unavailable", {}, None)
        with patch.object(rates, "get", side_effect=[error, body]), \
                patch.object(rates, "check_coverage") as coverage:
            rows = list(rates.collect_source(META, None, index, []))
        self.assertEqual(len(rows), 1)
        self.assertEqual(index["download_url"], rates.BULK)
        coverage.assert_called_once()

    def test_malformed_zip_contents_and_mislabeled_series_fail_closed(self):
        for body in [self.archive(observation(), filename="unrelated.csv"),
                     self.archive(observation(OBS_CONF="C")),
                     self.archive(observation(UNIT_MEASURE="20")),
                     self.archive(observation(DATAFLOW="wrong")),
                     self.archive(observation(), observation())]:
            with self.assertRaises(ValueError):
                rates.read_rates(body, date(2024, 3, 31), META["labels"], bulk=True)
        for code in [403, 429]:
            with patch.object(rates, "get", side_effect=rates.HTTPError("url", code, "", {}, None)) as fetch:
                with self.assertRaises(rates.HTTPError):
                    list(rates.collect_source(META, None, {}, []))
                fetch.assert_called_once()
