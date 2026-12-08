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
