"""Unit, scope, changing dimension codes and non-reporting months."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from drawers import asiaprices as asia


class AsiaPricesTests(unittest.TestCase):
    def test_japanese_dates_and_scope(self):
        rows = [{"VALUE": dict(asia.JP_DIMS, **{"@indicator": i, "@time": "19710100", "$": "-1.2"})}
                for i in asia.JP]
        data = {"GET_STATS": {"RESULT": {"status": "0"}, "STATISTICAL_DATA": {
            "RESULT_INF": {"TOTAL_NUMBER": len(rows)}, "DATA_INF": {"DATA_OBJ": rows}}}}
        self.assertEqual(asia.japan(data)["JP"]["1971-01"], -1.2)
        rows[0]["VALUE"]["@regionCode"] = "01000"
        with self.assertRaises(ValueError):
            asia.japan(data)

    def test_malaysian_annual_column(self):
        data = b"date,division,inflation_mom,inflation_yoy\n1981-01-01,overall,1.1,0.2"
        with self.assertRaises(ValueError):
            asia.malaysia(data)
        with self.assertRaises(ValueError):
            asia.check({"MY": {"1981-01": 1, "1981-03": 2}}, {"MY": "1981-01"})

    def test_different_ids_for_rice_and_unpublished_months(self):
        for key, subset, rice_id, prefix in [("ph", "", "5", "PH"),
                                             ("phlow", " for Bottom 30% Income Households", "01.1.1.12", "PH-LOW")]:
            title = ("Year-on-Year Changes of the Consumer Price Index" + subset +
                     " in Percent by Commodity Group (2018=100): January 2019 - January 2019")
            info = {"title": title, "variables": [
                dict(code="Geolocation", values=["0"], valueTexts=["PHILIPPINES"]),
                dict(code="Commodity Description", values=["0", "1", rice_id], valueTexts=list(asia.PH_GROUPS)),
                dict(code="Year", values=["Y"], valueTexts=["2019"]),
                dict(code="Period", values=[str(i) for i in range(13)],
                     valueTexts=[m[:3] for m in asia.MONTHS] + ["Ave"])]}
            body, _, _ = asia.ph_request(info, key)
            self.assertNotIn("12", body["query"][-1]["selection"]["values"])
            payload = {"columns": [{"code": v["code"]} for v in info["variables"]] + [{"code": title}],
                       "data": [dict(key=["0", c, "Y", m], values=[n])
                                for c in ("0", "1", rice_id) for m, n in (("0", "0.0"), ("1", ".."))]}
            self.assertEqual(asia.philippines(info, payload, key)[prefix + "-RICE"], {"2019-01": 0.0})
            payload["data"][0]["values"] = [".."]
            with self.assertRaises(ValueError):
                asia.philippines(info, payload, key)
