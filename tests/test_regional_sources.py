"""Check dates, missing readings, grouping and publisher evidence in regional series."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.regional_sources import blossoms, pix, reservoirs


class RegionalSourcesTest(unittest.TestCase):
    def test_jma_pairs_regular_specimens_and_preserves_both_source_links(self):
        m = read(DATA / "jmasakura/about.json")
        m.update(stations={"extra": {"code": "999", "name": "試験"}}, labels={"extra": "Example"})
        pages = {}
        links = []
        for key, spec in m["stages"].items():
            label = spec["name"]
            links.append(f'<a href="{key}_08.html">{spec["link_label"]}</a>')
            # First year flagged, second usable, third missing, fourth from the newer table.
            value = "329" if key == "open" else "403"
            table = f'{spec["kind"]},{label}\n番号,地点名,2022,rm,2023,rm,2024,rm,2025,e,平年値\n'
            pages["jma-" + key] = (table + f"999,試験,{value},3,{value},9,0,0,0,0,326\n").encode("cp932")
            newer = "4 1" if key == "open" else "4 3"
            pages["jma-" + key + "-recent"] = (
                f"<title>{label}日</title><pre>地点名 2022 2023 2024 2025 平年値 代替種目\n"
                f"試験 * 3 21 3 23 - {newer} 3 26</pre>").encode()
        pages["jma-directory"] = "".join(links).encode()
        values = dict(blossoms(m, lambda key, url: pages[key]))
        self.assertEqual({k: v["value"] for k, v in values.items()}, {"2023": 5, "2025": 2})
        self.assertTrue(values["2023"]["source"].endswith("/005.csv"))
        self.assertTrue(values["2023"]["opening_source"].endswith("/004.csv"))
        self.assertTrue(values["2025"]["opening_source"].endswith("/open_08.html"))
        self.assertIn("2025-04-03", values["2025"]["detail"])
        pages["jma-full-recent"] = pages["jma-full-recent"].replace(b"4 3", b"3 19")
        with self.assertRaisesRegex(ValueError, "precedes"):
            list(blossoms(m, lambda key, url: pages[key]))

    def test_reservoirs_keep_the_actual_last_date_and_city_aggregate(self):
        m = read(DATA / "capedams/about.json")
        m.update(fields={"system": "major_grossperc", "extra": "example_grossperc"},
                 labels={"system": "Combined", "extra": "Additional dam"})
        item = json.dumps(dict(id=m["item"], orgId=m["organisation"], owner="cctgis",
                               type="Feature Service", url="https://example.org/FeatureServer/13"))
        rows = "day,major_grossperc,example_grossperc\n2020/02/27 00:00:00+00,101.3,\n2020/02/02 00:00:00+00,80.6,23\n2020/01/31 00:00:00+00,75,0\n"
        def fetch(key, url):
            return item if key == "cape-item" else rows.encode()
        data = {(p, r["id"]): r for p, r in reservoirs(m, fetch)}
        self.assertEqual(data["2020-02", "system"]["value"], 101.3)
        self.assertIn("2020-02-27", data["2020-02", "system"]["detail"])
        self.assertIsNone(data["2020-02", "extra"]["value"])
        self.assertEqual(data["2020-01", "extra"]["value"], 0)
        rows += "2020/02/27 00:00:00+00,73,61\n"
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            list(reservoirs(m, fetch))

    def test_pix_paging_reconciles_every_month_and_rejects_gaps(self):
        m = read(DATA / "brazilpix/about.json")
        a = {"DataGraficosPix": "2020-11-30", **dict(zip(m["fields"].values(), [7, 5, 2]))}
        b = {**a, "DataGraficosPix": "2020-12-31"}
        pages = [{"value": [a], "@odata.nextLink": "?page=2"}, {"value": [b]}]
        def fetch(key, url):
            return json.dumps(pages[int(key.removeprefix("pix-")) - 1])
        values = list(pix(m, fetch))
        self.assertEqual(len(values), 6)
        self.assertEqual(values[-1][1]["source"], m["feed"].split("?")[0] + "?page=2")
        b["qtdUsuariosPessoaFisica"] = 6
        with self.assertRaisesRegex(ValueError, "reconcile"):
            list(pix(m, fetch))
        b.update(qtdUsuariosPessoaFisica=5, DataGraficosPix="2021-01-31")
        with self.assertRaisesRegex(ValueError, "Missing month"):
            list(pix(m, fetch))
        pages[0]["@odata.nextLink"] = "https://example.net/stat"
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            list(pix(m, fetch))
