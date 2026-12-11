"""Check campaign deduplication, comparable units and the edges of moving publisher archives."""
import csv
import io
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers import historical
from drawers.agency_statistics import short_positions, tri_releases
from drawers.transport_records import model_recalls, recall_campaigns


def meta(key):
    return read(DATA / key / "about.json")


class AgencyStatisticsTest(unittest.TestCase):
    def test_nhtsa_bulk_counts_each_campaign_once_and_excludes_incomplete_year(self):
        m = meta("usrecallcamp")
        year = m["start_year"] = date.today().year - 1
        def record(number, kind, received):
            cells = [""] * 16
            cells[1], cells[10], cells[15] = number, kind, received
            return "\t".join(cells)
        a = record("20V1A0000", "V", f"{year}1115")
        b = record("20T000001", "T", f"{year}1204")
        later = record("21E000007", "E", f"{year+1}0104")
        def archive(records):
            raw = io.BytesIO()
            with ZipFile(raw, "w") as z:
                z.writestr("FLAT_RCL_POST_2010.txt", "\n".join(records))
            return raw.getvalue()
        incoming = list(recall_campaigns(m, lambda *_: archive([a, a, b, later])))
        self.assertEqual({t for t, r in incoming}, {str(year)})
        self.assertEqual({r["id"]: r["value"] for _, r in incoming},
                         {"all": 2, "vehicle": 1, "equipment": 0, "child": 0, "tire": 1})
        with self.assertRaisesRegex(ValueError, "Inconsistent"):
            list(recall_campaigns(m, lambda *_: archive([a, a.replace("1115", "1125"), later])))

    def test_model_lookup_accepts_added_models_but_never_an_error_as_zero(self):
        m = meta("usmodelrecalls")
        m.update(start_year=2020, end_year=2020, models={"new": ["Example", "Hatch"]}, labels={"new": "Example Hatch"})
        row = dict(Make="EXAMPLE", Model="HATCH", ModelYear="2020", NHTSACampaignNumber="20V100001")
        response = dict(Count=2, Message="Results returned successfully", results=[row, row])
        fetch = lambda *_: json.dumps(response)
        record, = model_recalls(m, fetch)
        self.assertEqual(record[1]["value"], 1)
        self.assertIn("model=Hatch&modelYear=2020", record[1]["source"])
        row["ModelYear"] = "2019"
        with self.assertRaisesRegex(ValueError, "different"):
            list(model_recalls(m, fetch))
        response.update(Count=0, results=[], Message="Unsuccessful lookup")
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            list(model_recalls(m, fetch))

    def test_epa_uses_quantified_forms_and_converts_air_pounds(self):
        m = meta("tristates")
        m.update(start_year=2020, states={"AK": "ak"}, labels={"ak": "Alaska"})
        header = ["1. YEAR", "8. ST", "36. DOC_CTRL_NUM", "40. CAS#", "49. FORM TYPE",
                  "50. UNIT OF MEASURE", "51. 5.1 - FUGITIVE AIR", "52. 5.2 - STACK AIR"]
        rows = [[2020, "AK", "one", m["cas"], "R", "Pounds", "200", "800"],
                [2020, "AK", "two", m["cas"], "A", "Pounds", "", ""],
                [2020, "AK", "three", "different", "R", "Pounds", "10000", "1000"]]
        def fetch(key, url):
            if key == "tri-index":
                return '<select id="select_year"><option value="2020"></option></select>'
            self.assertTrue(url.endswith("/2020_AK/csv"))
            buf = io.StringIO()
            csv.writer(buf).writerows([header, *rows])
            return buf.getvalue().encode()
        _, result = next(tri_releases(m, fetch))
        self.assertEqual(result["value"], 0.453592)
        self.assertIn("1 Form R", result["detail"])
        self.assertIn("1,000 lb", result["detail"])
        rows.append(rows[0])
        with self.assertRaisesRegex(ValueError, "form"):
            list(tri_releases(m, fetch))

    def test_asic_latest_edition_missing_percentage_and_threshold(self):
        m = meta("asicshorts")
        m["months"] = 1
        directory = [dict(date=20200129, version="002"), dict(date=20200131, version="001"), dict(date=20200131, version="002")]
        table = ("Product Code,Reported Short Positions,Total Product in Issue,% of Total Product in Issue Reported as Short Positions\n"
                 "A,8,100,8.00\nB,1,100,1.00\nC,3,0,-\nD,0,200,0.00\nE,5,100,5.00\n")
        def fetch(key, url):
            if key == "asic-index":
                return json.dumps(directory)
            self.assertIn("RR20200131-002", url)
            return table.encode()
        rows = {r["id"]: r for t, r in short_positions(m, fetch)}
        self.assertEqual(rows["positive"]["value"], 4)
        self.assertEqual(rows["threshold"]["value"], 2)
        self.assertIn("1 positive position", rows["threshold"]["detail"])

    def test_moving_window_retains_older_editions_and_checks_overlapping_series(self):
        m = dict(id="test", feed="https://example.com/feed", period="month", retain_coverage=True,
                 rolling_history=True, minimum_periods=2)
        prior = {"hash": "old", "rows": [{"id": "a"}, {"id": "b"}]}
        index = {"latest": {t: {"file": file, "hash": "old"} for t, file in
                            [("2020-01", "outside.json"), ("2020-02", "kept.json")]}}
        records = [(t, {"id": k}) for t in ("2020-02", "2020-03") for k in ("a","b")]
        with tempfile.TemporaryDirectory() as folder, patch.object(historical, "DATA", Path(folder)):
            path = Path(folder) / "test"
            path.mkdir()
            (path / "kept.json").write_text(json.dumps([prior]))
            with patch.object(historical, "records", return_value=records):
                self.assertEqual([r[0] for r in historical.collect_source(m, None, index, [])], ["2020-02", "2020-03"])
            with patch.object(historical, "records", return_value=records[1:]), self.assertRaisesRegex(ValueError, "Missing previously"):
                list(historical.collect_source(m, None, index, []))
