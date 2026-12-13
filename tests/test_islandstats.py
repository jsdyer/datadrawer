"""Guard Canadian totals, live vs landed weight and separate assessment models."""

import csv
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import islandstats as f

META = json.loads((ROOT / "web/data/islandstats/about.json").read_text())


def rows(*values):
    file = io.StringIO()
    csv.writer(file).writerows(values)
    return file.getvalue().encode()


def ca(atlantic="5,000", cod="120"):
    totals = {"ALL": "8,000", "ATL": atlantic, "BC": "3,000"}
    return rows(
        ["Year", "Province", "Species Group", "Species", "Quantity (kgs)"],
        *([2015, p, "Grand total", "Grand total", totals.get(k, 1000)] for p, k in f.PROVINCES.items()),
        [2015, "Canada", "Groundfish", "Cod", cod],
        [2015, "Quebec", "Groundfish", "Cod", "x"],
        [2026, "Canada", "Groundfish", "Cod", "x"],
        ["Quantity in live weight.", "", "", "", ""],
    )


def gl():
    labels = {k: f.GREENLAND[k][1] if k in f.GREENLAND else k for k in sorted(f.GL_CODES)}
    return dict(
        source="Statistics Greenland", id=["species", "enhed", "time"],
        size=[len(labels), 1, 2], note=["Quantities are measured in live weight."],
        dimension=dict(
            species={"category": dict(index={k:i for i,k in enumerate(labels)}, label=labels)},
            time={"category": dict(index={"2015": 0, "2026": 1})},
            enhed={"category": dict(index={"TON": 0}, label={"TON": "Tonnes"})}),
        value=[2, 1000] * len(labels),
    )


def fo(measure, cells):
    meta = dict(TITLE={"TABLE":"Fishery by measure and year"}, STUB={"TABLE":"measure"},
                MATRIX={"TABLE":"AVR01020_FISKNV_AR"}, UNITS={"TABLE":"kg and DKK"},
                HEADING={"TABLE":"year"}, CODES={"measure":"MASS"},
                VALUES={"measure":[measure], "year":["2015", "2016"]})
    return ("savedResultText: " + json.dumps(dict(metadata=meta, data=cells))).encode()


def stock(*observations):
    return rows(
        "DATAFLOW,SPECIES,FREQ,INDICATOR,AREA,FISHERY,AGE,SEX,STAGE,OBS_STATUS,YEAR_MODEL,TIME_PERIOD,OBS_VALUE,UNIT_MEASURE".split(","),
        *(["SPC:DF_SAM_CATCH(2.0)", "YFT", "A", "catch", "_T", "_T", "_T", "_T", "_T", "", *obs]
          for obs in observations),
    )


class FishTest(unittest.TestCase):
    def test_canadian_release_and_quantities(self):
        url = f"https://api-proxy.edh-cde.dfo-mpo.gc.ca/catalogue/records/{f.PACKAGE}/attachments/"
        items = [dict(name=f"1990-{y} Commercial Seafisheries Landings EN", format="CSV", url=url+str(y))
                 for y in [2025, 2024]]
        doc = dict(success=True, result=dict(id=f.PACKAGE, resources=items))
        self.assertEqual(f.canada_file(doc), url+"2025")
        items[0]["url"] = "https://example.com/"
        with self.assertRaises(ValueError):
            f.canada_file(doc)
        data = f.canada(ca(), 2026)
        self.assertEqual(data["CA-ALL"], {2015: 8})
        self.assertEqual(data["CA-COD"], {2015: 0.12})
        for invalid in (ca(atlantic="6,500"), ca(cod="x"), ca(cod="1,11")):
            with self.assertRaises(ValueError):
                f.canada(invalid, 2026)

    def test_greenland_years_and_total(self):
        d = gl()
        self.assertEqual(f.greenland(d, 2026)["GL-ALL"], {2015: 48})
        d["value"][0] = None
        with self.assertRaises(ValueError):
            f.greenland(d, 2026)
        with self.assertRaises(ValueError):
            f.greenland(dict(gl(), status=["c"]), 2026)
        d = gl()
        d["dimension"]["species"]["category"]["index"]["All"] = 24
        with self.assertRaises(ValueError):
            f.greenland(d, 2026)

    def test_faroes_weight_not_revenue(self):
        html = fo("Value", ["20", "30"]) + fo("Weight", ["3000", "712.6", ""])
        self.assertEqual(f.faroe(html, 2026), {"FO-ALL": {2015: 3, 2016: 0.7126}})
        for cells in (["0", ""], ["10", "-"], ["2", "3", "4"]):
            with self.assertRaises(ValueError):
                f.faroe(fo("Weight", cells), 2026)

    def test_use_latest_whole_model_only(self):
        blob = stock([2023, 2015, 77, "T"], [2025, 2016, 101, "T"], [2023, 2016, 23, "T"])
        self.assertEqual(f.pacific(blob, 2026), ({"SPC-YFT": {2016: 101}}, {"SPC-YFT": 2025}))
        for bad in (blob.replace(b",T", b",KG"), blob.replace(b"_T", b"region"), blob.replace(b"catch", b"sb")):
            with self.assertRaises(ValueError):
                f.pacific(bad, 2026)

    def test_base_is_local_and_incomplete_history_keeps_the_archive(self):
        series = {k: {y: i * (y - 2010) for y in range(2015, 2026)}
                  for i,k in enumerate(META["labels"], 1)}
        models = {"SPC-" + k: 2025 for k in f.PACIFIC}
        result = f.compare(META, series, models, {})
        self.assertEqual({r["value"] for r in result["2015-01"]}, {100})
        self.assertEqual({r["value"] for r in result["2016-01"]}, {120})
        self.assertEqual({r["change_pct"] for r in result["2016-01"]}, {20})
        series["CA-ALL"].pop(2025)
        latest = {"2025-01": {"file": "2020s.json", "hash": "old"}}
        with patch.object(f, "read", return_value=[dict(hash="old", rows=result["2025-01"])]):
            with self.assertRaisesRegex(ValueError, "Missing archived"):
                f.compare(META, series, models, latest)
        series["CA-ALL"].pop(2018)
        with self.assertRaises(ValueError):
            f.compare(META, series, models, {})
