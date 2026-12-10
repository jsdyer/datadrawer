import json
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from drawers.world_data import HIGH, agencies, hot_years, hotdays, leaving, retail


class WorldData(unittest.TestCase):
    def test_heat_includes_threshold_and_leap_day_and_checks_every_day(self):
        dates = [(date(2020, 1, 1) + timedelta(days=i)).isoformat() for i in range(366)]
        highs = [10] * 366
        highs[59] = 30
        highs[190] = 35
        d = dict(
            utc_offset_seconds=0,
            latitude=49,
            longitude=-123,
            daily_units={"time": "iso8601", HIGH: "°C"},
            daily={"time": dates, HIGH: highs},
        )

        def load():
            return list(
                hot_years("https://example.org", "bc", ["BC", 49, -123], d, 2020, 2020)
            )[0][1]

        r = load()
        self.assertEqual(r["value"], 2)
        self.assertEqual(r["profile"]["months"]["30"][1], 1)
        self.assertEqual(sum(r["profile"]["months"]["35"]), 1)
        self.assertIn("models=era5", r["source"])
        self.assertIn("end_date=2020-12-31", r["source"])
        highs[1] = None
        with self.assertRaises(ValueError):
            load()
        highs[1] = 10
        dates[59] = dates[58]
        with self.assertRaises(ValueError):
            load()

    def test_weather_waits_for_complete_years(self):
        for month, end in [(3, 2024), (4, 2025)]:

            def check(key, url):
                self.assertIn(f"end_date={end}-12-31", url)
                raise ValueError("stop here")

            with self.assertRaisesRegex(ValueError, "stop here"):
                list(
                    hotdays(
                        dict(
                            feed="https://example.org", cities={"bc": ["BC", 49, -123]}
                        ),
                        check,
                        date(2026, month, 1),
                    )
                )

    def test_agency_uses_annual_amounts_and_requires_year_end(self):
        item = dict(
            fiscal_year=2017,
            agency_total_outlayed=1250000,
            agency_total_obligated=3000000,
            agency_obligation_by_period=[dict(period=6), dict(period=12)],
        )
        d = dict(toptier_code="080", agency_data_by_year=[item, dict(fiscal_year=2018)])
        meta = dict(
            feed="https://example.org/", agencies={"080": "NASA"}, minimum_periods=1
        )

        def load():
            return [
                r["value"]
                for _, r in agencies(meta, lambda *_: json.dumps(d), date(2017, 12, 1))
            ]

        self.assertEqual(load(), [1.25, 3])
        item["agency_obligation_by_period"].pop()
        with self.assertRaises(ValueError):
            load()
        item["agency_obligation_by_period"].append(dict(period=12))
        d["toptier_code"] = "049"
        with self.assertRaises(ValueError):
            load()

    def test_sparse_survey_uses_positions_and_keeps_breaks(self):
        axes = dict(
            freq=["A"],
            unit=["AVG"],
            sex=["F", "T", "M"],
            geo=["FI"],
            time=["2020", "2021"],
        )
        dims = {
            k: dict(
                category=dict(
                    index={s: i for i, s in enumerate(v)}, label={"FI": "Finland"}
                )
            )
            for k, v in axes.items()
        }
        d = dict(
            source="ESTAT",
            extension=dict(id="YTH_DEMO_030", status=dict(label={"b": "break"})),
            id=list(axes),
            size=list(map(len, axes.values())),
            dimension=dims,
            value={"0": 21, "2": 22, "3": 23, "4": 24},
            status={"3": "b"},
        )

        def load():
            return dict(
                leaving(
                    {"feed": "https://example.org"},
                    lambda *_: json.dumps(d),
                    date(2026, 1, 1),
                )
            )

        self.assertEqual(load()["2020"]["profile"]["ages"], dict(F=21, M=24, T=22))
        self.assertEqual(
            load()["2021"]["profile"], dict(ages={"T": 23}, notes={"T": "break"})
        )
        d["status"]["2"] = "unknown"
        with self.assertRaises(ValueError):
            load()

    def test_shopping_rejects_mixed_releases_and_missing_months(self):
        meta = dict(feed="https://example.org/", sectors={"x": "All", "y": "Food"})
        dates = {"x": "a", "y": "a"}
        months = [
            dict(date="2008 " + m, value="5.2", sourceDataset="DRSI")
            for m in ["JAN", "FEB", "MAR"]
        ]

        def fetch(code, url):
            return json.dumps(
                dict(
                    description=dict(
                        cdid=code,
                        datasetId="DRSI",
                        title="Internet: SA: proportion of retail",
                        unit="",
                        date="2008 MAR",
                        releaseDate=dates[code],
                    ),
                    months=months,
                )
            )

        def load():
            return list(retail(meta, fetch, date(2026, 1, 1)))

        self.assertEqual(load()[0][1]["value"], 5.2)
        dates["y"] = "b"
        with self.assertRaises(ValueError):
            load()
        dates["y"] = "a"
        months.pop(1)
        with self.assertRaises(ValueError):
            load()
