"""Validate both language versions, sector IDs and rolling calendar years."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from archive import DATA, read
from archive_integrity import check_batch
from drawers import measurement as mc

ROOT = DATA / "measures"
META = read(ROOT / "about.json")


def specimen(language, year=2025):
    """A small synthetic publication. Alternate the sort order across languages."""
    title, heading, aggregate, link = (
        ("Table 1: Trade sectors with mandatory inspection frequencies",
         "Inspections performed between January 1 and December 31, ",
         f"For trade sectors without mandatory inspection frequencies, 7,842 devices were inspected in {year} with a resulting compliance rate of 90%.",
         META["feed"]),
        ("Tableau 1: Secteurs commerciaux avec des fréquences d’inspection obligatoires",
         "Inspections effectuées entre le 1er janvier et le 31 décembre ",
         f"Dans les secteurs commerciaux sans fréquence d’inspection obligatoire, 7 842 appareils ont été inspectés en {year}, avec un taux de conformité de 90 %.",
         META["french"]),
    )[language]
    headers = "".join(f"<th>{column}</th>" for column in mc.HEADERS[language])
    rows = [f"<tr><td>{name[language]}</td><td>{i+100}</td><td>{i+80}%</td></tr>"
            for i, name in enumerate(mc.SECTORS.values())]
    if language:
        rows.reverse()
    return (f'<link rel="canonical" href="{link}"><article><h3>{heading}{year}</h3>'
            f"<table><caption>{title}</caption><thead><tr>{headers}</tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table><p>{aggregate}</p></article>").encode()


def load(first, second):
    with patch.object(mc, "get", side_effect=[first, second]):
        return list(mc.collect_source(META, None, {}, []))


class MeasurementChecks(unittest.TestCase):
    def test_reordered_languages_and_separate_combined_group(self):
        period, _, rows, _ = load(specimen(0), specimen(1))[0]
        self.assertEqual(period, "2025-01")
        self.assertEqual(len(rows), 9)
        records = {r["id"]: r for r in rows}
        self.assertEqual(records["retail-petroleum"]["value"], 80)
        self.assertEqual(records["fishing"]["devices"], 102)
        self.assertEqual(records["other"]["devices"], 7842)
        self.assertFalse(records["other"]["mandatory"])
        self.assertEqual(sum(r["mandatory"] for r in rows), 8)

    def test_refuse_bilingual_conflicts_and_structural_changes(self):
        for old, new in [(b"80%", b"70%"), (b"102", b"105"), (b"7,842", b"1,111"),
                         (b"Fishing", b"Dairy"), (b"Fishing", b"Hunting"),
                         (b"2025 with", b"2024 with"), (b"7,842", b"7,84"),
                         (b"Compliance", b"Warnings"), (b"84%", b"84"), (b"84%", b"104%")]:
            # Keep the malformed source independent of the second language.
            en = specimen(0)
            self.assertIn(old, en)
            with self.subTest(before=old), self.assertRaises(ValueError):
                load(en.replace(old, new), specimen(1))

    def test_rolling_source_retains_earlier_years(self):
        entries = load(specimen(0), specimen(1))
        previous = read(ROOT / "index.json")
        # Simulate a future page rolling forward by one year.
        year = max(int(t[:4]) for t in previous["latest"])
        incoming = [(f"{year+1}-01", *entries[0][1:])]
        self.assertEqual(check_batch(ROOT, previous, META, incoming), 0)
        with self.assertRaisesRegex(ValueError, "interval"):
            check_batch(ROOT, previous, META, [(f"{year+2}-01", *entries[0][1:])])
        with self.assertRaisesRegex(ValueError, "missing"):
            check_batch(ROOT, previous, META, [("2024-01", *entries[0][1:])])


if __name__ == "__main__":
    unittest.main()
