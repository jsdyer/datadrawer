import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from review_courses import compare, numbers


class Courses(unittest.TestCase):
    def test_headings_only(self):
        self.assertEqual(
            numbers(
                "<dt><a></a>CPSC 107 (3)</dt><dd>See CPSC 491</dd><dt>CPSC 107</dt>"
            ),
            {107},
        )
        self.assertNotIn("added", compare(2005, {107}, None)[0])

    def test_only_changes_in_this_band(self):
        counts, notes = compare(2018, {107, 491, 305}, {305, 510})
        self.assertEqual(
            counts, dict(all=3, lower=1, upper=2, graduate=0, added=2, missing=1)
        )
        self.assertIn("107", notes["lower"])
        self.assertNotIn("491", notes["lower"])
        self.assertNotIn("510", notes["upper"])
        self.assertIn("510", notes["missing"])
