"""Check source definitions that would change a public count or misidentify a join."""
import json
import sys
import unittest
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.civic_files import bc_libraries, canadian_statistics
from drawers.civic_queries import historical_charts, lei_registrations, stop_searches
from inputs import inventory


def metadata(key):
    return read(DATA / key / "about.json")


class CivicSourcesTest(unittest.TestCase):
    def test_statistical_scale_and_preliminary_reading(self):
        m = metadata("cahealthspend")
        m["vectors"] = {"bc": m["vectors"]["bc"]}
        point = dict(refPer="2024-01-01", frequencyCode=12, scalarFactorCode=m["scalar"],
                     symbolCode=1, securityLevelCode=0, value=29.0, releaseTime="2025-10-03")
        response = [dict(status="SUCCESS", object=dict(productId=m["product"], vectorId=m["vectors"]["bc"],
                                                       vectorDataPoint=[point]))]

        def readings():
            def fetch(key, url, body):
                self.assertEqual((url, body), (m["feed"], m["request"]["body"]))
                return json.dumps(response)
            return list(canadian_statistics(m, fetch))

        (year, reading), = readings()
        self.assertEqual((year, reading["id"], reading["value"], reading["observation_flag"]),
                         ("2024", "bc", 29.0, "preliminary"))
        self.assertIn(str(m["product"]), reading["source"])
        point["scalarFactorCode"] = 0
        with self.assertRaisesRegex(ValueError, "scale"):
            readings()
        response.clear()
        with self.assertRaisesRegex(ValueError, "Missing statistical vector"):
            readings()

    def test_bc_library_symbol_and_missing_survey_response(self):
        m = metadata("bclibvisits")
        m["symbols"] = {"fraser": "BABF"}
        url = "https://" + m["download_host"] + "/survey.csv"
        package = dict(success=True, result=dict(id=m["package"], resources=[dict(id=m["resource"], url=url)]))
        entries = "BABF,2021,n.d.\nBABF,2022,0\nBABF,2023,\"2,318\"\nBVA,2023,12\n"

        def fetch(key, address):
            if address == m["feed"]:
                return json.dumps(package)
            self.assertEqual(address, url)
            return ("101 Library Symbol,Period," + m["column"] + "\n" + entries).encode()

        self.assertEqual([(t, r["value"]) for t, r in bc_libraries(m, fetch)], [("2022", 0), ("2023", 2318)])
        entries += "BABF,2023,2318\n"
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            list(bc_libraries(m, fetch))

    def test_police_force_uses_local_month_and_saves_only_totals(self):
        m = metadata("uksearches")
        records = [dict(datetime="2025-05-31T23:10:00+00:00", outcome_object={"id": "bu-arrest"},
                        age_range="25-34"), dict(datetime="2025-06-30T22:15:00+00:00", outcome_object=None)]

        def fetch(key, url):
            if key == "police-coverage":
                return json.dumps([{"date": "2025-06", "stop-and-search": [m["force"]]},
                                   {"date": "2025-05", "stop-and-search": []}])
            self.assertEqual(parse_qs(urlsplit(url).query), {"force": [m["force"]], "date": ["2025-06"]})
            return json.dumps(records)

        rows = list(stop_searches(m, fetch))
        self.assertEqual([(t, r["id"], r["value"]) for t, r in rows],
                         [("2025-06", "searches", 2), ("2025-06", "arrests", 1)])
        self.assertNotIn("age_range", json.dumps(rows))
        records[0]["datetime"] = "2025-05-31T19:00:00+00:00"
        with self.assertRaisesRegex(ValueError, "period"):
            list(stop_searches(m, fetch))

    def test_historical_charts_count_unique_dated_images(self):
        m = dict(metadata("noaacharts"), minimum_images=2)
        entries = [("1000", 1890), ("1000", 1890), ("1001", 1892), ("1002", 0)]

        def fetch(*args):
            headings = [""] * 4 + ["Location", "Type", "Year Published"]
            head = "".join(f"<th>{s}</th>" for s in headings)
            rows = []
            for ident, year in entries:
                cells = [""] * 4 + [m["state"], m["chart_type"], year, "", "", "", ident]
                rows.append("<tr>" + "".join(f"<td>{v}</td>" for v in cells) + "</tr>")
            return f'<table id="chartTable"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table>'

        self.assertEqual([(t, r["value"]) for t, r in historical_charts(m, fetch)],
                         [("1890", 1), ("1891", 0), ("1892", 1)])
        entries.append(("1000", 1891))
        with self.assertRaisesRegex(ValueError, "Conflicting publication"):
            list(historical_charts(m, fetch))

    def test_lei_country_year_and_consistent_publication(self):
        year = date.today().year - 1
        m = dict(metadata("leiregistrations"), start_year=year)
        releases = {"CA": "2025-12-01", "US": "2025-12-01"}
        countries = {"CA": "CA", "US": "US"}

        def fetch(key, url):
            q = parse_qs(urlsplit(url).query)
            country, = q["filter[entity.legalAddress.country]"]
            self.assertEqual(q["filter[registration.initialRegistrationDate]"],
                             [f"{year}-01-01T00:00:00Z..{year}-12-31T23:59:59Z"])
            attributes = dict(entity={"legalAddress": {"country": countries[country]}},
                              registration={"initialRegistrationDate": str(year) + "-03-04"})
            return json.dumps(dict(data=[dict(attributes=attributes)],
                                   meta=dict(goldenCopy={"publishDate": releases[country]}, pagination={"total": 7})))

        self.assertEqual([(r["id"], r["value"]) for _, r in lei_registrations(m, fetch)], [("CA", 7), ("US", 7)])
        releases["US"] = "2025-12-02"
        with self.assertRaisesRegex(ValueError, "release changed"):
            list(lei_registrations(m, fetch))
        countries["CA"] = "US"
        with self.assertRaisesRegex(ValueError, "filter failed"):
            list(lei_registrations(m, fetch))

    def test_register_identifies_actual_requests_and_future_joins(self):
        d = inventory(read(DATA / "status.json")["drawers"], [])
        self.assertEqual(d["uscismedians"]["method"], "review")
        self.assertEqual(d["imlsvisits"]["method"], "file")
        spec = d["cacsi"]["request"]
        self.assertEqual(spec["method"], "POST")
        self.assertEqual({v["vectorId"] for v in spec["body"]}, set(metadata("cacsi")["vectors"].values()))
        self.assertEqual(d["bclibvisits"]["additional_requests"][0]["format"], "CSV")
        c, = d["leiregistrations"]["connections"]
        self.assertEqual(c["fields"][:2], ["entity.registeredAt.id", "entity.registeredAs"])
        self.assertEqual((c["tool"], c["status"]), ("corporateghosts", "Proposed use"))
        for key in ("medicare", "openpayments"):
            self.assertEqual(d[key]["request"]["access"], "No key")
            self.assertTrue(d[key]["additional_requests"])
