import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read, save
from drawers import historical
from drawers.international import complaints, failures, food, renewables
from pictures import milestone


class International(unittest.TestCase):
    def test_failures_require_complete_file_before_zeroes(self):
        meta = {"states": {"TX": "Texas", "CA": "California"}}
        data = dict(
            meta=dict(total=3, parameters=dict(filters=""),
                      index=dict(createTimestamp="1936-04-01T00:00:00Z")),
            totals=dict(count=3),
            data=[dict(data=dict(ID=str(i), FAILYR=str(y), FAILDATE=f"1/1/{y}",
                                 PSTALP="TX", RESTYPE=kind))
                  for i, (y, kind) in enumerate([(1934, "FAILURE"), (1934, "ASSISTANCE"),
                                                (1936, "FAILURE")])],
        )
        rows = {(t, r["id"]): r["value"] for t, r in failures(meta, json.dumps(data))}
        self.assertEqual(rows["1934", "US"], 1)
        self.assertEqual(rows["1935", "TX"], 0)
        self.assertNotIn(("1936", "US"), rows)
        data["data"].pop()
        with self.assertRaises(ValueError):
            list(failures(meta, json.dumps(data)))

    def test_only_exact_public_complaint_totals(self):
        data = dict(timed_out=False, _shards=dict(total=2, successful=2, failed=0),
                    _meta=dict(license="CC0", is_data_stale=False, has_data_issue=False,
                               total_record_count=500),
                    hits=dict(total=dict(relation="eq", value=40), hits=[]))
        def collect():
            return list(complaints(dict(first_year=2024, feed="https://example.org/"),
                                   lambda *_: json.dumps(data), 2025))
        [(year, r)] = collect()
        self.assertEqual((year, r["value"]), ("2024", 40))
        self.assertIn("size=0", r["source"])
        self.assertIn("date_received_max=2024-12-31", r["source"])
        data["hits"]["total"]["relation"] = "gte"
        with self.assertRaises(ValueError):
            collect()
        data["hits"]["total"]["relation"] = "eq"
        data["_meta"]["is_data_stale"] = True
        with self.assertRaises(ValueError):
            collect()

    def test_extra_grocery_and_missing_price(self):
        raw = (b"series_id\tyear\tperiod\tvalue\tfootnote_codes\n"
               b"extra \t2025\tM10\t-\tX\nextra \t2025\tM11\t 1.125\t\n")
        meta = dict(foods=dict(extra="Extra food"))
        [(month, r)] = food(meta, raw)
        self.assertEqual((month, r["value"]), ("2025-11", 1.125))
        meta["foods"]["missing"] = "Other food"
        with self.assertRaises(ValueError):
            list(food(meta, raw))

    def test_sparse_eurostat_uses_positions_and_keeps_provisional_above_100(self):
        axes = dict(freq=["A"], nrg_bal=["REN_ELC"], unit=["PC"],
                    geo=["NO", "DK"], time=["2023", "2024"])
        data = dict(source="ESTAT", id=list(axes), size=[1, 1, 1, 2, 2],
                    dimension={k: dict(category=dict(
                        index={code: i for i, code in enumerate(keys)},
                        label={code: code for code in keys})) for k, keys in axes.items()},
                    value={"1": 108.2, "3": 60}, status={"1": "p"})
        [(year, r)] = renewables(dict(areas=["NO"]), json.dumps(data))
        self.assertEqual((year, r["value"], r["detail"]), ("2024", 108.2, "Provisional"))
        data["dimension"]["unit"]["category"]["index"] = {"GWH": 0}
        with self.assertRaises(ValueError):
            list(renewables(dict(areas=["NO"]), json.dumps(data)))

    def test_lost_series_aborts_whole_download_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(historical, "DATA", Path(tmp)):
            save(Path(tmp) / "worldpop" / "old.json",
                 [dict(hash="old", rows=[dict(id="A"), dict(id="B")])])
            index = dict(latest={"2000-01": dict(file="old.json", hash="old")})
            meta = dict(id="worldpop", period="year", retain_coverage=True)
            with patch.object(historical, "records", return_value=[
                ("1999", dict(id="A")), ("2000", dict(id="A"))
            ]), self.assertRaisesRegex(ValueError, "Missing previously recorded"):
                next(historical.collect_source(meta, None, index, []))

    def test_crossing_needs_two_actual_readings(self):
        i, text = milestone([["a", 5, None], ["b", 5, 5], ["c", 7, 6]],
                            ["a", "b", "c"], "overtake", "people", ["A", "B"])
        self.assertEqual(i, 2)
        self.assertIn("A ahead of B", text)

    def test_tour_stories_have_reviewed_sources(self):
        cfg = read(DATA.parent / "stories.json")
        keys = {s["k"] for s in cfg["stories"] if s.get("world")}
        self.assertTrue({"usfood", "usfailures", "euenergy", "uscomplaints",
                         "worldpop", "poweraccess"} <= keys <= cfg["publicSources"].keys())
        for k in keys:
            self.assertEqual(cfg["publicSources"][k], read(DATA / k / "about.json")["url"])
