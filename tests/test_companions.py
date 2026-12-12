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
        self.assertEqual(
            [(a["id"], a["value"]) for a in r[0][2]], [("all", 1), ("CA", 1)]
        )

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
