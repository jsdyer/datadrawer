import sys, pathlib, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from drawers.companions import series


class Companion(unittest.TestCase):
    def test_concluded_only(self):
        r = list(
            series(
                "mergers",
                [dict(end="", outcome="Ongoing"), dict(end="2020-05", outcome="CA")],
                "file",
            )
        )
        values = {row["id"]: row["value"] for row in r[0][2]}
        self.assertEqual(values, dict(all=1, CA=1, ARC=0, NAL=0, TA=0, JD=0, Other=0, Ongoing=0))

    def test_dated_outcome_corrected_without_losing_history(self):
        records = [dict(end="2025-05-02", outcome="New"),
                   dict(end="2026-07-01", outcome="Ongoing")]
        before = list(series("mergers", records, "url"))
        records[1]["outcome"] = "TA"
        after = list(series("mergers", records, "url"))
        def by_year(groups):
            return {yr: {r["id"]: r["value"] for r in rows} for yr, _, rows in groups}
        old, new = by_year(before), by_year(after)
        self.assertEqual(old["2026-01"]["Ongoing"], 1)
        self.assertEqual(new["2026-01"]["Ongoing"], 0)
        self.assertEqual(new["2026-01"]["TA"], 1)
        self.assertEqual(new["2025-01"]["New"], 1)
        for year, values in new.items():
            self.assertEqual(set(old[year]), set(values))
            self.assertEqual(sum(v for k,v in values.items() if k!="all"), values["all"])

    def test_last_daily_observation(self):
        r = list(
            series(
                "petitions",
                {
                    "items": [
                        dict(
                            id="e-9999",
                            subject="New",
                            keywords=[],
                            deadline="2030-01-01",
                            history=[["2029-12-01", 10], ["2029-12-01", 12]],
                        )
                    ]
                },
                "file",
            )
        )
        self.assertEqual(r[0][2][0]["value"], 12)

    def test_present_only(self):
        r = list(
            series(
                "outages",
                dict(
                    version="20261208140000",
                    ambiguous=0,
                    events=[
                        dict(last="older"),
                        dict(last="20261208140000", history=[["x", ""]]),
                    ],
                ),
                "file",
            )
        )
        self.assertEqual(r[0][0], "2026-12-08T19:00:00Z")
        self.assertEqual([x["value"] for x in r[0][2]], [1, 0, 1])

    def test_zero_in_covered_year(self):
        r = list(
            series(
                "streets",
                dict(years=[2000, 2001], streets={"NEW ST": {"2001": 3}}),
                "file",
            )
        )
        self.assertEqual([x[2][0]["value"] for x in r], [0, 3])

class ResearchAndRoutes(unittest.TestCase):
    def test_separate_indexes(self):
        doc = {"years": [2020, 2021], "series": {
            "PubMed": {"ice cores": [0, 2]}, "SciX": {"ice cores": [4, 6]}}}
        for key, expected in [("medtitles", 0), ("scititles", 4)]:
            obs = list(series(key, doc, "url"))
            self.assertEqual(obs[0][0], "2020-01")
            self.assertEqual(obs[0][2][0]["id"], "ice-cores")
            self.assertEqual(obs[0][2][0]["value"], expected)
        doc["years"] = [2018, 2020]
        with self.assertRaises(ValueError):
            list(series("medtitles", doc, "url"))

    def test_no_peers_does_not_imply_zero_routes(self):
        data = {"observations": {"2025-01-01": {"a": [50, 9, 4, 2], "b": [10, 0, 2, 0],
                                                "c": [10, None, 2, 1]}}}
        obs = list(series("routetables", data, "url"))
        self.assertEqual([(r["id"], r["value"]) for r in obs[0][2]], [("a", 9)])
        data["observations"]["2025-01-01"]["a"][1] = -5
        with self.assertRaises(ValueError):
            list(series("routetables", data, "url"))


class CompanionRegister(unittest.TestCase):
    def test_companions_and_optional_services_have_distinct_public_endpoints(self):
        import json
        from urllib.parse import urlsplit, parse_qs
        from inputs import safe
        data = pathlib.Path(__file__).resolve().parents[1] / 'web' / 'data'
        rows = json.loads((data / 'companion-apis.json').read_text())
        self.assertEqual(len(rows), len({x['name'] for x in rows}))
        for record in rows:
            self.assertTrue(all(record[field].strip() for field in
                                ('refresh','use','join_fields','access','name','view','endpoint')))
            self.assertTrue(record['view'].startswith('https://coolcode.ca/'+record['tool']+'/'))
            for value in record.values():
                for link in value if isinstance(value, list) else [value]:
                    if isinstance(link, str) and link.startswith('https:'):
                        safe(link)
                        self.assertFalse({'hash', 'secret', 'x-amz-signature', 'app_key'} &
                                         {k.lower() for k in parse_qs(urlsplit(link).query)})
        urls = {x['endpoint'] for x in rows}
        guides = json.loads((data / 'source-guides.json').read_text())
        for guide in guides:
            candidate = guide.get('candidate_api', {})
            if candidate.get('tool'):
                self.assertNotIn(candidate['url'], urls)
                self.assertTrue(candidate['join_fields'])
                safe(candidate['url'])
                safe(candidate['view'])

    def test_canada_uses_monthly_public_cordis_releases(self):
        import json
        path = pathlib.Path(__file__).resolve().parents[1] / 'web/data/companion-apis.json'
        rows = [x for x in json.loads(path.read_text()) if x['tool']=='researchgrants']
        self.assertTrue(any(x['view'].endswith('&eu=canada') and 'Monthly' in x['refresh']
                            and x['endpoint'].endswith('.zip') for x in rows))
        for entry in rows:
            if 'listExtractions' in entry['endpoint']:
                self.assertNotIn('Monthly', entry['refresh'])


class PartnerSeries(unittest.TestCase):
    def test_missing_airport_counts_are_not_inferred(self):
        doc = dict(months=["2020-01", "2020-02", "2020-03"], airports=[
            dict(id="1", name="Airport", values=[[75, 25, 50], [7, 7, None], [0, 0, 0]])])
        data = list(series("localmovements", doc, "file"))
        self.assertEqual(data[0][2][0]["value"], 66.667)
        self.assertEqual([x[2] for x in data[1:]], [[], []])
        doc["airports"][0]["values"][1] = [7, 7, 3]
        with self.assertRaisesRegex(ValueError, "disagree"):
            list(series("localmovements", doc, "file"))

    def test_crop_total_is_national_and_province_zero_is_real(self):
        doc = {k: [[2020, n, 800, "", ""]] for k, n in
               {"1": 100, "8": 80, "10": 45, "11": 0, "12": None}.items()}
        year, _, rows = next(series("canolashare", doc, "file"))
        self.assertEqual(year, "2020-01")
        self.assertEqual({x["id"]: x["value"] for x in rows}, {"10": 45, "11": 0})

    def test_cordis_counts_distinct_participants_and_only_finished_years(self):
        projects = [[str(i), "", "", start, "", "", 0, [[j, 0] for j in ids]]
                    for i, (start, ids) in enumerate([
                        ("2024-01-01", [0, 0, 2]), ("2024-12-01", [0, 1]),
                        ("2025-01-01", [0]), ("", [0])])]
        doc = dict(checked="2025-12-01", canada=4, projects=projects,
                   organizations=[[0, 0, 0, 0, code] for code in ["CA", "CA", "GB"]])
        result, = series("cordisstarts", doc, "file")
        self.assertEqual(result[0], "2024-01")
        self.assertEqual([x["value"] for x in result[2]], [2, 1, 1])
        projects[0][0] = projects[1][0]
        with self.assertRaises(ValueError):
            list(series("cordisstarts", doc, "file"))

    def test_lda_groups_keep_the_senate_credit_and_access_date(self):
        doc = dict(checked="2026-01-15T01:02:03Z", notice="Publisher notice.",
                   source="https://lda.gov/api/v1/filings/", quarters=[
                       dict(year=2020, quarter=q, reports=40, amendments=3, noActivity=5)
                       for q in (1, 2)])
        first, second = series("uslobbyreports", doc, "file")
        self.assertEqual(second[0], "2020-04")
        self.assertEqual([r["value"] for r in first[2]], [5, 40, 3])
        for r in second[2]:
            self.assertIn("2026-01-15. Publisher notice.", r["attribution"])
        doc["quarters"].pop(0)
        with self.assertRaises(ValueError):
            list(series("uslobbyreports", doc, "file"))
