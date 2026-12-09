import json, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from drawers.tool_exports import records, source


def read(key, data):
    return list(
        records(
            {"id": key, "feed": "export", "url": "https://www150.statcan.gc.ca/"},
            lambda k, u: json.dumps(data),
        )
    )


class ToolExports(unittest.TestCase):
    def test_fiscal_closure_and_zero(self):
        d = dict(
            count=2,
            years=["2025-26"],
            sources={"2025-26": "https://open.canada.ca/data"},
            sites={"Park A": {"2025-26": 0}, "Park B": {"2025-26": "TC"}},
        )
        a, b = read("parkcounts", d)
        self.assertEqual((a[0], a[1]["value"], b[1]["value"]), ("2025", 0, None))
        d["sites"]["Park A"] = {"2025-27": 10}
        with self.assertRaises(ValueError):
            read("parkcounts", d)

    def test_preliminary_and_unavailable_tuition(self):
        d = dict(
            preliminary=["2026/2027"],
            tuition={"Law": {"Ontario": {"2025/2026": "..", "2026/2027": 123}}},
        )
        a, b = read("fees", d)
        self.assertIsNone(a[1]["value"])
        self.assertEqual(b[1]["id"], "Law|Ontario")
        self.assertIn("preliminary", b[1]["detail"])
        d["tuition"]["Law"]["Ontario"]["2026/27"] = 500
        with self.assertRaises(ValueError):
            read("fees", d)

    def test_complete_rankings_preserve_species_and_admit_new_names(self):
        def group():
            return dict(
                kind="published",
                url="https://ckan0.cf.opendata.inter.prod-toronto.ca/file",
                rows=[[str(i), 201 - i, i] for i in range(1, 201)],
            )

        d = {"2025-cat": group(), "2025-dog": group()}
        d["2025-dog"]["rows"][-1][0] = "New name"
        result = read("petlicences", d)
        self.assertEqual(result[0][1]["id"], "cat|1")
        self.assertEqual(result[-1][1]["id"], "dog|New name")
        d["2025-dog"]["rows"].pop()
        with self.assertRaises(ValueError):
            read("petlicences", d)
        del d["2025-cat"]
        with self.assertRaises(ValueError):
            read("petlicences", d)

    def test_tenths_of_a_cent_and_exact_page(self):
        url = "https://publications.gc.ca/book.pdf#page=12"
        d = dict(
            items={"bread": ["Bread", "lb"]}, periods={"1914": {"bread": [43, url]}}
        )
        _, r = read("grocer", d)[0]
        self.assertEqual(
            (r["value"], r["unit"], r["source"]), (4.3, "Canadian cents per pound", url)
        )
        d["items"]["bread"][1] = "kg"
        with self.assertRaises(ValueError):
            read("grocer", d)
        d["items"]["bread"][1] = "lb"
        d["periods"]["1914"]["bread"][1] = url.split("#")[0]
        with self.assertRaises(ValueError):
            read("grocer", d)

    def test_reject_lookalike_or_unsecured_publisher(self):
        for url in (
            "https://notopen.canada.ca/",
            "https://open.canada.ca.example/",
            "http://open.canada.ca/",
            "https:///missing",
        ):
            with self.assertRaises(ValueError):
                source(url, "open.canada.ca")
