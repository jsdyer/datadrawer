import io, json, sys, unittest, zipfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "scripts"))
from drawers.fields_and_books import books, crops
from plots import draw


class PublicRecords(unittest.TestCase):
    def test_extra_title_and_exact_month(self):
        meta = {
            "feed": "https://data.seattle.gov/resource/tmmm-ytt6.json",
            "books": {"extra": ["A & B", "O'Neill"]},
        }

        def fetch(key, url):
            params = parse_qs(urlparse(url).query)
            self.assertEqual(params["title"], ["A & B"])
            self.assertEqual(params["creator"], ["O'Neill"])
            self.assertEqual(params["materialtype"], ["EBOOK"])
            self.assertEqual(params["$group"], ["checkoutyear,checkoutmonth"])
            return json.dumps(
                [
                    dict(checkoutyear=2011, checkoutmonth=m, total=4, records=2)
                    for m in (1, 3)
                ]
            )

        rows = list(books(meta, fetch))
        self.assertEqual([t for t, r in rows], ["2011-01", "2011-03"])
        self.assertIn("checkoutmonth=3", rows[1][1]["source"])
        with self.assertRaises(ValueError):
            list(books(meta, lambda *_: b"[]"))

    def test_units_and_vector(self):
        def archive(unit):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr(
                    "32100359.csv",
                    "REF_DATE,GEO,Harvest disposition,Type of crop,UOM,SCALAR_FACTOR,VECTOR,VALUE,STATUS\n"
                    f"2000,Canada,Seeded area (hectares),Test,{unit},units,v1,310,p\n"
                    f"2001,Canada,Seeded area (hectares),Test,{unit},units,v1,,..\n",
                )
            return buf.getvalue()

        meta = {"crops": {"v1": "Test"}}
        self.assertEqual(
            [r["value"] for t, r in crops(meta, archive("Hectares"))], [310]
        )
        with self.assertRaises(ValueError):
            list(crops(meta, archive("Acres")))

    def test_public_selection_requires_a_reviewed_url(self):
        config = json.loads((root / "web/stories.json").read_text())
        sources = config["publicSources"]
        for k, url in sources.items():
            data = json.loads((root / "web/data" / k / "about.json").read_text())
            self.assertEqual(url, data["url"])
            self.assertTrue(
                url.startswith("https://") and data["notes"] and data["publisher"]
            )
        self.assertFalse(
            set(sources)
            & {"perimeter", "rackrates", "webcookies", "webeditions", "ports"}
        )
        self.assertTrue({"seattle", "sown", "sun", "pop"} <= set(sources))

    def test_lollipops_use_zero_baseline_and_real_dates(self):
        points = [["2000", 1], ["2001", 4], ["2003", 0]]
        svg, pos = draw(
            "lollipops",
            "night",
            points,
            [0, 1, 3],
            {2},
            ["2000", "2001", "2003"],
            "test",
            [],
        )
        self.assertEqual(svg.count("<circle"), 3)
        self.assertGreater(pos[2][0] - pos[1][0], pos[1][0] - pos[0][0])
        self.assertGreater(pos[2][1], pos[0][1])
