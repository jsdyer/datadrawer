"""Regression cases for source definitions, coverage and cross-border joins."""
import io
import json
import sys
import unittest
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.marine_safety import atlantic_seasons, route_layers
from drawers.public_programmes import enrolment, flu_volume, opportunities, recalls
from inputs import api_register, inventory


def metadata(name):
    return read(DATA / name / "about.json")


def values(rows):
    return {(year, r["id"]): r["value"] for year, r in rows}


class PublicCollectionsTest(unittest.TestCase):
    def test_one_canadian_partner_notice_per_recall(self):
        meta = metadata("cpscrecalls")
        year = meta["start_year"] = date.today().year - 1
        hosts = meta["canadian_hosts"]
        def recall(ident, domains):
            return {"RecallID": ident, "RecallDate": f"{year}-04-02", "Inconjunctions":
                    [{"URL": "https://" + domain + "/recall"} for domain in domains]}
        records = [recall(1, hosts[:2]), recall(2, [hosts[0] + ".example"])]
        def fetch(key, url):
            self.assertEqual(parse_qs(urlsplit(url).query)["RecallDateEnd"], [f"{year}-12-31"])
            return json.dumps(records)
        self.assertEqual(values(recalls(meta, fetch)), {(str(year), "all"): 2, (str(year), "canadian"): 1})
        records.append(records[0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            list(recalls(meta, fetch))

    def test_grant_pages_exclude_archived_forecasts_and_preserve_agency_coverage(self):
        meta = metadata("artsgrants")
        last = date.today().year - 1
        meta["start_year"] = last - 2
        meta["request"]["body"]["rows"] = 1
        pages = {"NEA": [(last - 2, "synopsis"), (last, "synopsis")],
                 "NEH": [(last - 1, "forecast"), (last, "synopsis")]}
        offsets = []
        def fetch(key, url, body):
            agency, offset = body["agencies"], body["startRecordNum"]
            offsets.append((agency, offset))
            year, doc = pages[agency][offset]
            hit = dict(agencyCode=agency, id=str(offset), oppStatus="archived", docType=doc,
                       openDate=f"02/01/{year}")
            return json.dumps(dict(errorcode=0, data=dict(hitCount=len(pages[agency]), oppHits=[hit],
                                                          startRecord=offset)))
        result = values(opportunities(meta, fetch))
        self.assertEqual(result, {(str(last-2), "NEA"): 1, (str(last-1), "NEA"): 0,
                                  (str(last), "NEA"): 1, (str(last), "NEH"): 1})
        self.assertEqual(set(offsets), {(agency, offset) for agency in pages for offset in (0, 1)})

    def test_hurricane_uses_distinct_storm_and_id_season(self):
        meta = metadata("atlanticseasons")
        meta["start_year"] = 2024
        index = b'<a href="/data/hurdat/hurdat2-1851-2025-010126.txt">Atlantic</a>'
        track = ("AL012024, TEST, 3,\n20241231,1800,,TS,0N,0W,40,1000\n"
                 "20250101,0000,,HU,0N,0W,95,1000\n20250101,0600,,HU,0N,0W,96,990\n"
                 "AL012025, TEST, 1,\n20251101,1800,,SS,0N,0W,55,1000\n").encode()
        def fetch(key, url):
            return index if key == "nhc-index" else track
        result = values(atlantic_seasons(meta, fetch))
        self.assertEqual(result, {(y, tag): int(y == "2024") for y in ("2024", "2025") for tag in meta["labels"]})
        track = track.rsplit(b"\n", 2)[0]
        with self.assertRaisesRegex(ValueError, "track"):
            list(atlantic_seasons(meta, fetch))

    def test_routeing_layers_reconcile_with_independent_feature_count(self):
        meta = metadata("ukrouteing")
        meta["layers"] = {"Test layer": 8}
        count = 5
        def fetch(key, url):
            self.assertIn("/8/query?", url)
            if key == "uk-count-8":
                return json.dumps({"count": count})
            self.assertEqual(parse_qs(urlsplit(url).query)["returnGeometry"], ["false"])
            return json.dumps({"features": [{"attributes": {"feature_ty": label, "records": n}}
                                            for label, n in ((None, 2), ("Lane", 3))]})
        layers, total = route_layers(meta, fetch)
        self.assertEqual((layers["Test layer"]["types"], total), ({"No type specified": 2, "Lane": 3}, 5))
        count = 6
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            route_layers(meta, fetch)

    def test_flu_counts_require_complete_iso_year_for_each_measure(self):
        meta = metadata("flunetcanada")
        tested, positive = meta["fields"]["tested"], meta["fields"]["positive"]
        year = 2020  # An ISO year with 53 weeks.
        rows = [dict(ISO_YEAR=year, ISO_WEEK=w, COUNTRY_CODE=meta["country"], ORIGIN_SOURCE=meta["stream"],
                     **{tested: 1, positive: 0}) for w in range(1, 54)]
        second = meta["feed"] + "?page=2"
        def fetch(key, url):
            return json.dumps({"value": rows[25:]} if url == second else
                              {"value": rows[:25], "@odata.nextLink": second})
        self.assertEqual(values(flu_volume(meta, fetch)), {("2020", "tested"): 53, ("2020", "positive"): 0})
        rows[1][positive] = None
        self.assertEqual(values(flu_volume(meta, fetch)), {("2020", "tested"): 53})
        rows.pop()
        self.assertEqual(list(flu_volume(meta, fetch)), [])

    def test_ipeds_revised_all_students_row_and_configured_campus(self):
        meta = metadata("ipedsheadcounts")
        meta.update(editions={"2024": "https://example.org/EFFY2024.zip"}, institutions={"100": "campus"},
                    labels={"campus": "Selected campus"})
        buffer = io.BytesIO()
        with ZipFile(buffer, "w") as archive:
            header = "UNITID,EFFYLEV,EFYTOTLT,XEYTOTLT\n"
            archive.writestr("EFFY2024.csv", header + "100,1,20,R\n")
            archive.writestr("data/effy2024_RV.csv", header + "100,1,21,R\n100,2,13,R\n101,1,29,R\n")
        (_, row), = enrolment(meta, lambda key, url: buffer.getvalue())
        self.assertEqual((row["id"], row["value"]), ("campus", 21))
        self.assertIn("_RV.csv", row["detail"])

    def test_australian_workforce_is_a_reviewed_publication(self):
        guides = read(DATA / "source-guides.json")
        guide, = [g for g in guides if urlsplit(g["url"]).hostname == "hwd.health.gov.au"]
        self.assertEqual(guide["kind"], "Data download")
        self.assertIn("non-commercial", guide["use"])
        self.assertIn("Commonwealth of Australia (Department of Health, Disability and Ageing)", guide["use"])
        self.assertIn("endorsement", guide["use"])
        self.assertEqual(guide["collections"], ["ausworkforce"])
        self.assertNotIn("candidate_api", guide)
        d = read(DATA / "status.json")["drawers"]["ausworkforce"]
        self.assertEqual(d["checked"], d["reviewed"])
        self.assertEqual(d["publisher"], "Commonwealth of Australia (Department of Health, Disability and Ageing)")
        self.assertIn(d["publisher"], d["attribution"])
        self.assertIn("endorsement", d["attribution"])
        directory = inventory({"ausworkforce": d}, [])
        self.assertEqual(directory["ausworkforce"]["method"], "review")
        self.assertEqual(directory["ausworkforce"]["source"], d["url"])
        self.assertFalse(api_register(directory, [guide])["active"])

    def test_australian_workforce_retains_headcounts_and_published_totals(self):
        source = metadata("ausworkforce")
        path = DATA / "ausworkforce"
        index = read(path / "index.json")["latest"]
        totals = [642479, 670416, 688555, 722318, 757517]
        for year, total in enumerate(totals, 2020):
            period = f"{year}-01"
            pointer = index[period]
            edition, = [row for row in read(path / pointer["file"]) if row["hash"] == pointer["hash"]]
            self.assertEqual(edition["source"], source["url"])
            values = {r["id"]: r["value"] for r in edition["rows"]}
            self.assertEqual(values.pop("total"), total)
            self.assertEqual(len(values), 15)
            self.assertEqual(sum(values.values()), total)
            if year == 2024:
                self.assertEqual((values["medical"], values["nursing"]), (122116, 409794))

    def test_register_separates_active_requests_and_candidate_access(self):
        directory = inventory(read(DATA / "status.json")["drawers"], [])
        register = api_register(directory, read(DATA / "source-guides.json"))
        services = {r["name"]: r for r in register["active"]}
        c = next(c for c in services["Grants.gov Opportunity Search"]["collections"] if c["id"] == "artsgrants")
        self.assertEqual((c["request"]["method"], c["request"]["body"]["agencies"]), ("POST", "NEH"))
        self.assertEqual(c["connections"][0]["tool"], "granttrail")
        self.assertTrue(any("Simpler" in x["name"] and "key" in x["access"].lower() for x in register["candidates"]))
        self.assertFalse(any("Simpler" in name for name in services))


if __name__ == "__main__":
    unittest.main()
