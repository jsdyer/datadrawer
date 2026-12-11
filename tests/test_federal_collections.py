"""Regression checks for the agency register and the date and coverage rules behind its charts."""
import json
import sys
import unittest
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.federal_series import contract_history, federal_elections, fraud_reports, pollutant, recall_updates, vehicle_recall_file
from drawers.heritage_catalogues import museum_survey, museum_vocabulary
from drawers.public_catalogues import journal_articles, monthly_measurements
from inputs import api_register, inventory


def meta(key):
    return read(DATA / key / "about.json")


def values(rows):
    return {(t, row["id"]): row["value"] for t, row in rows}


def package(m, filename, raw):
    url = "https://" + m["download_host"] + "/" + filename
    data = {"success": True, "result": {"id": m["package"], "resources": [{"id": m["resource"], "url": url}]}}
    def fetch(key, address):
        if address == m["feed"]:
            return json.dumps(data)
        if address != url:
            raise ValueError("Unexpected file")
        return raw
    return fetch


class FederalCollectionsTest(unittest.TestCase):
    def test_vehicle_file_deduplicates_models_and_preserves_issue_year(self):
        m = meta("tcvehiclefile")
        header = "RECALL_NUMBER_NUM,CATEGORY_ETXT,RECALL_DATE_DTE,LAST_UPDATE_DATE\n"
        records = ("A,Car,2021-02-01,2026-10-15\nA,Car,2021-02-01,2026-11-12\n"
                   "A,Truck,2021-02-01,2026-11-12\nB,Truck,2026-11-01,2026-11-02\n")
        profile, total = vehicle_recall_file(m, package(m, "recalls.csv", (header + records).encode()))
        self.assertEqual(total, 2)
        self.assertEqual(profile["Product category"]["counts"], {"Car": 1, "Truck": 2})
        self.assertEqual(profile["Recall issue year"]["counts"], {"2021": 1, "2026": 1})
        self.assertEqual(profile["Product category"]["first_update"], "2026-10-15")
        self.assertEqual(profile["Product category"]["last_update"], "2026-11-12")
        for invalid in ("A,Car,2026-02-01,2026-11-12", "B,Truck,2026-11-01,2026-09-01", ",Car,2026-11-01,2026-11-02"):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "Inconsistent"):
                vehicle_recall_file(m, package(m, "recalls.csv", (header + records + invalid).encode()))

    def test_recall_updates_ignore_undated_notices_and_incomplete_year(self):
        m = meta("canrecallupdates")
        year = m["start_year"] = date.today().year - 1
        m.update(labels={"all":"All notices","food":"CFIA"}, organizations={"food":"CFIA"})
        lines = f"NID,Organization,Last updated\n1,CFIA,{year}-12-01\n2,TC,{year}-10-01\n3,CFIA,\n4,TC,{year+1}-02-01\n"
        fetch = package(m, "updates.csv", lines.encode())
        self.assertEqual(values(recall_updates(m, fetch)), {(str(year),"all"):2, (str(year),"food"):1})
        duplicate = package(m, "updates.csv", (lines + f"1,CFIA,{year}-03-01\n").encode())
        with self.assertRaisesRegex(ValueError, "repeated"):
            list(recall_updates(m, duplicate))

    def test_cafc_country_scope_and_complete_reporting_months(self):
        m = meta("cafcreports")
        header = "Numéro d'identification / Number ID,Date Received / Date reçue,Country,Province/State\n"
        rows = ("1,2025-08-25,Canada,British Columbia\n2,2025-09-01,Canada,British Columbia\n"
                "3,2025-09-02,Canada,Not specified\n4,2025-09-02,United States,British Columbia\n")
        fetch = package(m, "2025-08-20-to-2025-09-30-extracted.csv", (header + rows).encode())
        self.assertEqual(values(fraud_reports(m, fetch)), {("2025-09","canada"):2,("2025-09","bc"):1,("2025-09","ns"):0})

    def test_contract_and_amendment_grains_in_same_fiscal_file(self):
        m = meta("pspchistory")
        y = m["start_year"] = date.today().year - 2
        url = f"https://{m['download_host']}/{y}-{y+1}-contractHistory-contratsOctroyes.csv"
        catalogue = dict(success=True,result=dict(id=m["package"],resources=[{"name":"Contact History","url":url}]))
        csv = "referenceNumber-numeroReference,amendmentNumber-numeroModification\nA,000\nA,001\nB,007\n"
        def fetch(key, address):
            return json.dumps(catalogue) if address == m["feed"] else csv.encode()
        self.assertEqual(values(contract_history(m, fetch)), {(str(y),"originals"):1,(str(y),"amendments"):2,(str(y),"contracts"):2})
        csv += "A,001\n"
        with self.assertRaisesRegex(ValueError, "repeated"):
            list(contract_history(m, fetch))

    def test_npri_matches_substance_and_requires_an_observation_for_each_selected_place(self):
        m = meta("npriprovince")
        m.update(places={"YT":"yt"},labels={"yt":"Yukon"})
        url = "https://" + m["download_host"] + "/data"
        catalogue = dict(success=True,result=dict(id=m["package"],resources=[{"name":"NPRI-INRP_Province_Air_2024-2025.csv","url":url}]))
        header = "Year / Année,Province / Province,CAS Number / Numéro CAS,Total - Releases to Air (tonnes) / Total - Rejets dans l'air (tonnes)\n"
        rows = f"2024,YT,{m['substance']},0\n2024,YT,other,9\n2025,YT,{m['substance']},1.245\n"
        def fetch(key,address):
            return json.dumps(catalogue) if address==m["feed"] else (header+rows).encode("cp1252")
        self.assertEqual(values(pollutant(m, fetch)), {("2024","yt"):0,("2025","yt"):1.245})
        rows = rows.splitlines(keepends=True)[0]
        with self.assertRaises(KeyError):
            list(pollutant(m, fetch))

    def test_chin_province_and_overlapping_study_groups(self):
        m = meta("chinmuseums")
        rows = ("ID,Province/ Territory,Online Collection Type,Artefacts Canada\n"
                "A,ON ,C,TRUE\nB,NS,E,TRUE\n")
        profile, total = museum_survey(m, package(m,"study.csv",rows.encode()))
        self.assertEqual(total,2)
        self.assertEqual(profile["Canada"]["counts"]["Contributed to Artefacts Canada"],2)
        self.assertEqual(profile["ON"]["counts"]["Searchable online collection or sample"],1)
        self.assertEqual(profile["NS"]["counts"]["Some collection material online"],0)

    def test_nomenclature_requires_matching_concept_uris_in_both_languages(self):
        m = meta("chinclasses")
        def binding(lang, child):
            return {"top":{"value":"https://nomenclature.info/nom/1"},"class":{"value":"https://nomenclature.info/nom/"+child},
                    "label":{"value":lang,"xml:lang":lang}}
        rows=[binding("en","4"),binding("fr","4")]
        def fetch(key,url):
            return json.dumps(dict(head=dict(vars=["top","label","class"]),results=dict(bindings=rows)))
        profile,n = museum_vocabulary(m,fetch)
        self.assertEqual((profile["Français"]["counts"]["fr"],n),(1,1))
        rows[1]=binding("fr","5")
        with self.assertRaisesRegex(ValueError,"differ"):
            museum_vocabulary(m,fetch)

    def test_election_footnotes_and_published_percentage(self):
        m=meta("federalturnout")
        markup=b'<table><caption>Voter turnout</caption><tr><td>25 October 1993</td><td>150</td><td>100</td><td>65</td><td>65.0<sup>footnote 4</sup></td></tr></table>'
        self.assertEqual(values(federal_elections(m,lambda k,u:markup)),{("1993-10","turnout"):65.0})
        with self.assertRaisesRegex(ValueError,"denominator"):
            list(federal_elections(m,lambda k,u:markup.replace(b"65.0",b"85.0")))

    def test_crossref_journal_can_be_added_and_facets_must_reconcile(self):
        m=meta("crossrefjournals")
        y=m["start_year"]=date.today().year-1
        m.update(journals={"custom":"1234-5678"},labels={"custom":"Additional journal"})
        box=dict(items=[],facets={"published":{"value-count":1,"values":{str(y):3}}})
        box["total-results"]=3
        def fetch(key,url):
            self.assertIn("/1234-5678/works?",url)
            self.assertEqual(parse_qs(urlsplit(url).query)["rows"],["0"])
            return json.dumps({"message":box,"status":"ok","message-type":"work-list"})
        self.assertEqual(values(journal_articles(m,fetch)),{(str(y),"custom"):3})
        box["total-results"]=4
        with self.assertRaisesRegex(ValueError,"facets"):
            list(journal_articles(m,fetch))

    def test_ooni_saves_only_volume_and_requires_complete_months(self):
        m=meta("oonivolume")
        today=date.today()
        month=date(today.year-int(today.month==1),12 if today.month==1 else today.month-1,1)
        m.update(countries={"ca":"CA"},since=month.isoformat())
        data=dict(v=0,dimension_count=1,result=[dict(measurement_start_day=month.isoformat(),measurement_count=0,other_statistic=24)])
        result=list(monthly_measurements(m,lambda k,u:json.dumps(data)))
        self.assertEqual(values(result),{(month.isoformat()[:7],"ca"):0})
        self.assertNotIn("other_statistic",json.dumps(result))
        data["result"]=[]
        with self.assertRaisesRegex(ValueError,"Incomplete"):
            list(monthly_measurements(m,lambda k,u:json.dumps(data)))

    def test_federal_publishers_and_reusable_access(self):
        directory=inventory(read(DATA/"status.json")["drawers"],[])
        self.assertIn("Health Canada",directory["canrecallupdates"]["federal_agencies"])
        self.assertIn("Treasury Board of Canada Secretariat",directory["standards"]["federal_agencies"])
        self.assertNotIn("federal_agencies",directory["crossrefjournals"])
        register=api_register(directory,read(DATA/"source-guides.json"))
        names={api["name"] for api in register["active"]}
        self.assertIn("EPA ECHO Water Pollutant Loading Tool",names)
        self.assertTrue(any("NPI Registry" in c["name"] and "No key" in c["access"] for c in register["candidates"]))


if __name__=="__main__":
    unittest.main()
