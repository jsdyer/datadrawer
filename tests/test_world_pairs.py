import sys
from pathlib import Path
from unittest import TestCase

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "scripts"))
from archive import read
from inputs import inventory, api_register
from registers import split_charts
from world import TOPICS, series, assemble


class Comparisons(TestCase):
    def test_declared_sources_and_saved_values(self):
        drawers = {}
        for topic, key in TOPICS.items():
            base = root / "web" / "data" / key
            dates = read(base / "index.json")["latest"]
            drawers[key] = dict(read(base / "about.json"), first=min(dates), last=max(dates))
            result = series(base, topic)
            if topic == "cars":
                share, count, total = result["places"]["electric"]["2025-05"]
                self.assertAlmostEqual(share, 100*count/total, places=5)
                self.assertGreaterEqual(share, 5)
            elif topic == "fisheries":
                self.assertEqual(result["places"]["CA-ALL"]["2015-01"][0], 100)
                self.assertIn("SPC-SWO", result["places"])
                self.assertIn("GL-CRAB", result["places"])
            elif topic == "oil":
                _, average, unit, _, volume, days = result["places"]["CA-NL"]["2016-02"]
                self.assertEqual(days, 29)
                self.assertAlmostEqual(average, volume / days, places=2)
            elif topic == "sales":
                percent, count, total, _ = result["places"]["CAN"]["2019-01"]
                self.assertAlmostEqual(percent, count/total*100, places=4)
            elif topic == "mines":
                self.assertEqual(result["places"]["CA-CU"]["2019-01"][0], 100)
                self.assertEqual(result["places"]["CD-CU"]["2023-01"][:3], [200.09, 2842022, "tonnes"])
                self.assertEqual(result["places"]["CA-CO"]["2023-01"][2], "tonnes")
            elif topic == "banknotes":
                percent, amount, total, currency, code = result["places"]["CA-100"]["2025-01"]
                self.assertAlmostEqual(percent, 100 * amount/total, places=7)
                self.assertEqual((currency, code), ("CAD", "K1H"))
                self.assertEqual(result["places"]["JP-10000"]["2025-01"],
                                 [92.53, None, None, "JPY", "MACCV2@01"])
                for code, years in result["places"].items():
                    if code.startswith("JP-"):
                        for share, amount, total, currency, source in years.values():
                            self.assertEqual((share, amount, total, currency), (round(share, 2), None, None, "JPY"))
                            self.assertTrue(source.startswith("MACCV2"))
            elif topic == "municipal":
                v = result["places"]["CA-5915022"]["2020-01"]
                self.assertAlmostEqual(v[0], 100 * v[1]/v[2], delta=0.005)
                self.assertEqual(v[3], "CAD")
                self.assertEqual(result["places"]["ZA-CPT"]["2020-01"][4], "30 Jun 2020")
                self.assertEqual(result["groups"]["CA-BC"], "local sector")
            elif topic not in {"morocco", "cape"}:
                self.assertIn("CAN", result["places"])
            self.assertEqual(set(result["labels"]), set(result["places"]))
        directory = inventory(drawers, [])
        charts, refs, _ = split_charts(directory, api_register(directory, []))
        providers = {row["name"]: row["collections"] for row in charts["active"]}
        self.assertEqual({c["id"] for c in providers["Bank of Canada Valet"]},
                         {"banknotes", "pricepace", "andesrates"})
        self.assertFalse(any("DATA.GO.KR" in k for k in providers))
        self.assertTrue(any("DATA.GO.KR" in s["name"] for s in refs["other_inputs"]))
        self.assertEqual(len(providers["Statistics Sweden PxWeb"]), 1)
        self.assertIn("TAB6654", providers["Statistics Sweden PxWeb"][0]["additional_requests"][0]["url"])
        self.assertEqual({r["kind"] for r in refs["other_inputs"]}, {"Published file", "Published table"})


    def test_merged_prices_and_separate_measures(self):
        base = root / "web/data"
        prices = assemble(base, "prices")
        self.assertGreaterEqual(len(prices["places"]), 71)
        self.assertEqual(prices["places"]["CA-VAN"]["2026-10"], [2.5,162.3,166.4,"v41692930"])
        self.assertEqual(prices["places"]["HK"]["2026-10"], [2.2])
        self.assertEqual(prices["drawerFor"]["CAN"], "localcpi")
        self.assertEqual(prices["groups"]["CA-HFX"], "Canada · urban areas")
        self.assertEqual(prices["groups"]["CA-BC"], "Canada · provinces")
        self.assertEqual(prices["groups"]["CA-RENT"], "Canada · categories")
        for code in ("PH", "MY", "JP", "PH-LOW-RICE","HK","HK-A"):
            self.assertEqual(prices["drawerFor"][code], "asiaprices")
        self.assertEqual(prices["places"]["PH"]["2026-11"], [7.4])
        self.assertEqual(prices["places"]["PH-LOW"]["2026-11"], [9.1])
        self.assertEqual(prices["drawerFor"]["BR-FOOD"], "brazilprices")
        self.assertEqual(prices["drawerFor"]["ARFOOD"], "argprices")
        self.assertEqual(prices["places"]["ARG"]["2024-04"], [289.4])
        self.assertEqual(assemble(base, "morocco")["groups"]["RAK"], "destination")
        self.assertEqual(assemble(base, "cape")["places"]["system"]["2026-04"][1][:7], "2026-04")
        self.assertEqual(len(assemble(base, "policy")["places"]), 17)
