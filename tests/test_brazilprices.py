"""Exercise SIDRA classification, coverage and direct single-observation receipts offline."""

import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import brazilprices as ibge


def result(area="1", level="N1", category=None):
    classes = [] if category is None else [{"id": "315", "categoria": {category: "Test"}}]
    return {"classificacoes": classes, "series": [{
        "localidade": {"id": area, "nivel": {"id": level}},
        "serie": {"202011": "...", "202012": "1.00", "202101": "-0.54"}
    }]}


def table(*results):
    return [{"id": "2265", "variavel": ibge.MEASURE, "unidade": "", "resultados": list(results)}]


class BrazilPricesTests(unittest.TestCase):
    def setUp(self):
        self.meta = {
            "labels": {"BR": "Brazil", "BR-3501": "São Paulo", "BR-FOOD": "Brazilian food"},
            "categories": {"7170": "BR-FOOD"},
            "sources": [{"key": k, "url": k} for k in ("brazil", "regional", "categories")],
            "url": "https://sidra.ibge.gov.br/tabela/1737"
        }
        nation = result()
        nation["series"][0]["serie"] = {
            f"{i // 12}{i % 12 + 1:02d}": "1.00" for i in range(1980 * 12 + 11, 2021 * 12)
        }
        nation["series"][0]["serie"]["202101"] = "-0.54"
        self.docs = dict(
            brazil=table(nation),
            regional=table(result(category="7169"), result("3501", "N7", "7169")),
            categories=table(result(category="7170")),
        )

    def collect(self):
        with patch.object(ibge, "get", side_effect=lambda key: json.dumps(self.docs[key]).encode()):
            return list(ibge.collect_source(self.meta, None, {}, []))

    def test_aligned_series_begin_only_when_a_year_of_data_is_available(self):
        rows = self.collect()
        self.assertEqual(rows[0][0], "1980-12")
        self.assertEqual([r["id"] for r in rows[-3][2]], ["BR"])
        self.assertEqual(rows[-1][0], "2021-01")
        amounts = {r["id"]: r["value"] for r in rows[-1][2]}
        self.assertEqual(amounts, {"BR": -0.54, "BR-3501": -0.54, "BR-FOOD": -0.54})

    def test_receipts_retain_exact_month_measure_and_geography(self):
        rows = self.collect()[-1][2]
        links = {r["id"]: urlparse(r["source"]) for r in rows}
        self.assertTrue(links["BR"].path.endswith("/1737/periodos/202101/variaveis/2265"))
        self.assertEqual(parse_qs(links["BR-3501"].query),
                         {"localidades": ["N7[3501]"], "classificacao": ["315[7169]"]})
        self.assertEqual(parse_qs(links["BR-FOOD"].query)["classificacao"], ["315[7170]"])
        self.assertIn("N6%5B5300108%5D", ibge.receipt("2021-01", "BR-5300108", {}))

    def test_missing_months_and_unavailable_values_are_never_zero_filled(self):
        for series in [{"202012": "..."}, {"202012": "4.11", "202102": "1.2"},
                       {"202013": "4.22"}, {"202012": None}, {"202012": "-100"}]:
            with self.subTest(series=series), self.assertRaises(ValueError):
                ibge.monthly(series, "202012")
        self.assertEqual(ibge.monthly({"202012": "0.00"}, "202012"), {"2020-12": 0})

    def test_wrong_measure_rejected(self):
        for field, value in (("id", "63"), ("variavel", "IPCA - Variação mensal"), ("unidade", "R$")):
            doc = table(result(category="7169"))
            doc[0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                ibge.parse(doc, "regional", {})

    def test_divergent_releases_are_rejected(self):
        self.docs["regional"][0]["resultados"][0]["series"][0]["serie"]["202012"] = "2.11"
        with self.assertRaisesRegex(ValueError, "disagree"):
            self.collect()

    def test_unreported_or_duplicate_area_requires_review(self):
        items = self.docs["regional"][0]["resultados"]
        item = items.pop()
        with self.assertRaisesRegex(ValueError, "areas and groups"):
            self.collect()
        items.extend([item, item])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.collect()

    def test_spending_group_history_cannot_end_early(self):
        self.docs["categories"][0]["resultados"][0]["series"][0]["serie"].pop("202101")
        with self.assertRaisesRegex(ValueError, "release months"):
            self.collect()


if __name__ == "__main__":
    unittest.main()
