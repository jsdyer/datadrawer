import unittest, sys, io, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
from drawers.discovery import read
from pictures import fingerprint


class Discovery(unittest.TestCase):
    def test_missing(self):
        x = list(
            read(
                dict(id="hadcet", feed="x"),
                lambda *_: b"Year Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec Annual\n2000 -1 0 1 2 3 4 5 6 7 8 9 -99.9 -99.90",
            )
        )
        self.assertEqual([r["value"] for t, r in x][:2], [-1, 0])
        self.assertIsNone(x[-1][1]["value"])

    def test_pantry(self):
        f = io.BytesIO()
        with zipfile.ZipFile(f, "w") as z:
            z.writestr(
                "32100054.csv",
                "GEO,Food categories,UOM,SCALAR_FACTOR,STATUS,VALUE,REF_DATE,VECTOR,Commodity\nCanada,Food available,Litres per person per year,units,,0,2001,v1,Milk\nCanada,Food available adjusted for losses,kg,units,,5,2001,v2,Milk".replace(
                    "Litres per person per year", '"Litres per person, per year"'
                ),
            )
        x = list(read(dict(id="pantry", feed="x"), lambda *_: f.getvalue()))
        self.assertEqual(len(x), 1)
        self.assertEqual(x[0][1]["value"], 0)

    def test_shape(self):
        a = fingerprint([("a", -3), ("b", 0), ("c", 0)])
        self.assertEqual(a, fingerprint([("a", 10), ("b", 16), ("c", 16)]))
        self.assertEqual(a[1], "b")
        self.assertEqual(len(a[0]), 32)
        self.assertEqual(a[0][0], 0)
        self.assertEqual(a[0][-1], 255)


class MoreSources(unittest.TestCase):
    def test_ferry_keeps_metrics_separate_and_withholds_newest_month(self):
        data = b"Timestamp,Redemption Count,Sales Count\n2025-03-01T11:00:00,8,2\n2025-03-01T11:15:00,0,3\n2025-04-01T12:00:00,4,8"
        rows = list(read(dict(id="islands", feed="x"), lambda *_: data))
        self.assertEqual({t for t, r in rows}, {"2025-03"})
        self.assertEqual(
            {r["id"]: r["value"] for t, r in rows},
            {"redeemed": 8, "sold": 5, "redeemed-11": 8, "sold-11": 5},
        )

    def test_christmas_zero_trace_missing_and_estimate(self):
        import json

        src = dict(
            fields=[
                "SNOW_ON_GROUND",
                "TOTAL_SNOW",
                "MIN_TEMPERATURE",
                "MAX_TEMPERATURE",
            ],
            checked="2025-01-01",
            stations={"abc": {"2000": [[0, None], [0, "T"], [None, "M"], [-4, "E"]]}},
        )

        def fetch(k, u):
            return json.dumps(
                src if k == "christmassnow" else dict(stations=[["abc", "Sample"]])
            )

        x = list(read(dict(id="christmassnow", feed="x"), fetch))
        self.assertEqual([r["value"] for t, r in x], [0, None, None, -4])

class PlanetDiscovery(unittest.TestCase):
    def test_gaps_new_methods_and_partial_year(self):
        from drawers.discovery import planet_counts
        data=b"disc_year,discoverymethod\n2020,Transit\n2022,New Method\n2022,Transit\n2023,Transit\n"
        values={(year,r["id"]):r["value"] for year,r in planet_counts(data,2023,1)}
        self.assertEqual(values["2021","transit"],0)
        self.assertEqual(values["2022","new-method"],1)
        self.assertEqual(values["2022","all"],2)
        self.assertNotIn(("2023","all"),values)
        with self.assertRaises(ValueError):
            list(planet_counts(data,2023,5000))

class Ozone(unittest.TestCase):
    def test_missing_year_is_not_zero(self):
        from drawers.discovery import ozone_years
        data=b"Southern Hemisphere 07 September -- 13 October 21 September -- 16 October (mil km2) (DU)\n1979 0.1 225\n1981 0.6 209.5"
        rows=list(ozone_years(data))
        self.assertEqual(rows[1][1]["unit"],"DU")
        self.assertIsNone(rows[2][1]["value"])
        with self.assertRaises(ValueError):
            list(ozone_years(data.replace(b"(DU)",b"(kg)")))
