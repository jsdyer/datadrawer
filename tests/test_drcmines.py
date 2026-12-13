"""Mining comparison checks for quantity, year coverage and separate baselines."""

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
from drawers import drcmines as d

META = json.loads((ROOT / "web/data/drcmines/about.json").read_text())


def api():
    return dict(meta=dict(annee=2019, source="ITIE-RDC", unites=["T", "Kg"]),
                data=[dict(produit=dict(slug=slug, label=label),
                           production=dict(unite=unit, qte=123, val=9999))
                      for slug, label, unit, *_ in d.METALS.values()])


def download(**changes):
    table = StringIO()
    headers = "GEO Products Variables REF_DATE VALUE UOM SCALAR_FACTOR SYMBOL STATUS".split()
    writer = csv.DictWriter(table, fieldnames=headers)
    writer.writeheader()
    row = dict(GEO="Canada", Products="Cobalt, recoverable (metric tonnes)",
               Variables="Quantity produced", REF_DATE="2019", VALUE="101",
               UOM="Tonnes", SCALAR_FACTOR="units", SYMBOL="p", STATUS="")
    for extra in [{"GEO": "Ontario"}, {"Variables": "Quantity shipped"},
                  {"Products": "Copper, concentrates (metric tonnes)"}, changes]:
        writer.writerow(dict(row, **extra))
    blob = BytesIO()
    with ZipFile(blob, "w") as archive:
        archive.writestr("16100022.csv", table.getvalue())
    return blob.getvalue()


class MineralTest(unittest.TestCase):
    def test_api_year_quantity_units_and_missing_data(self):
        self.assertEqual(d.congo(api(), 2019, "url")["AU"], (123, False, "url"))
        self.assertEqual(d.congo(dict(api(), data=[]), 2019, "url"), {})
        with self.assertRaises(ValueError):
            d.congo(api(), 2022, "url")
        for update in (dict(qte=-1), dict(qte=True), dict(qte=None), dict(unite="Kg")):
            item = api()
            item["data"][0]["production"].update(update)
            with self.assertRaises(ValueError):
                d.congo(item, 2019, "url")
        for records in [api()["data"][:-1], api()["data"] * 2]:
            with self.assertRaises(ValueError):
                d.congo(dict(api(), data=records), 2019, "url")

    def test_canada_uses_only_recoverable_national_production(self):
        self.assertEqual(d.canada(download(), "url"), {2019: {"CO": (101, True, "url")}})
        for fields in [dict(STATUS="x"), dict(VALUE=""), dict(UOM="Kilograms"),
                       dict(SCALAR_FACTOR="thousands")]:
            with self.assertRaises(ValueError):
                d.canada(download(**fields), "url")

    def test_separate_baselines_partial_history_and_revisions(self):
        def values(q):
            return {m: (q, False, "url") for m in d.METALS}

        meta = dict(META, sources=[dict(s, minimum_years=1) for s in META["sources"]])
        series = dict(CA={2019: values(300), 2020: values(150), 2021: values(225)},
                      CD={2019: values(10), 2020: values(30)})
        today = date(2024, 1, 1)
        rows = d.compare(meta, series, {}, today)
        self.assertEqual({r["id"]: r["value"] for r in rows["2020-01"] if "CU" in r["id"]},
                         {"CA-CU": 50, "CD-CU": 300})
        self.assertEqual({r["change_pct"] for r in rows["2021-01"]}, {50})
        self.assertEqual(len(rows["2021-01"]), 3)
        with patch.object(d, "read", return_value=[dict(hash="x", rows=[dict(id="CD-CU")])]):
            with self.assertRaisesRegex(ValueError, "previous mineral"):
                d.compare(meta, series, {"2021-01": dict(file="f", hash="x")}, today)
        del series["CA"][2020]
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            d.compare(meta, series, {}, today)


if __name__ == "__main__":
    unittest.main()
