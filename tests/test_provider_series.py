import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers import provider_series as series
import provider_access
from inputs import api_register


class ProviderSeries(unittest.TestCase):
    def test_only_configured_host_receives_key_and_errors_are_public(self):
        canary = "test-value-for-redaction"
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"ok":true}'
        opener = MagicMock()
        opener.open.return_value = response
        with patch.dict(os.environ, {"US_CENSUS_API_KEY": canary}), patch.object(provider_access, "build_opener", return_value=opener):
            with self.assertRaisesRegex(ValueError, "destination"):
                provider_access.fetch("census", "https://api.census.gov.example/data")
            opener.open.assert_not_called()
            url = "https://api.census.gov/data/2024/acs/acs5?get=NAME"
            self.assertEqual(provider_access.fetch("census", url), b'{"ok":true}')
            sent = opener.open.call_args.args[0]
            self.assertIn("key=" + canary, sent.full_url)
            opener.open.side_effect = HTTPError(sent.full_url, 403, canary, {}, None)
            with self.assertRaisesRegex(ValueError, "^census returned HTTP 403$"):
                provider_access.fetch("census", url)
        redirect = provider_access.NoCredentialRedirect()
        self.assertIsNone(redirect.redirect_request(None, None, 302, "", {}, "https://example.org"))

    def test_population_coverage_counts_dated_facets_and_preserves_gaps(self):
        meta = read(DATA / "dcgrowth/about.json")
        meta.update(labels={"CAN":"Canada"}, minimum_periods=1, sample_years=[2000,2005])
        def get(key, url, body, *, credential):
            self.assertEqual(credential, "datacommons")
            self.assertIn("variable.dcids=Count_Person", url)
            if key.endswith("2000"):
                return json.dumps({"byVariable":{"Count_Person":{"byEntity":{}}}})
            facets = [{"facetId":"1","observations":[{"date":"2005","value":90}]},
                      {"facetId":"2","observations":[{"date":"2005","value":94}]},
                      {"facetId":"3","observations":[{"date":"2004","value":85}]}]
            return json.dumps({"facets":{"1":{"importName":"Statistics A"},"2":{"importName":"Statistics B"}},
                               "byVariable":{"Count_Person":{"byEntity":{"country/CAN":{"orderedFacets":facets}}}}})
        rows = list(series.datacommons(meta, get))
        self.assertEqual([(y,r["value"]) for y,r in rows], [("2005",2)])
        self.assertEqual(set(rows[0][1]["source_facets"]), {"1","2"})

    def test_optional_openalex_key_reaches_only_works_collector(self):
        from drawers import experiments
        meta=read(DATA/"papertitles/about.json")
        meta.update(minimum_periods=1,queries={"quantum":"quantum computing"})
        def fetch(provider,url):
            self.assertEqual(provider,"openalex")
            self.assertTrue(url.startswith("https://api.openalex.org/works?"))
            return json.dumps({"meta":{"groups_count":1},"group_by":[{"key":"2000","count":15}]})
        with patch.dict(os.environ,{"OPENALEX_API_KEY":"test-binding"}), patch.object(provider_access,"fetch",side_effect=fetch):
            result=list(experiments.collect_source(meta,None,{"latest":{}},[]))
        self.assertEqual(result[0][2][0]["value"],15)

    def test_census_keeps_margin_and_rejects_suppression(self):
        meta = read(DATA / "acsborder/about.json")
        meta.update(start_year=2020,labels={"53":"Washington"})
        table = [["NAME","B25064_001E","B25064_001M","state"],["Washington","1421","11","53"]]
        def get(key, url, *args, **kwargs):
            if key == "acs-vintages":
                return json.dumps({"dataset":[{"c_vintage":2020,"c_dataset":["acs","acs5"]}]})
            self.assertEqual(kwargs["credential"], "census")
            return json.dumps(table)
        year, point = list(series.census(meta,get))[0]
        self.assertEqual((year,point["margin_of_error"],point["survey_start"]), ("2020",11,2016))
        table[1][2]="-666666666"
        with self.assertRaisesRegex(ValueError, "suppressed"):
            list(series.census(meta,get))

    def test_openaq_rights_checked_for_observation_month(self):
        meta = read(DATA / "clarkair/about.json")
        station={"id":meta["station"],"licenses":[{"id":meta["licence_id"],"dateFrom":None,"dateTo":None}],
                 "sensors":[{"id":meta["sensor"],"parameter":{"id":2}}]}
        item={"parameter":{"id":2,"units":"µg/m³"},"period":{"datetimeFrom":{"local":"2024-06-01T00:00:00-07:00"}},
              "coverage":{"percentCoverage":71.5,"observedCount":21,"expectedCount":30},"value":3.0}
        def get(key,*args,**kwargs):
            return json.dumps({"results":[station] if key=="aq-station" else [item] if key=="aq-2024" else []})
        self.assertEqual(list(series.openaq(meta,get))[0][1]["coverage_pct"],71.5)
        station["licenses"][0]["dateTo"]="2024-06-01"
        with self.assertRaisesRegex(ValueError,"licence"):
            list(series.openaq(meta,get))

    def test_register_does_not_promote_unseen_data(self):
        item=dict(method="key",links={"API":"https://example.org/api"},collection="Example",region="Canada",
                  source="https://example.org",terms="Terms",licence="https://example.org/terms",first="",
                  request={"service":"API","access":"Repository credential"})
        register=api_register({"test":item},[])
        self.assertFalse(register["active"])
        self.assertEqual(register["awaiting_first_capture"][0]["id"],"test")
        item["first"]="2020-01"
        self.assertEqual(api_register({"test":item},[])["active"][0]["collections"][0]["id"],"test")

    def test_comtrade_uses_world_not_sum_of_selected_partners(self):
        meta=read(DATA/"canexportshares/about.json")
        meta.update(labels={"392":"Japan"},start_year=2023)
        data=[dict(partnerCode=partner,reporterCode=124,period="2023",cmdCode="TOTAL",flowCode="X",
                   partner2Code=0,customsCode="C00",motCode=0,primaryValue=value,classificationCode="H6")
              for partner,value in ((0,200),(392,10))]
        def get(*args,**kwargs):
            return json.dumps({"error":"","count":len(data),"data":data})
        with patch.object(series,"datetime") as clock:
            clock.now.return_value.year=2024
            year, item=list(series.comtrade(meta,get))[0]
            self.assertEqual((year,item["value"],item["hs_revision"]),("2023",5,"H6"))
            data.pop(0)
            with self.assertRaisesRegex(ValueError,"Incomplete"):
                list(series.comtrade(meta,get))

    def test_eia_preserves_units_and_bls_records_public_fallback(self):
        meta=read(DATA/"residentialpower/about.json")
        item={"stateid":"WA","sectorid":"RES","period":"2020-01","price":"10.1","price-units":"cents per kilowatt-hour"}
        def fetch_eia(*args,**kwargs):
            return json.dumps({"response":{"total":1,"data":[item]}})
        self.assertEqual(list(series.eia(meta,fetch_eia))[0][1]["value"],10.1)
        item["price-units"]="dollars per megawatt-hour"
        with self.assertRaisesRegex(ValueError,"unit"):
            list(series.eia(meta,fetch_eia))
        bls=read(DATA/"workshareus/about.json")
        def fetch_bls(key,*args,**kwargs):
            if kwargs.get("credential"):
                return json.dumps({"status":"REQUEST_NOT_PROCESSED"})
            return json.dumps({"status":"REQUEST_SUCCEEDED","Results":{"series":[{"seriesID":bls["default"],"data":[
                {"year":"2000","period":"M01","value":"67.3","footnotes":[{}]}]}]}})
        with patch.object(series,"datetime") as clock:
            clock.now.return_value.year=2000
            y,r=list(series.bls(bls,fetch_bls))[0]
            self.assertEqual((y,r["value"]),("2000-01",67.3))
            self.assertIn("Public API",r["access"])
