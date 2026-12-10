import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from drawers.fred import observations, parse


class Fred(unittest.TestCase):
    def test_matches_dates_before_averaging(self):
        a = parse([("2020-01-01", "2"), ("2020-01-02", "."), ("2020-01-03", "4")])
        b = {"2020-01-01": 3, "2020-01-02": 7}
        self.assertEqual(list(observations("yieldgap", [a, b])), [("2020-01", -1, 1)])

    def test_rejects_duplicates_and_missing(self):
        for data in [[], [("2020-01-01", "NaN")], [("2020-01-01", "2")] * 2]:
            with self.assertRaises(ValueError):
                parse(data)

    def test_monthly_series_preserve_units_and_gaps(self):
        from drawers.fred import SERIES
        for k in ("uscoffee", "uspower", "ushours", "usemployed"):
            self.assertEqual(len(SERIES[k]), 1)
            self.assertEqual(list(observations(k, [{"1990-01-01": .123, "1990-03-01": .145}])), [("1990-01", .123, 1), ("1990-03", .145, 1)])

    def test_dispatch_retries_only_failed_or_due_series_and_discards_old_inputs(self):
        import os, json, tempfile
        from unittest.mock import patch
        from archive import now, save
        from drawers import fred

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "inputs"
            names = {"usstarts": ["HOUST"], "usjobs": ["UNRATE"], "yieldgap": ["DGS10", "DGS2"]}
            for k in names:
                save(root / k / "about.json", {"minutes": 1440})
                save(root / k / "index.json", {
                    "checked": "2000-01-01T00:00:00Z" if k == "yieldgap" else now(),
                    "errors": ["unavailable"] if k == "usstarts" else [],
                })
            save(out / "HOUST", {"1990-01-01": 1})
            with patch.dict(os.environ, GITHUB_EVENT_NAME="workflow_dispatch",
                            FRED_API_KEY="test", FRED_INPUT=str(out)), \
                    patch.object(fred, "SERIES", names), \
                    patch.object(fred.urllib.request, "urlopen", side_effect=OSError) as fetch:
                fred.download(root, out)
                self.assertEqual(fetch.call_count, 3)
                self.assertEqual(json.loads((out / "selected.json").read_text()), ["usstarts", "yieldgap"])
                with self.assertRaisesRegex(ValueError, "unavailable"):
                    list(fred.records({"id": "usstarts"}))

    def test_collector_follows_selection_across_daily_boundary(self):
        import collect, os, tempfile
        from unittest.mock import patch
        from archive import save, read

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            save(root / "selected.json", [])
            save(root / "usstarts/about.json", {"reader": "fred", "minutes": 1440})
            save(root / "usstarts/index.json", {"checked": "2000-01-01T00:00:00Z", "errors": []})
            save(root / "status.json", {"drawers": {"usstarts": {"periods": 1, "errors": []}}})
            with patch.object(collect, "DATA", root), patch.dict(os.environ, FRED_INPUT=tmp), \
                    patch.object(collect, "finish"), patch.object(collect, "import_module") as load:
                collect.collect()
                load.assert_not_called()
                self.assertNotIn("attempted", read(root / "usstarts/index.json"))
