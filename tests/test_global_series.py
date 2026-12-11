"""Small offline examples for aggregation, provenance and the generated source list."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.global_series import commons, complaints, fireballs, gao_table, healthy, refugees, sdg
from inputs import inventory, safe


def meta(k):
    return read(DATA / k / "about.json")


class Sources(unittest.TestCase):
    def test_directory_covers_every_collection_and_separates_access_from_credit(self):
        drawers = read(DATA / "status.json")["drawers"]
        result = inventory(drawers, [{"k": "signal4"}, {"k": "signal4"}])
        self.assertEqual(set(result), set(drawers))
        self.assertEqual(result["signal4"]["charts"], 2)
        self.assertIn("UN Statistics Division SDG API", result["signal4"]["links"])
        self.assertIn("ITU", result["signal4"]["publisher"])
        self.assertEqual(len(result["cropmaps"]["links"]), 2)
        self.assertEqual(result["loonie"]["method"], "file")
        self.assertEqual(result["websize"]["method"], "file")
        self.assertEqual(result["orbitpace"]["method"], "review")
        self.assertIsNone(result["orbitpace"]["minutes"])
        self.assertEqual(result["ports"]["method"], "copy")
        for url in ("https://x.org/?api_key=x", "http://x.org", "https://x:y@x.org/"):
            with self.assertRaises(ValueError):
                safe(url)
        with self.assertRaisesRegex(ValueError, "Classify"):
            inventory({"new": {"url": "https://example.org/"}}, [])

    def test_jpl_months_match_total_and_require_unique_times(self):
        times = [["2013-02-01 01:23:45"], ["2013-02-02 01:23:45"], ["2013-12-01 12:00:00"]]
        fetch = lambda *_: json.dumps(
            dict(signature={"version": "1.2"}, fields=["date"], count="3", data=times)
        )
        year, r = next(fireballs(meta("fireballs"), fetch))
        self.assertEqual((year, r["value"], sum(r["profile"]), r["profile"][1]), ("2013", 3, 3, 2))
        times[-1] = times[0]
        with self.assertRaises(ValueError):
            list(fireballs(meta("fireballs"), fetch))

    def test_fcc_totals_are_counts_and_categories_fail_closed(self):
        d = meta("fcc")
        d["categories"]["Extra"] = "extra"
        rows = [dict(year="2019", issue_type=c, reports="7") for c in d["required"] + ["Extra"]]
        fetch = lambda *_: json.dumps(rows)
        totals = {r["id"]: r["value"] for _, r in complaints(d, fetch)}
        self.assertEqual(totals["all"], 7 * len(rows))
        self.assertEqual(totals["extra"], 7)
        rows.append(rows[0])
        with self.assertRaises(ValueError):
            list(complaints(d, fetch))

    def test_gao_rates_have_different_denominators(self):
        fields = [
            ("Cases Filed [4]", "1,010 (up 1%)"),
            ("Cases Closed", "900"),
            ("Merit (Sustain + Deny) Decisions", "100"),
            ("Number of Sustains", "12"),
            ("Sustain Rate", "12%"),
            ("Effectiveness Rate", "51%"),
        ]
        table = (
            "<table><tr><td></td>" + "".join(f"<td>FY {2025-i}</td>" for i in range(5)) + "</tr>"
        )
        table += (
            "".join(
                "<tr><th>" + k + "</th>" + ("<td>" + v + "</td>") * 5 + "</tr>" for k, v in fields
            )
            + "</table>"
        )
        self.assertEqual(dict(gao_table(table, 2025))[2021], [1010, 900, 100, 12, 12, 51])
        with self.assertRaises(ValueError):
            list(gao_table(table.replace("12%", "51%"), 2025))

    def test_last_unhcr_row_stays_out_even_after_new_year(self):
        rows = [dict(year=y, refugees=2, coo_id="-", coa_id="-") for y in (1951, 1952, 1953)]
        fetch = lambda *_: json.dumps(dict(page=1, maxPages=1, items=rows))
        self.assertEqual(
            [year for year, _ in refugees(meta("displacement"), fetch)], ["1951", "1952"]
        )
        rows.pop(1)
        with self.assertRaises(ValueError):
            list(refugees(meta("displacement"), fetch))

    def test_who_keeps_the_interval_and_rejects_partial_pages(self):
        d = dict(meta("healthyears"), places={"CAN": "Canada"})
        data = {
            "value": [
                dict(
                    SpatialDim="CAN",
                    SpatialDimType="COUNTRY",
                    IndicatorCode="WHOSIS_000002",
                    TimeDimType="YEAR",
                    Dim1="SEX_BTSX",
                    Dim2=None,
                    Dim3=None,
                    TimeDim=2020,
                    NumericValue=70,
                    Low=68,
                    High=72,
                )
            ]
        }
        fetch = lambda *_: json.dumps(data)
        self.assertIn("68 to 72", list(healthy(d, fetch))[0][1]["detail"])
        data["@odata.nextLink"] = "more"
        with self.assertRaises(ValueError):
            list(healthy(d, fetch))

    def test_commons_rejects_changed_sources_and_competing_estimates(self):
        d = dict(meta("researchers"), places={"CAN": "Canada"})
        facet = dict(provenanceId=d["provider"], observationPeriod="P1Y", unit=d["measure"])
        series = [
            dict(
                facetId="a",
                observations=[dict(date="2001", value=42)],
                obsCount=1,
                earliestDate="2001",
                latestDate="2001",
            )
        ]
        data = dict(
            byVariable={d["variable"]: dict(byEntity={"country/CAN": dict(orderedFacets=series)})},
            facets={"a": facet},
        )
        fetch = lambda *_: json.dumps(data)
        self.assertEqual(list(commons(d, fetch))[0][1]["value"], 42)
        facet["unit"] = "percent"
        with self.assertRaises(ValueError):
            list(commons(d, fetch))
        facet["unit"] = d["measure"]
        series.append(series[0])
        with self.assertRaises(ValueError):
            list(commons(d, fetch))

    def test_sdg_keeps_only_the_requested_group(self):
        d = dict(meta("youthwork"), areas=["124"])
        r = dict(
            dimensions=d["dimensions"],
            geoAreaCode="124",
            geoAreaName="Canada",
            timePeriodStart=2021,
            attributes=dict(Units="PERCENT", Nature="C"),
            series=d["series"],
            indicator=[d["sdg"]],
            value="10",
            source="survey",
        )
        data = dict(
            totalPages=1,
            pageNumber=1,
            totalElements=2,
            data=[r, dict(r, dimensions=dict(r["dimensions"], Sex="MALE"))],
        )
        fetch = lambda k, _: json.dumps(
            [dict(code=d["series"], release="2026.Q1")] if k == "series" else data
        )
        self.assertEqual(len(list(sdg(d, fetch))), 1)
        data["totalPages"] = 2
        with self.assertRaises(ValueError):
            list(sdg(d, fetch))
