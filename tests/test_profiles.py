import calendar
import json
import pathlib
import sys
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from drawers import profiles as p


class Profiles(unittest.TestCase):
    def test_months(self):
        source = "https://data.ontario.ca/dataset/example.csv"
        files = {
            "catalogue": json.dumps(
                dict(result=dict(resources=[dict(id="r", url=source)]))
            )
        }

        def read(months):
            files["months"] = (
                "Year/Année,Month/Mois,Live Births/Naissances vivantes,Marriages/Mariages\n"
                + "".join(f"{y},{calendar.month_name[m]}/x,{m},1\n" for y, m in months)
            ).encode()
            return list(
                p.ontario(
                    dict(resource="r", first_year=2020, feed="catalogue"),
                    lambda k, url: files[k],
                )
            )

        months = [(2020, m) for m in range(1, 13)] + [(2021, 1)]
        [(date, url, rows)] = read(months)
        self.assertEqual((date, url), ("2020-01", source))
        self.assertEqual([r["value"] for r in rows], [78, 12])
        self.assertEqual(rows[0]["profile"], list(range(1, 13)))
        for invalid in (months[1:], months + months):
            with self.assertRaises(ValueError):
                read(invalid)

    def test_complete_local_days(self):
        lines = ["Date,Fremont Bridge Total,Fremont Bridge West,Fremont Bridge East"]
        for i in range(31 * 24):
            t = datetime(2024, 3, 1) + timedelta(hours=i)
            # Skip one Friday with missing data and the Sunday clock change.
            v = ",, " if i == 1 else "3,1,2"
            lines.append(t.strftime("%m/%d/%Y %I:%M:%S %p") + "," + v.strip())

        def read():
            return list(
                p.seattle(
                    dict(first_month="2024-03", feed="url"),
                    lambda *_: "\n".join(lines).encode(),
                )
            )

        [(_, _, rows)] = read()
        self.assertEqual(rows[0]["profile"], [[20, 9], [[60] * 24, [27] * 24]])
        self.assertEqual(rows[0]["value"], 72)
        lines[-1] = lines[-1].replace(",3,1,2", ",4,1,2")
        with self.assertRaises(ValueError):
            read()

    def test_both_currency_tables(self):
        def table(unit, values):
            cols = "Year $1 $2 $5 $10 $20 $50 $100".split() + [
                "$500 to $10,000",
                "Total",
            ]
            cells = lambda xs: "<tr>" + "".join(f"<td>{x}</td>" for x in xs) + "</tr>"
            return (
                f"<p>December 31 in billions of {unit}</p><table>"
                + cells(cols)
                + cells([2020] + values + [sum(values)])
                + "</table>"
            )

        files = {
            "counts": table("notes", [1] * 7 + [0]),
            "values": table("dollars", [1, 2, 5, 10, 20, 50, 100, 0]),
        }

        def read():
            return list(p.banknotes(dict(feed="a", values="b"), lambda k, _: files[k]))

        self.assertEqual(read()[0][2][-1]["profile"][1][-1], 188)
        for bad in (files["counts"], table("dollars", [1] * 8)):
            files["values"] = bad
            with self.assertRaises(ValueError):
                read()

    def test_noon_on_leap_day(self):
        hours = [
            dict(
                time=(datetime(2028, 1, 1) + timedelta(hours=i)).strftime(
                    "%d %b %Y %H:%M UT"
                ),
                phase=40,
                diameter=1864,
                distance=384400,
            )
            for i in range(366 * 24)
        ]
        hours[59 * 24 + 13]["phase"] = 41
        self.assertEqual(
            dict(p.lunar_days(json.dumps(hours), 2028))["2028-02-29"],
            [384400, 40, 1864, 1],
        )
        hours[12]["diameter"] = 2100
        with self.assertRaises(ValueError):
            list(p.lunar_days(json.dumps(hours), 2028))
        hours[1]["time"] = hours[0]["time"]
        with self.assertRaisesRegex(ValueError, "sequence"):
            list(p.lunar_days(json.dumps(hours), 2028))

    def test_lost_series_stops_import(self):
        current = {"latest": {"2020-01": {"file": "a", "hash": "old"}}}
        with patch.object(
            p,
            "banknotes",
            return_value=[("2020-01", "https://example.org", [{"id": "1"}])],
        ), patch.object(
            p, "read", return_value=[dict(hash="old", rows=[dict(id="100")])]
        ):
            with self.assertRaisesRegex(ValueError, "Missing previously"):
                list(
                    p.collect_source(
                        dict(id="usnotes", minimum_periods=1), None, current, []
                    )
                )
