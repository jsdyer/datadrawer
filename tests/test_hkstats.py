"""Guard Hong Kong birth occurrences, CPI baskets and the choice of annual change."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from drawers import hkstats as hk


def response(table, rows, count=None):
    return json.dumps({
        "header": {
            "status": {"code": 0, "apiHelp": f"https://www.censtatd.gov.hk/en/web_table.html?id={table}&api_popup=1"},
            "count": {"noOfRecords": len(rows) if count is None else count},
        },
        "dataSet": rows,
    }).encode()


def occurrence(period, value, **overrides):
    row = dict(SEX="", SEXDesc="Total", freq="M" if len(period) == 6 else "Y", period=period,
               sv="BIRTH", svDesc="Number", figure=value, sd_value="")
    return {**row, **overrides}


def cpi_rows():
    for m in range(1, 11):
        for basket in ("CC", "A", "B", "C"):
            for code, name in enumerate(hk.DIVISIONS):
                missing = code > 0 and m < 10
                yield dict(COICOP=code or "", COICOPDesc=name, freq="M", period=f"2005{m:02}",
                           sv=basket + "_CM_1920", svDesc="Year-on-year % change",
                           figure="" if missing else -1.4, sd_value="N.A." if missing else "")


class HongKongTests(unittest.TestCase):
    def setUp(self):
        self.months = [occurrence(f"1976{m:02}", m) for m in range(1, 13)]
        self.complete = self.months + [occurrence("1976", 78)]

    def test_occurrences_by_calendar_month_skip_earlier_yearly_and_partial_latest(self):
        rows = [*reversed(self.complete), occurrence("1975", 71), occurrence("197701", 10),
                occurrence("197601", 1, SEX="F", SEXDesc="Female")]
        rows[1]["sd_value"] = "p"
        [(year, births, note)] = hk.births(response("115-01012A", rows))
        self.assertEqual((year, births), (1976, list(range(1, 13))))
        self.assertIn("Provisional", note)

    def test_inconsistent_birth_counts_or_missing_month_fail(self):
        for rows in [self.months + [occurrence("1976", 76)], self.complete[1:],
                     self.complete + [self.months[0]], self.complete + [occurrence("197702", 30)]]:
            with self.assertRaises(ValueError):
                list(hk.births(response("115-01012A", rows)))

    def test_exclude_indices_and_annual_averages_accept_official_rounding(self):
        rows = list(cpi_rows())
        rows.extend([dict(rows[0], svDesc="Index", figure=107), dict(rows[0], freq="Y", period="2005", figure=99)])
        rows[0].update(figure=0, sd_value="[φ3]")
        rows[-3].update(figure=2.8)  # Higher-spending subcategory does not replace its composite.
        data = hk.prices(response("510-60003", rows))
        self.assertEqual(len(data), 17)
        self.assertEqual(data["HK"]["2005-01"], 0.0)
        self.assertEqual(data["HK-C"]["2005-10"], -1.4)
        self.assertEqual(data["HK-13"], {"2005-10": -1.4})

    def test_check_table_size_dates_labels_and_missing_rates(self):
        rows = list(cpi_rows())
        for data in [response("510-60003", rows, len(rows) + 1), response("115-01012A", rows),
                     response("510-60003", rows[1:]), response("510-60003", rows + [rows[0]])]:
            with self.assertRaises(ValueError):
                hk.prices(data)
        for change in [dict(sd_value="N.A.", figure=""), dict(period="200513"), dict(COICOPDesc="Other")]:
            with self.assertRaises(ValueError):
                hk.prices(response("510-60003", [dict(rows[0], **change), *rows[1:]]))
