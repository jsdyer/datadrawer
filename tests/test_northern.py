"""Check the Canadian oil baseline and Estonia's optional, multi-market disclosures."""

from calendar import monthrange
import csv
from datetime import date
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import northern as n


def archive(content, name="data.csv"):
    data = BytesIO()
    with ZipFile(data, "w") as file:
        file.writestr(name, content.encode("utf-8-sig"))
    return data.getvalue()


def table(*changes):
    base = {"VECTOR": "v107757192", "GEO": "Newfoundland and Labrador", "REF_DATE": "2024-02",
            "Supply and disposition": "Crude oil production", "UOM": "Cubic metres", "SCALAR_FACTOR": "units",
            "SYMBOL": "", "STATUS": "", "VALUE": "870000"}
    text = StringIO()
    writer = csv.DictWriter(text, fieldnames=base)
    writer.writeheader()
    for change in changes:
        writer.writerow(base | change)
    return archive(text.getvalue(), "25100063.csv")


class ProductionTest(unittest.TestCase):
    def test_independent_oil_concepts_and_scaling(self):
        no = b"prfYear,prfMonth,prfPrdOilNetMillSm3,prfPrdOeNetMillSm3\n2025,6,7.231,18.002\n"
        self.assertEqual(n.norwegian_oil(no), {"2025-06": (7231000, False)})
        for bad in [no.replace(b"7.231", b""), no.replace(b"7.231", b"-1.230"), no + no.splitlines()[1]]:
            with self.assertRaises(ValueError):
                n.norwegian_oil(bad)
        ca = table({}, dict(VECTOR="v107757193", UOM="Barrels"),
                   dict(REF_DATE="2024-03", STATUS="x", VALUE=""))
        self.assertEqual(n.canadian_oil(ca)["CA-NL"], {"2024-02": (870000, False), "2024-03": (None, False)})
        for bad in [dict(UOM="Barrels"), dict(STATUS="x"), dict(GEO="Canada"), dict(VALUE="-1")]:
            with self.assertRaises(ValueError):
                n.canadian_oil(table(bad))

    def test_month_length_baselines_and_embargo(self):
        meta = dict(labels={"NOR": "Norway", "CA-NL": "NL"},
                    sources=[dict(key=s, source="https://test.example") for s in ["NO", "CA"]])
        series = {code: {f"2016-{m:02}": (rate * monthrange(2016, m)[1], False) for m in range(1, 13)}
                  for code, rate in [("NOR", 500), ("CA-NL", 25)]}
        series["NOR"]["2017-01"] = (2 * 500 * 31, False)
        series["CA-NL"]["2017-01"] = (None, False)
        series["NOR"]["2017-02"] = (12345, False)
        today = date(2017, 2, 20)
        rows = n.oil_rows(meta, series, {}, today)
        self.assertEqual([r["value"] for r in rows["2016-02"]], [100, 100])
        self.assertEqual([r["value"] for r in rows["2017-01"]], [200])
        self.assertNotIn("2017-02", rows)
        series["NOR"].pop("2016-07")
        with self.assertRaises(ValueError):
            n.oil_rows(meta, series, {}, today)


GEO = "/sites/default/files/3.myygitulu_geograafiline_kuni_30112026_0.zip"
YEAR = "/sites/default/files/4.2025_aruannete_elemendid_kuni_30112026_0.zip"
PAGE = f'<a href="{GEO}">3</a><a href="{YEAR}">4</a>'.encode()
TODAY = date(2026, 12, 12)


class SalesTest(unittest.TestCase):
    def test_one_release_and_expected_host(self):
        self.assertEqual(n.sales_files(PAGE, TODAY), (n.SITE + GEO, {2025: n.SITE + YEAR}))
        for bad in [PAGE + PAGE, PAGE.replace(b"30112026", b"31102026", 1),
                    PAGE.replace(b"/sites", b"https://other.example/sites"), PAGE.replace(b"2025", b"2027")]:
            with self.assertRaises(ValueError):
                n.sales_files(bad, TODAY)

    def test_multi_market_and_positive_amounts(self):
        geo = archive('report_id;Riigi nimetus;Müügitulu geograafiliste piirkondade lõikes\n'
                      '11;Kanada;100\n11;Kanada;200\n11;Soome;1\n12;Kanada;0\n13;Kanada;-1\n14;Other;20\n')
        self.assertEqual(n.geography_rows(geo), {b"11": {"CAN", "FIN"}, b"14": set()})
        indicators = archive('"report_id";"tabel";"elemendi_label";"elemendi_nimetus";"vaartus"\n'
                             '11;"a";"b";"c";1\n11;"x";"y";"z";2\n')
        self.assertEqual(n.report_keys(indicators), {b"11"})

    def test_counts_and_unmatched_cutoff(self):
        meta = dict(sources=[dict(url="https://test.example")], labels={"CAN": "Canada"})
        notes = {i: {"CAN"} if i < 251 else set() for i in range(10001)}
        with patch.object(n, "geography_rows", return_value=notes), \
                patch.object(n, "report_keys", return_value=set(range(10000))):
            entry = list(n.sales_rows(meta, lambda name, url: PAGE, TODAY))[0][2][0]
            self.assertEqual((entry["count"], entry["total"], entry["value"]), (251, 10000, 2.51))
            self.assertTrue(entry["provisional"])
            self.assertNotIn("report_id", json.dumps(entry))
            notes.update({i: set() for i in range(10001, 10100)})
            with self.assertRaisesRegex(ValueError, "do not cover"):
                list(n.sales_rows(meta, lambda name, url: PAGE, TODAY))


if __name__ == "__main__":
    unittest.main()
