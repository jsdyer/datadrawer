from contextlib import redirect_stdout
from io import StringIO
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import archive
import collect
from drawers import thaidebt as bot
import provider_access
from inputs import inventory, api_register

META = archive.read(archive.DATA / "thaidebt/about.json")
SEED = archive.read(ROOT / "examples/thai-debt-dec-2026.json")["quarters"]


def payload():
    # Simulated Observations response. Table values are from the reviewed release.
    return {"result": {"api": "Observations", "series": [
        {"series_code": code, "frequency": "Quarterly", "unit_th": "ร้อยละ",
         "observations": [{"period_start": q, "value": f"{v[key]:.7f}"} for q, v in reversed(SEED.items())]}
        for key, code in reversed(bot.CODES.items())]}}


class ThaiDebt(unittest.TestCase):
    def test_table_and_api_agree_despite_reordering(self):
        values = bot.parse(json.dumps(payload()), date(2027, 1, 2))
        self.assertEqual(len(values), 6)
        self.assertEqual(values["2026-07"], dict(gdp=84.1, income=148.3))
        self.assertEqual(values["2026-04"], dict(gdp=85.0, income=148.0))
        self.assertEqual(values["2025-10"], dict(gdp=86.7, income=148.2))

    def test_fail_closed_on_invalid_or_incomplete_data(self):
        for mutate in (
            lambda item: item.update(series_code=None),
            lambda item: item.update(series_code=bot.CODES["gdp"]),
            lambda item: item.update(frequency="Monthly"),
            lambda item: item.update(unit_th="THB"),
            lambda item: item["observations"].pop(),
            lambda item: item["observations"].append(item["observations"][0]),
            lambda item: item["observations"][0].update(period_start="2026-Q5"),
            lambda item: item["observations"][0].update(period_start="2027-Q1"),
            lambda item: item["observations"][0].update(value="private-echo"),
            lambda item: item["observations"][0].update(value=None),
            lambda item: item["observations"][0].update(value="-1"),
        ):
            response = payload()
            mutate(response["result"]["series"][0])
            with patch.object(bot, "fetch", return_value=json.dumps(response).encode()), self.assertRaisesRegex(
                    ValueError, "^Bank of Thailand Statistics returned incomplete or unexpected series"):
                bot.request(META)

    def test_header_only_and_safe_failure_states(self):
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value.read.return_value = json.dumps(payload()).encode()
        with patch.dict(os.environ, {"BOT_STATS_TOKEN":"synthetic-test-header"}), patch.object(
                provider_access, "build_opener", return_value=opener):
            provider_access.fetch("bot", META["request"]["url"])
            sent = opener.open.call_args.args[0]
            self.assertEqual(sent.headers["Authorization"], "synthetic-test-header")
            self.assertNotIn("synthetic-test-header", sent.full_url)
            with self.assertRaisesRegex(ValueError, "Unexpected destination"):
                provider_access.fetch("bot", "https://gateway.api.bot.or.th.example.net/observations/")
        for error, status in (("Missing repository credential for bot", "missing"),
                              ("bot returned HTTP 401", "rejected"), ("bot returned HTTP 403", "rejected"),
                              ("bot returned HTTP 429", "quota"), ("not for publishing", "upstream")):
            with patch.object(bot, "fetch", side_effect=ValueError(error)), self.assertRaises(ValueError) as ex:
                bot.request(META)
            self.assertEqual(str(ex.exception), bot.ERRORS[status])
        with patch.object(bot, "fetch", return_value=b"<html>Maintenance</html>"), self.assertRaisesRegex(ValueError, "unavailable"):
            bot.request(META)

    def test_import_is_not_a_key_check_and_failure_preserves_good_data(self):
        with tempfile.TemporaryDirectory() as name:
            data = Path(name)
            folder = data / "thaidebt"
            archive.save(folder / "about.json", META)
            with (patch.object(collect, "DATA", data), patch.object(archive, "DATA", data),
                  patch.object(bot, "fetch") as fetch, patch.object(bot, "datetime") as clock,
                  patch.dict(os.environ, {"GITHUB_OUTPUT":"", "GITHUB_EVENT_NAME":"schedule"})):
                clock.now.return_value = datetime(2027, 1, 2, tzinfo=timezone.utc)
                collect.collect(seed=ROOT / "examples", force=True)
                fetch.assert_not_called()
                self.assertEqual(bot.diagnostics(archive.read(folder / "index.json")),
                                 dict(key="BOT_STATS_TOKEN", status="pending", checkedAt=None, lastSuccessAt=None))
                def register():
                    return api_register(inventory(archive.read(data / "status.json")["drawers"], []), [])
                self.assertFalse(register()["active"])
                fetch.side_effect = ValueError("bot returned HTTP 503")
                # Assert the real warning format locally. GitHub interprets
                # printed workflow commands as production annotations.
                with (patch.object(bot, "PAUSE_START", "2000-01-01T00:00:00Z"),
                      patch.object(bot, "PAUSE_END", "2099-01-01T00:00:00Z"),
                      redirect_stdout(StringIO()) as outage):
                    collect.collect(initialize=True)
                self.assertIn("::warning::Bank of Thailand API unavailable during scheduled maintenance.",
                              outage.getvalue())
                paused = archive.read(folder / "index.json")
                self.assertEqual(paused["retry_after"], "2099-01-01T00:00:00Z")
                self.assertEqual(bot.diagnostics(paused)["status"], "upstream")
                self.assertIsNone(bot.diagnostics(paused)["lastSuccessAt"])
                self.assertTrue(archive.read(data / "status.json")["drawers"]["thaidebt"]["errors"])
                self.assertFalse(register()["active"])
                fetch.reset_mock()
                fetch.side_effect = None
                fetch.return_value = json.dumps(payload()).encode()
                collect.collect(initialize=True, force=True)
                fetch.assert_called_once_with("bot", META["request"]["url"])
                normal = archive.read(folder / "index.json")
                self.assertEqual(bot.diagnostics(normal)["status"], "ok")
                self.assertEqual(register()["active"][0]["name"], "Bank of Thailand Statistics")
                fetch.side_effect = ValueError("bot returned HTTP 401")
                with redirect_stdout(StringIO()) as rejection:
                    collect.collect(force=True)
                self.assertIn("::warning::Earlier records retained", rejection.getvalue())
                self.assertIn(bot.ERRORS["rejected"], rejection.getvalue())
                failed = archive.read(folder / "index.json")
                self.assertEqual(failed["latest"], normal["latest"])
                self.assertEqual(bot.diagnostics(failed)["lastSuccessAt"], normal["checked"])
                self.assertEqual(bot.diagnostics(failed)["status"], "rejected")
                self.assertTrue(archive.read(data / "status.json")["errors"])

    def test_only_known_downtime_can_pause_the_source(self):
        index = dict(errors=[bot.ERRORS["upstream"]], attempted="2027-01-02T10:31:40Z", latest={"2026-07":{}})
        self.assertTrue(bot.planned_pause(index))
        for code in ("missing", "rejected", "invalid", "quota"):
            self.assertFalse(bot.planned_pause(dict(index, errors=[bot.ERRORS[code]])))
        self.assertFalse(bot.planned_pause(dict(index, attempted=bot.PAUSE_END)))
