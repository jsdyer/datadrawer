"""Offline checks for the German and Canadian CPI comparison."""

import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import pricepace as cpi


TABLE = """
<table><caption>Consumer price index for Germany<br/>% changes on the previous year</caption>
<thead><tr><th colspan="2">Year, month</th><th>Consumer price index<br/>overall</th>
<th>Food and<br/>non-alcoholic<br/>beverages<br/>01</th><th>Other division</th></tr></thead>
<tbody>
<tr><th rowspan="2">2020</th><th><abbr title="February">Feb</abbr></th>
<td>2.3</td><td>1.1</td><td>1.9</td></tr>
<tr><th><abbr title="January">Jan</abbr></th>
<td>–</td><td>−0.3</td><td>2.7</td></tr>
</tbody></table>"""


def canadian_doc():
    return {
        "seriesDetail": {cpi.SERIES: {
            "label": "Total CPI, percentage change year-over-year (unadjusted)",
            "metadata": {"unit": "Percent", "frequency": "Monthly"},
        }},
        "observations": [{"d": "2020-01-01", cpi.SERIES: {"v": "2.4"}}],
    }


class PricePaceTest(unittest.TestCase):
    def test_selects_by_caption_and_headers_not_table_position(self):
        levels = TABLE.replace("% changes on the previous year", "2020=100")
        transport = TABLE.replace("Food and", "Transport")
        annual = TABLE.replace("Year, month", "Year")
        data = cpi.monthly(cpi.germany(levels + transport + TABLE + annual))
        self.assertEqual(data, {"2020-02": (2.3, 1.1), "2020-01": (0, -0.3)})
        with self.assertRaisesRegex(ValueError, "Expected one"):
            list(cpi.germany(TABLE + TABLE))
        with self.assertRaisesRegex(ValueError, "Expected one"):
            list(cpi.germany(levels + transport + annual))

    def test_matches_only_shared_months_and_keeps_source_links(self):
        meta = json.loads((ROOT / "web/data/pricepace/about.json").read_text())
        data = [TABLE.encode("utf-8"), json.dumps(canadian_doc())]
        with patch.object(cpi, "get", side_effect=data) as get:
            entries = list(cpi.collect_source(meta, None, {}, []))
        self.assertEqual(len(entries), 1)
        month, source, rows, captured = entries[0]
        self.assertEqual(month, "2020-01")
        self.assertEqual({x["id"]: x["value"] for x in rows}, {"CAN": 2.4, "DEU": 0, "DEFOOD": -0.3})
        self.assertIn("start_date=2020-01-01&end_date=2020-01-01", rows[0]["source"])
        self.assertEqual(rows[1]["source"], source)
        self.assertEqual(rows[2]["source"], source)
        self.assertIn("www.destatis.de/", get.call_args_list[0].args[0])
        self.assertIn(cpi.SERIES, get.call_args_list[1].args[0])

    def test_dash_zero_is_specific_to_destatis(self):
        self.assertEqual(cpi.percent("-", destatis=True), 0)
        self.assertEqual(cpi.percent("0.0"), 0)
        with self.assertRaises(ValueError):
            cpi.percent("-")
        for bad in (None, "", ".", "...", "/", "1.9a", "12,4", "nan"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                cpi.percent(bad, destatis=True)

    def test_rejects_malformed_months_spans_and_units(self):
        for table in (TABLE.replace('rowspan="2"', 'rowspan="3"'),
                      TABLE.replace('rowspan="2"', 'rowspan="1"'),
                      TABLE.replace('title="January"', 'title="June"'),
                      TABLE.replace("<td>1.1</td>", "")):
            with self.assertRaises(ValueError):
                list(cpi.germany(table))
        doc = canadian_doc()
        doc["seriesDetail"][cpi.SERIES]["metadata"]["unit"] = "Index"
        with self.assertRaisesRegex(ValueError, "series or units"):
            list(cpi.canada(doc))

    def test_no_unreported_gaps_or_duplicates_at_year_boundary(self):
        observed = [("2021-01", 3.7), ("2020-12", 3.2)]
        self.assertEqual(len(cpi.monthly(observed)), 2)
        with self.assertRaisesRegex(ValueError, "Gap"):
            cpi.monthly(observed + [("2020-10", 3.1)])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            cpi.monthly(observed + observed)
