import sys, pathlib, unittest, xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from drawers.federal import summarize
from drawers.particles import daily
from digest import candidate, feed


class Sources(unittest.TestCase):
    def test_denominator(self):
        csv = "fiscal_yr,target_met,department_name_en\n" + "".join(
            "2024-2025," + s + ",A\n" for s in ["Y", "N", "NA"]
        )
        period, rows = next(summarize("standards", csv.encode()))
        self.assertEqual(period, "2024-01")
        self.assertEqual(rows[0]["value"], 50)
        self.assertIn("1 unassessed", rows[0]["detail"])

    def test_days(self):
        header = "DATE_PST,STATION_NAME,REPORTED_VALUE,UNITS,PARAMETER,EMS_ID\n"
        body = "".join(
            f"2025-01-0{d} {h:02d}:00,A,2,ug/m3,PM25,X\n"
            for d, n in [(1, 17), (2, 18), (3, 20)]
            for h in range(n)
        )
        self.assertEqual(list(daily((header + body).encode())), ["2025-01-02"])

    def test_quarterly_readings_and_revisions_retain_archive_keys(self):
        def snapshot(period, value, observed):
            return dict(period=period, observed=observed,
                        rows=[dict(id="programs", name="Programs", value=value)])

        d = dict(unit="programs", name="Listings", period="quarter")
        a = snapshot("2021-01", 2219, "2026-12-17T00:00:00Z")
        b = snapshot("2021-04", 2223, "2026-12-18T00:00:00Z")
        item = candidate("albertaprograms", d, a, b, "2020s.json")
        self.assertEqual(item["detail"], "2021 Q1 to 2021 Q2")
        self.assertIn("from=2021-01&to=2021-04", item["url"])
        rss = ET.fromstring(feed([item], "Changes")).find("channel/item")
        self.assertTrue(rss.findtext("description").startswith(item["detail"]))
        self.assertEqual(rss.findtext("guid"), "datadrawer/albertaprograms/2026-12")
        revised = candidate("k", d, dict(a, period="2021-10"), dict(b, period="2021-10"), "2020s.json")
        self.assertEqual(revised["detail"], "Revision to 2021 Q4 between checks on 2026-12-17 and 2026-12-18")
        for rate, expected in (("month", "2021-01 to 2021-04"), ("year", "2021 to 2021")):
            self.assertEqual(candidate("k", dict(d, period=rate), a, b, "2020s.json")["detail"], expected)

    def test_revision(self):
        def e(v):
            return dict(
                period="2020-01",
                observed="2026-12-08T00:00:00Z",
                rows=[dict(id="A+B", name="A & B", value=v)],
            )

        r = candidate("k", dict(unit="km", name="Distances"), e(1), e(2), "2020.json")
        self.assertTrue(r["revision"])
        self.assertIn("A%2BB", r["url"])
        item = ET.fromstring(feed([r], "Changes")).find("channel/item")
        self.assertEqual(item.findtext("guid"), "datadrawer/k/2026-12")
