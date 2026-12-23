import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read, save
from drawers import historical
from drawers.international import complaints, failures, food, renewables, outlook, treasury, water
from drawers.experiments import anchors
from pictures import milestone
from plots import draw


class International(unittest.TestCase):
    def test_treasury_keeps_both_dates_and_uses_last_balance(self):
        records = [dict(record_date=f"{y}-01-01", debt_outstanding_amt="100.10")
                   for y in range(1790, 1844)]
        records.insert(0, dict(record_date="1843-07-01", debt_outstanding_amt="150.24"))
        packet = {"data": records, "meta": {"total-pages": 1, "total-count": len(records)}}
        data = dict(treasury({"id": "usdebt"}, json.dumps(packet)))
        self.assertEqual(data["1843"]["value"], 150.24)
        self.assertEqual(data["1843"]["records"]["1843-01-01"], "100.10")
        packet["meta"]["total-pages"] = 2
        with self.assertRaises(ValueError):
            list(treasury({"id": "usdebt"}, json.dumps(packet)))

    def test_log_equal_ratios_have_equal_spacing(self):
        def plot(first):
            return draw("log", "night", [["a", first], ["b", 100], ["c", 10000]],
                        [0, 1, 2], set(), ["a", "b", "c"], "test", [])[1]
        a, b, c = plot(1)
        self.assertAlmostEqual(a[1] - b[1], b[1] - c[1], places=1)
        with self.assertRaises(ValueError):
            plot(0)

    def test_outlook_uses_edition_cutoff_and_verifies_units(self):
        meta = dict(id="realgrowth", series="X", catalogue="list", feed="values",
                    countries={"CAN": "Canada", "AUS": "Australia"}, measure="Growth")
        info = dict(source="World Economic Outlook (April 2025)", unit="Annual percent change",
                    dataset="WEO", label="Growth")
        def fetch(_, url):
            if url == "list":
                return json.dumps(dict(indicators=dict(X=info)))
            return json.dumps(dict(values=dict(X={k: {"2024": -1, "2025": 3, "2026": 4}
                                                  for k in meta["countries"]})))
        self.assertEqual([(t, r["id"], r["value"]) for t, r in outlook(meta, fetch)],
                         [("2024", "CAN", -1), ("2024", "AUS", -1)])
        info["unit"] = "Index"
        with self.assertRaises(ValueError):
            list(outlook(meta, fetch))

    def test_water_uses_only_total_preserves_values_above_100_and_rejects_partial(self):
        meta = dict(series="X", catalogue="list", feed="fields?x=1", areas=["818"])
        total = dict(dimensions={"Reporting Type": "G", "Activity": "TOTAL"},
                     geoAreaCode="818", geoAreaName="Egypt", timePeriodStart=2020,
                     attributes={"Units": "PERCENT", "Nature": "E", "Observation Status": "A"},
                     series="X", indicator=["6.4.2"], source="Example (FAO)", value="110")
        packet = dict(totalPages=1, pageNumber=1, totalElements=2,
                      data=[total, dict(total, dimensions={"Activity": "OTHER"})])
        def fetch(_, url):
            return json.dumps([dict(code="X", release="2026.Q3")] if url == "list" else packet)
        [(year, r)] = water(meta, fetch)
        self.assertEqual((year, r["value"], r["release"]), ("2020", 110, "2026.Q3"))
        packet["totalPages"] = 2
        with self.assertRaises(ValueError):
            list(water(meta, fetch))

    def test_map_checks_sheet_identity_and_point_bounds(self):
        m = dict(id="demo", image="sheet", page="library", data="url", library="Library")
        points = [dict(properties=dict(resourceCoords=[i, i]),
                       geometry=dict(type="Point", coordinates=[i, i])) for i in range(3)]
        sheet = dict(id="sheet", width=20, height=20)
        source = dict(id="https://annotations.allmaps.org/maps/demo", target=dict(source=sheet),
                      body=dict(features=points))
        def read_map():
            return anchors({"maps": {"Another place": m}}, lambda *_: json.dumps(source))
        self.assertEqual(read_map()[1], 1)
        sheet["id"] = "another"
        with self.assertRaises(ValueError):
            read_map()
        sheet["id"] = "sheet"
        points[0]["properties"]["resourceCoords"][0] = 21
        with self.assertRaises(ValueError):
            read_map()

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
                         "worldpop", "poweraccess"} <= keys)
        for k in keys:
            d = read(DATA / k / "about.json")
            source = "independentSources" if d.get("independent") else "publicSources"
            self.assertEqual(cfg[source][k], d["url"])
            self.assertFalse(k in cfg["independentSources"] and k in cfg["publicSources"])

    def test_reviewed_telecom_withdrawals(self):
        for key, count in (("internet", 5), ("phones", 11), ("broadband", 9)):
            indicator = read(DATA / key / "about.json")["indicator"]
            digest, reviewed = historical.WDI_REVIEW[indicator]
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
            self.assertEqual(sum(map(len, reviewed.values())), count)

    def test_reviewed_vancouver_revision_requires_entire_month(self):
        from archive_integrity import check_replacement
        areas = ["Area unspecified", "Arbutus Ridge", "Downtown", "Dunbar-Southlands", "Fairview",
                 "Grandview-Woodland", "Hastings-Sunrise", "Kensington-Cedar Cottage", "Kerrisdale",
                 "Killarney", "Kitsilano", "Marpole", "Mount Pleasant", "Oakridge", "Renfrew-Collingwood",
                 "Riley Park", "Shaughnessy", "Strathcona", "Sunset", "Victoria-Fraserview", "West End",
                 "West Point Grey"]
        counts = [3,14,50,24,15,17,44,52,7,20,22,16,13,26,31,22,5,3,34,22,19,17]
        records = [dict(yearmonth="2022-10", geolocalarea=a, n=n) for a, n in zip(areas, counts)]
        before = [dict(id="South Cambie", name="South Cambie", value=2)]

        def load(data):
            meta = read(DATA / "vanpermits/about.json")
            return [r for _, r in historical.records(meta, lambda *_: json.dumps(data))]

        after = load(records[::-1])
        self.assertEqual(check_replacement(before, after, "2022-10"), 1)
        self.assertEqual(after[-1]["value"], 476)
        for partial in (records[:-1], [dict(records[0], n=1), *records[1:]]):
            with self.assertRaisesRegex(ValueError, "Previously published row missing"):
                check_replacement(before, load(partial), "2022-10")

    def test_reviewed_wdi_blanks_require_the_exact_download_and_cell(self):
        import io
        import zipfile
        from archive import sha
        from archive_integrity import check_replacement

        indicator = "FP.CPI.TOTL.ZG"
        meta = dict(id="annualcpi", indicator=indicator, feed="https://api.worldbank.org/",
                    period="year")
        index = dict(latest={"1963-01": dict(file="1960s.json", hash="old")})
        header = '"Country Name","Country Code","Indicator Code","1962","1963"\n'
        main = f'"Canada","CAN","{indicator}","1","2"\n'
        thai = f'"Thailand","THA","{indicator}","3",""\n'
        main += f'"United States","USA","{indicator}","7","8"\n'
        reviewed = header + main + thai

        def load(csv):
            contents = io.BytesIO()
            with zipfile.ZipFile(contents, "w") as z:
                z.writestr(f"API_{indicator}_DS2.csv", csv)
            with patch.object(historical, "get", return_value=contents.getvalue()):
                return list(historical.collect_source(meta, None, index, []))[-1][2]

        with tempfile.TemporaryDirectory() as tmp, patch.object(
            historical, "DATA", Path(tmp)
        ), patch.dict(historical.WDI_REVIEW, {indicator: (sha(reviewed), {"THA": (1963,)})}):
            path = Path(tmp) / "annualcpi/1960s.json"
            before = [dict(id="THA", name="Thailand", value=7)]
            save(path, [dict(hash="old", rows=before)])
            after = load(reviewed)
            self.assertIsNone(after[-1]["value"])
            self.assertEqual(check_replacement(before, after, "1963-01"), 1)
            later = reviewed.replace('"1"', '"4"')
            with self.assertRaisesRegex(ValueError, "Missing previously"):
                load(later)
            # A later file may repeat an explicit blank only while it is still blank.
            save(path, [dict(hash="old", rows=after)])
            self.assertEqual(load(later), after)
            self.assertEqual(load(later.replace('"3",""', '"3","0"'))[-1]["value"], 0)
            for malformed in (header + main, later.replace('"3",""', '"3"'),
                              later.replace('"4","2"', '"4",""'),
                              later.replace('"THA"', '"XXX"')):
                with self.subTest(file=malformed), self.assertRaisesRegex(ValueError, "Missing previously"):
                    load(malformed)
