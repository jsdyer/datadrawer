import io
import json
from datetime import datetime
from pathlib import Path
import sys
import unittest

from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from drawers.agency_series import NHS_COLUMNS, inspection_tables, nhs_counts, open_payments


class NationalSeriesTests(unittest.TestCase):
    def rtt_workbook(self, february):
        book = Workbook()
        sheet = book.active
        sheet.title = "Full Time Series"
        sheet.append(["Month", "Incomplete RTT pathways", None, None, None, None, "Unique Patients"])
        sheet.append([None, *NHS_COLUMNS.values(), "Total waiting (mil) with estimates for missing data"])
        for month in (datetime(2024, 1, 1), february, datetime(2024, 3, 1)):
            sheet.append([month, 120, 90, 30, 10, 0.75, 106])
        buffer = io.BytesIO()
        book.save(buffer)
        return buffer.getvalue()

    def test_annotated_month_and_duplicated_heading_in_other_section(self):
        values = nhs_counts(self.rtt_workbook("* Feb-24"))
        self.assertEqual(values["2024-02"], {"waiting": 120, "longwait": 10, "within18": 75.0})
        self.assertEqual(len(values), 3)

    def test_reject_duplicate_instead_of_dropping_a_month(self):
        with self.assertRaises(ValueError):
            nhs_counts(self.rtt_workbook("* Jan-24"))

    def test_payment_counts_and_dollars_in_rolling_program_years(self):
        meta = {"feed": "https://example.org", "fields": {"general": "General", "records": "Number"},
                "labels": {"general": "General", "records": "Records"}, "units": {"general": "USD", "records": "records"}}
        u = "https://download.cms.gov/openpayments/summary.csv"
        catalogue = [{"title": "Summary Dashboard - all years", "distribution": [{"mediaType": "text/csv", "downloadURL": u}]}]
        files = {"payments-catalogue": json.dumps(catalogue).encode(),
                 "payments-summary": b"Data_Metrics,PY_2025,PY_2026,Total\nGeneral,12.34,25.60,37.94\nNumber,3,7,10\n"}
        values = list(open_payments(meta, lambda key, url: files[key]))
        self.assertEqual([(year, r["value"], r["unit"]) for year, r in values],
                         [("2025", 12.34, "USD"), ("2026", 25.6, "USD"), ("2025", 3, "records"), ("2026", 7, "records")])
        self.assertTrue(all(r["source"] == u for _, r in values))

    def test_conflicting_inspection_subtotals_are_rejected(self):
        fields = {"total": "Total", "programmed": "Planned", "unprogrammed": "Unplanned"}
        meta = {"fields": fields, "labels": fields, "summaries": {"current": "https://www.osha.gov/"}}
        html = b"<table><tr><th>OSHA Inspection Statistics</th><th>FY 2024</th></tr><tr><td>Total</td><td>12</td></tr><tr><td>Planned</td><td>5</td></tr><tr><td>Unplanned</td><td>6</td></tr></table>"
        with self.assertRaisesRegex(ValueError, "reconcile"):
            list(inspection_tables(meta, lambda key, url: html))
