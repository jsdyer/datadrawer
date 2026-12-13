"""Verify compatible expense units, AUDA selection, missing lines and provenance."""
import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import municipalshare as m


def canadian(local=False, **change):
    table = StringIO()
    item = "Statement of operations and balance sheet"
    current = {"DGUID": "2021A000259" if local else "2016A00055915022", "REF_DATE": "2020",
               "Public sector components": "Municipalities and other local public administrations",
               "Display value": "Stocks", "SCALAR_FACTOR": "millions" if local else "thousands",
               "UOM": "Dollars", "STATUS": "", "SYMBOL": "", item: m.EXPENSE, "VALUE": "100"}
    writer = csv.DictWriter(table, fieldnames=list(current))
    writer.writeheader()
    writer.writerow(current)
    writer.writerow({**current, "DGUID": ""})  # Enterprise, not the municipal government.
    writer.writerow({**current, "Display value": "Transactions and other economic flows"})
    writer.writerow({**current, item: m.PAY, "VALUE": "34", "SYMBOL": "p", **change})
    out = BytesIO()
    with ZipFile(out, "w") as z:
        z.writestr("10100020.csv" if local else "10100169.csv", table.getvalue())
    return out.getvalue()


def audit(year, values):
    labels = {"3100": "Employee related costs", "4400": "Total Expenditure"}
    cells = [{"item.code": k, "item.label": labels.get(k, ""), "period_length.length": "year",
              "financial_year_end.year": year, "financial_period.period": year, "demarcation.code": "CPT",
              "amount.sum": v} for k, v in values.items()]
    filters = [dict(ref=k, operator=":", value=[v]) for k, v in (
        ("amount_type.code", "AUDA"), ("period_length.length", "year"), ("demarcation.code", "CPT"))]
    return dict(cells=cells, cell=filters, total_cell_count=len(cells), status="ok")


def metro(doc):
    model = dict(name="incexp_v2", model=dict(last_updated="2026-12-08T09:52"), status="ok")
    return list(m.metros(doc, model, dict(source="docs"), {"ZA-CPT": "Cape Town"}))


class MunicipalShareTests(unittest.TestCase):
    def test_city_and_sector_scale_and_preliminaries(self):
        for local, code, mult in ((False, "CA-5915022", 1_000), (True, "CA-BC", 1_000_000)):
            [(year, r)] = m.canada(canadian(local), dict(key="PT" if local else "CA", source="source"),
                                   {code: "city or local sector"})
            self.assertEqual((year, r["value"], r["currency"]), (2020, 34, "CAD"))
            self.assertEqual((r["numerator"], r["denominator"]), (34 * mult, 100 * mult))
            self.assertTrue(r["provisional"])
        for bad in ({"DGUID": ""}, {"STATUS": "x"}, {"SCALAR_FACTOR": "millions"},
                    {"VALUE": ""}, {"VALUE": "200"}, {"SYMBOL": "E"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                list(m.canada(canadian(**bad), dict(key="CA", source="url"), {"CA-5915022": "Vancouver"}))

    def test_employee_excludes_councillors_and_reconciles_signed_expenses(self):
        lines = {"3100": 55, "3200": 10, "3300": 40, "3500": -5, "4400": 100}
        [(year, r)] = metro(audit(2025, lines))
        self.assertEqual((year, r["value"], r["currency"], r["basis"]), (2025, 55, "ZAR", "reported"))
        self.assertEqual((r["published"], r["fiscal_end"]), ("2026-12-08", "30 Jun 2025"))
        self.assertIn("National Treasury", r["detail"])
        self.assertIn(r["published"], r["detail"])
        for code, value in (("4400", 107), ("3100", None), ("3100", True), ("3100", 12.5)):
            with self.assertRaises(ValueError):
                metro(audit(2025, {**lines, code: value}))

    def test_reject_budget_monthly_truncated_and_duplicate_inputs(self):
        doc = audit(2025, {"3100": 30, "3200": 70, "4400": 100})
        with self.assertRaises(ValueError):
            metro(dict(doc, total_cell_count=99))
        with self.assertRaises(ValueError):
            metro(dict(doc, cells=doc["cells"] * 2, total_cell_count=6))
        doc["cell"][0]["value"] = ["ORGB"]
        with self.assertRaises(ValueError):
            metro(doc)
        doc["cell"][0]["value"] = ["AUDA"]
        doc["cells"][0]["financial_period.period"] = 1
        with self.assertRaises(ValueError):
            metro(doc)

    def test_early_metro_denominator_needs_core_lines(self):
        lines = {str(i): 10 for i in range(3100, 4100, 100)}
        self.assertEqual(metro(audit(2020, lines)), [])
        lines["4100"] = 20
        self.assertEqual(metro(audit(2020, lines))[0][1]["denominator"], 120)
        with self.assertRaises(ValueError):
            metro(audit(2025, lines))

    def test_publication_date_and_earlier_observations_are_preserved(self):
        meta = dict(id="municipalshare", labels={"ZA-CPT": "Cape Town"},
                    attribution="National Treasury.", sources=[dict(key="ZA", model="model", url="data")])
        readings = [(y, m.point("ZA-CPT", "Cape Town", y, 4, 5, "metro", "doc", published="2026-12-08"))
                    for y in range(2021, 2026)]
        index = {"latest": {}}
        with patch.object(m, "get", return_value=b"{}"), patch.object(m, "metros", return_value=readings):
            for _ in range(2):
                self.assertEqual(len(list(m.collect_source(meta, None, index, []))), 5)
            self.assertEqual(index["attribution"].count("2026-12-08"), 1)
            index["latest"]["2020-01"] = dict(file="old", hash="prior")
            with patch.object(m, "read", return_value=[dict(hash="prior", rows=[dict(id="ZA-CPT")])]):
                with self.assertRaisesRegex(ValueError, "Missing previous"):
                    list(m.collect_source(meta, None, index, []))


if __name__ == "__main__":
    unittest.main()
