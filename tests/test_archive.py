import sys, pathlib, unittest, tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import collect as c
from drawers import row, parkingspaces, checkpointtime


class Archive(unittest.TestCase):
    def test_revisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = pathlib.Path(tmp)
            i = dict(latest={})
            for value in [1, 1, 2, 1]:
                c.add(
                    f,
                    i,
                    "2026-12",
                    "https://example.org",
                    [row("a", "A", value)],
                    "now",
                )
            self.assertEqual(len(c.read(f / "2026.json")), 3)
        with self.assertRaises(ValueError):
            c.validate([row("a", "A", 0), row("a", "B", 2)])

    def test_parking_bad_counter_does_not_drop_other_parkades(self):
        counts = [0, 10, 11, -1, None, True, "6"]
        records = [
            dict(lotID=i, name=str(i), address="A", valid=True, empty=v, total=10)
            for i, v in enumerate(counts)
        ]
        readings = parkingspaces.rows(records)
        self.assertEqual([r["value"] for r in readings], [0, 10] + [None] * 5)
        self.assertTrue(all(r["capacity"] is None for r in readings[2:]))

    def test_no_usable_parking_feed_keeps_last_capture(self):
        from unittest.mock import patch
        bad = '[{"lotID":1,"name":"A","address":"A","valid":true,"empty":11,"total":10}]'
        with patch.object(parkingspaces, "get", return_value=bad):
            with self.assertRaisesRegex(ValueError, "No valid parking readings"):
                list(parkingspaces.collect(None, {}, []))

    def test_feeds(self):
        self.assertIsNone(
            parkingspaces.rows([dict(valid=False, lotID=1, name="A", address="A")])[0][
                "value"
            ]
        )
        b = '<div id="block-catsawaittimes"><table><tr><td>A</td><td>5–10 min</td></tr><tr><td>B</td><td>Not available</td></tr></table></div>'.encode()
        x = checkpointtime.extract(
            "Test", b"<!doctype html><meta charset=utf-8>" + b, "url", "now"
        )
        self.assertEqual((x[0]["lower"], x[0]["value"], x[1]["value"]), (5, 10, None))

    def test_drawers(self):
        for k, d in c.read(c.DATA / "status.json")["drawers"].items():
            folder = c.DATA / k
            idx = c.read(folder / "index.json")["latest"]
            self.assertEqual(len(idx), d["periods"])
            for bucket in set(x["file"] for x in idx.values()):
                seen = {}
                for x in c.read(folder / bucket):
                    c.validate(x["rows"], d.get("signed", False))
                    self.assertEqual(c.sha(c.dump([x["rows"], x["source"]])), x["hash"])
                    seen[x["period"]] = x["hash"]
                self.assertEqual(
                    seen, {t: r["hash"] for t, r in idx.items() if r["file"] == bucket}
                )

    def test_ferry_calendar_and_page_integrity(self):
        import json
        from drawers.historical import records

        meta = dict(id="halifax", feed="https://example.org")
        data = dict(
            f0=dict(
                features=[
                    dict(
                        attributes=dict(
                            OBJECTID=1,
                            ROUTE_DATETIME=1735693200000,
                            ROUTE_NUMBER="DH",
                            ROUTE_NAME="Dartmouth",
                            RIDERSHIP_TOTAL=9,
                        )
                    )
                ]
            ),
            fcount=dict(count=1),
        )

        def read(k, url):
            return json.dumps(data[k])

        period, r = list(records(meta, read))[0]
        self.assertEqual((period, r["value"]), ("2024-12", 9))
        data["fcount"]["count"] = 2
        with self.assertRaises(ValueError):
            list(records(meta, read))
        data["f0"]["features"] *= 2
        with self.assertRaises(ValueError):
            list(records(meta, read))

    def test_full_year_state_data(self):
        from drawers.historical import statewide

        for temperature, field, code, m, missing, expected in [
            (True, "tmpcst", "002", 14.0, -99.9, -10.0),
            (False, "pcpnst", "001", 1.0, -9.99, 304.8),
        ]:
            directory = f'<a href="climdiv-{field}-v1.0.0-20261101">'.encode()

            def line(i, yr, jan):
                return f"{i:03}{code}{yr}" + f"{jan:7.2f}" + f"{m:7.2f}" * 11

            raw = "\n".join(
                [line(i, 2025, m) for i in range(1, 51)] + [line(1, 2026, missing)]
            ).encode()
            rows = list(statewide(directory, lambda k, u: raw, "url", temperature))
            self.assertEqual(len(rows), 50)
            self.assertEqual(
                (rows[44][1]["name"], rows[44][1]["value"]), ("Washington", expected)
            )

    def test_migration_balances(self):
        idx = c.read(c.DATA / "move/index.json")["latest"]
        bucket = c.read(c.DATA / "move" / idx["1961-07"]["file"])
        for e in bucket:
            rows = {r["id"]: r["value"] for r in e["rows"]}
            self.assertEqual(
                rows["Nova Scotia"], rows["Nova Scotia-in"] - rows["Nova Scotia-out"]
            )

    def test_statcan_scaling_suppression_and_units(self):
        import io, zipfile
        from drawers.public_series import agriculture

        def load(unit):
            b = io.BytesIO()
            with zipfile.ZipFile(b, "w") as z:
                z.writestr(
                    "32100354.csv",
                    "REF_DATE,GEO,Maple products,UOM,SCALAR_FACTOR,VECTOR,VALUE,STATUS\n"
                    + f"1924,Canada,Production of maple syrup,{unit},thousands,v1,2.5,\n1925,Canada,Production of maple syrup,Gallons,thousands,v1,,x\n",
                )
            return list(agriculture(b.getvalue(), True))

        a, b = load("Gallons")
        self.assertEqual(a[1]["value"], 2500)
        self.assertIsNone(b[1]["value"])
        self.assertIn("Suppressed", b[1]["detail"])
        with self.assertRaises(ValueError):
            load("Litres")

    def test_vital_inconsistency_does_not_create_a_deceptive_peak(self):
        from drawers.public_series import vital

        b = b"COUNTIES,YEAR,POPULATION,LIVE BIRTHS,BIRTH RATE,DEATHS,DEATH RATE,EXCESS OF BIRTHS OVER DEATHS,NATURAL INCREASE RATE\nCAPE BRETON,2020,100708,7222,7.2,1319,13.1,-597,-5.9"
        a = [r for t, r in vital(b, False)]
        self.assertEqual([x["value"] for x in a[:3]], [None, 1319, None])
        self.assertIn("7222", a[0]["detail"])
        self.assertEqual(a[3]["value"], 7.2)

    def test_transport_and_generation_units(self):
        from drawers.public_series import power, roads, calgary

        a = list(
            power(
                b"MSN,YYYYMM,Value,Unit,Description\nx,202512,37,Million Kilowatthours,November\nx,202513,-5,Million Kilowatthours,Pumped storage"
            )
        )
        self.assertEqual([(t, r["value"]) for t, r in a], [("2025", -5)])
        b = list(
            roads(
                b"year,local_authority_id,local_authority_name,all_motor_vehicles,cars_and_taxis\n1993,1,Place,1.4e+06,900000",
                True,
            )
        )
        self.assertEqual(b[0][1]["value"], 1400000)
        c = list(
            calgary(
                b"Date,Ridership,Bus Boarding Passengers\n2025/06,9,12\n2025/07,,",
                False,
            )
        )
        self.assertEqual(
            [(t, r["unit"]) for t, r in c],
            [("2025-06", "trips"), ("2025-06", "boardings")],
        )

    def test_bls_registration_retry_after_public_capture(self):
        import os
        from unittest.mock import patch
        import archive
        from drawers import historical

        binding = {"BLS_REGISTRATION_KEY": "test-binding", "GITHUB_EVENT_NAME": "schedule", "GITHUB_OUTPUT": ""}
        meta = c.read(c.DATA / "workshareus/about.json")

        def capture(access):
            observation = row(meta["default"], "Participation", 61.5, access=access)
            return [("2025-01", meta["url"], [observation], c.now())]

        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp)
            c.save(folder / "workshareus/about.json", meta)
            with (
                patch.object(c, "DATA", folder),
                patch.object(archive, "DATA", folder),
                patch.object(historical, "collect_source") as reader,
                patch.dict(os.environ, binding),
            ):
                reader.return_value = capture("Public API after BLS declined the registered request")
                c.collect(force=True)
                reader.reset_mock()
                c.collect()
                reader.assert_not_called()
                reader.return_value = capture("Repository credential")
                c.collect(initialize=True)
                reader.assert_called_once()
                saved = c.read(folder / "workshareus/index.json")
                self.assertEqual(saved["checked_access"], "Repository credential")
                reader.reset_mock()
                c.collect(initialize=True)
                reader.assert_not_called()

    def test_rolling_year_keeps_history_and_last_successful_run(self):
        import io, os
        from contextlib import redirect_stdout
        from unittest.mock import patch
        import archive
        from drawers import historical

        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp)
            c.save(
                folder / "cstation/about.json", c.read(c.DATA / "cstation/about.json")
            )
            with (
                patch.object(c, "DATA", folder),
                patch.object(archive, "DATA", folder),
                patch.object(historical, "get") as fetch,
                patch.dict(
                    os.environ,
                    GITHUB_REPOSITORY="jsdyer/datadrawer",
                    GITHUB_RUN_ID="11",
                    GITHUB_OUTPUT="",
                ),
            ):
                def municipal_response(url):
                    if url.endswith("?$select=count(*)"):
                        return b'[{"count":"1"}]'
                    self.assertTrue(url.endswith("/api/v3/views/3u7d-jj5c/export.csv"))
                    return fetch.return_value
                fetch.side_effect = municipal_response
                for year in [2024, 2025, 2026]:
                    fetch.return_value = (
                        f"Year,Station,Boardings\n{year},City Hall,10\n".encode()
                    )
                    c.collect(force=True)
                status = c.read(folder / "status.json")["drawers"]["cstation"]
                self.assertEqual((status["periods"], status["checked_run"]), (3, "11"))
                os.environ["GITHUB_RUN_ID"] = "12"
                fetch.return_value = b"Year,Station,Boardings\n2025,City Hall,19\n"
                # Exercise a real warning without posting a synthetic incident to Actions.
                with redirect_stdout(io.StringIO()) as log:
                    c.collect(force=True)
                self.assertIn("::warning::Earlier records retained", log.getvalue())
                failed = c.read(folder / "status.json")["drawers"]["cstation"]
                self.assertTrue(failed["errors"])
                self.assertEqual(failed["checked_run"], "11")
                self.assertEqual(failed["last"], "2026-01")

    def test_culture_scale_and_suspect_station_multiplier(self):
        from drawers.culture import culture
        import io, zipfile

        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as z:
            z.writestr(
                "x.csv",
                "REF_DATE,GEO,Operating and financial detail,North American Industry Classification System (NAICS),UOM,SCALAR_FACTOR,VECTOR,VALUE,STATUS,SYMBOL\n1999,Canada,Sales,Private,Dollars,thousands,v1,1.2,,\n1999,City,Number of stations,Private,Number,thousands,v2,22,,\n",
            )
        a, b = list(culture("radio", "x", data.getvalue()))
        self.assertEqual(a[1]["value"], 1200)
        self.assertIsNone(b[1]["value"])
        self.assertIn("22", b[1]["detail"])

    def test_prediction_and_incomplete_eclipse_catalogue(self):
        from drawers.culture import groundhog, eclipses

        self.assertEqual(
            next(groundhog(b"Year,Prediction\n2001,No Shadow (Early Spring)"))[1][
                "value"
            ],
            0,
        )
        with self.assertRaises(KeyError):
            list(groundhog(b"Year,Prediction\n2001,Unknown"))
        with self.assertRaises(ValueError):
            list(
                eclipses(
                    b"<table><tr><td>Partial P 0 Annular A 0 Total T 0 Hybrid H 0</td></tr></table>",
                    2001,
                    "https://example.org",
                )
            )
