"""Offline DHS ingestion and explorer publication checks."""

import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import dhshomes as dhs

WEB = ROOT / "web"
BASE = WEB / "data" / "dhshomes"


def observation(number=1, area=1000, value=57.8, **updates):
    row = dict(
        DataId=number, DHS_CountryCode="KE", CountryName="Kenya", SurveyType="DHS",
        SurveyYear=2022, SurveyYearLabel="2022", SurveyId="KE2022DHS",
        IndicatorId="HC_ELEC_H_ELC", Value=value, CharacteristicId=area,
        CharacteristicLabel={1000: "Total", 3001: "Urban", 3002: "Rural", 6003: "Middle"}[area],
    )
    row.update(updates)
    return row


def page(number, *rows, count=4, total=2):
    return dict(Page=str(number), TotalPages=total, RecordCount=count,
                RecordsReturned=len(rows), Data=list(rows))


class HouseholdSurveyTests(unittest.TestCase):
    def setUp(self):
        self.meta = json.loads((BASE / "about.json").read_text())
        self.pages = {1: page(1, observation(), observation(2, 6003, 42)),
                      2: page(2, observation(3, 3001, 90.4), observation(4, 3002, 35.7))}

    def test_page_boundaries_preserve_published_total_and_exclude_other_breakdowns(self):
        data = list(dhs.pages(self.pages.__getitem__))
        self.assertEqual([r["DataId"] for r in data], [1, 3, 4])
        [(period, row)] = list(dhs.records(data, self.meta))
        self.assertEqual((period, row["id"]), ("2022-01", "KE-electricity"))
        self.assertEqual([row[k] for k in ("value", "urban", "rural")], [57.8, 90.4, 35.7])
        source = urlparse(row["source"])
        self.assertEqual(source.hostname, "api.dhsprogram.com")
        self.assertEqual(parse_qs(source.query), {
            "surveyIds": ["KE2022DHS"], "indicatorIds": ["HC_ELEC_H_ELC"],
            "breakdown": ["all"], "f": ["json"]})

    def test_page_gaps_duplicate_ids_or_count_changes_abort_the_refresh(self):
        for bad in [
            {"Page": "1"}, {"RecordCount": 8}, {"RecordsReturned": 1}, {"TotalPages": 3},
            {"Data": [], "RecordsReturned": 0},
            {"Data": [observation(3), observation(2, 6003)]},
            {"Data": [observation(3)], "RecordsReturned": 1},
        ]:
            pages = {1: self.pages[1], 2: {**self.pages[2], **bad}}
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                list(dhs.pages(pages.__getitem__))

    def test_zero_areas_and_multiyear_labels_are_preserved(self):
        fields = dict(SurveyYear=2008, SurveyYearLabel="2008-09", SurveyId="KE2008DHS")
        [(period, row)] = list(dhs.records([
            observation(1, value=0, **fields), observation(2, 3002, 0, **fields),
        ], self.meta))
        self.assertEqual(period, "2008-01")
        self.assertEqual(row["label"], "2008-09")
        self.assertEqual((row["value"], row["urban"], row["rural"]), (0, None, 0))
        self.assertIn("Rural 0%", row["detail"])
        self.assertNotIn("Urban", row["detail"])

    def test_non_percentages_and_invalid_breakdowns_are_rejected(self):
        for value in [None, "21", -0.1, 100.1, float("inf"), float("nan")]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                list(dhs.records([observation(value=value)], self.meta))
        for change in [dict(SurveyType="MIS"), dict(CharacteristicLabel="Other"),
                       dict(CountryName=""), dict(DHS_CountryCode="KEN")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                list(dhs.records([observation(**change)], self.meta))

    def test_missing_national_total_duplicates_and_mixed_rounds_are_rejected(self):
        for rows in [
            [observation(1, 3001)], [observation(), observation(2)],
            [observation(), observation(2, 3001, SurveyId="KE2023DHS")],
            [observation(), observation(2, 3001, CountryName="Tanzania")],
            [observation(), observation(2, 3001, SurveyYearLabel="2008-09")],
        ]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                list(dhs.records(rows, self.meta))

    def test_partial_feed_cannot_replace_the_collection(self):
        with patch.object(dhs, "get", return_value=json.dumps(page(1, observation(), count=1, total=1))):
            with self.assertRaises(ValueError):
                list(dhs.collect_source(self.meta, None, {}, []))

    def test_survey_loss_blocked_even_when_all_years_and_countries_remain(self):
        # Simulate a single missing metric after every other value updated.
        index = dhs.read(BASE / "index.json")
        filenames = {ref["file"] for ref in index["latest"].values()}
        archive = {name: dhs.read(BASE / name) for name in filenames}
        pairs = [(period, row)
                 for period, ref in index["latest"].items()
                 for edition in archive[ref["file"]] if edition["hash"] == ref["hash"]
                 for row in edition["rows"]
                 if (period, row["id"]) != ("2022-01", "KE-electricity")]
        with patch.object(dhs, "records", return_value=pairs), patch.object(dhs, "DATA", BASE.parent):
            with self.assertRaisesRegex(ValueError, "2022-01"):
                list(dhs.collect_source(self.meta, None, index, []))

    def test_real_collection_exports_every_latest_record_once_and_credits_dhs(self):
        # Mock the writer so this check never changes the checkout.
        with patch.object(dhs, "save") as save:
            dhs.publish(WEB)
        save.assert_called_once()
        target, data = save.call_args.args
        self.assertEqual(target, WEB / "households/data.json")
        status = dhs.read(WEB / "data/status.json")["drawers"]["dhshomes"]
        index = dhs.read(BASE / "index.json")
        self.assertEqual(data["credit"], status["attribution"])
        self.assertIn("ICF", data["credit"])
        self.assertEqual(data["checked"], index["checked"])
        self.assertEqual(data["indicators"], self.meta["indicator_labels"])
        surveys = {s["id"]: s for s in data["surveys"]}
        self.assertEqual(len(surveys), len(data["surveys"]))
        # Floors allow automatic collection of new surveys after the initial release.
        self.assertGreaterEqual(len(surveys), 294)
        self.assertGreaterEqual(len({s["country"] for s in surveys.values()}), 77)
        count = sum(len(s["values"]) for s in surveys.values())
        self.assertGreaterEqual(count, 1378)
        self.assertEqual(count, sum(ref["count"] for ref in index["latest"].values()))
        self.assertEqual(count, status["rows"])
        self.assertEqual(surveys["KE2008DHS"]["label"], "2008-09")
        self.assertNotIn("mobile", surveys["KE1993DHS"]["values"])
        for s in surveys.values():
            for trio in s["values"].values():
                self.assertEqual(len(trio), 3)
                self.assertIsNotNone(trio[0])
                self.assertTrue(all(v is None or 0 <= v <= 100 for v in trio))


if __name__ == "__main__":
    unittest.main()
