"""Test del collettore osservazioni (passo 1b).

Fixture sintetiche con la stessa forma dei metadati upstream:
il collettore deve leggere le date, non inventarle, e dichiarare
le famiglie senza lettura automatica lasciandole seed.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "freshness"))

from collect_observations import apply, collect  # noqa: E402


def write(directory, name, payload):
    (Path(directory) / name).write_text(
        json.dumps(payload), encoding="utf-8")


class TestCollect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        write(self.dir, "ECB_G8_PRICE_HISTORY.json",
              {"last_as_of": "2026-12-21", "pair_count": 28})
        write(self.dir, "V250_COT_CHART_DATA.json",
              {"USD": {"dates": ["2026-12-09", "2026-12-16"]},
               "EUR": {"dates": ["2026-12-16"]}})
        write(self.dir, "RATES_AUDIT_METADATA.json",
              {"rates": {
                  "USD": {"current_as_of": "2026-12-21"},
                  "JPY": {"current_as_of": "2026-12-18"},
                  "CHF": {"current_as_of": "2026-09-30"}}})
        write(self.dir, "OIS_SOURCE_READINESS_VIEW.json",
              {"as_of": "2026-12-22", "blocked_currency_count": 4})
        write(self.dir, "MACRO_CONSENSUS_SECONDARY_V1.json",
              {"status": "PROVIDER_ACTIVE_NO_MATCHED_VALUES",
               "events": [], "generated_at_utc": "2026-12-22T09:01:46Z"})

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_dates_from_metadata(self):
        updates = collect(self.dir)
        self.assertEqual(
            updates["fx_fixing_ecb_upstream"]["last_observation"],
            "2026-12-21")
        self.assertEqual(updates["cot_cftc"]["last_observation"],
                         "2026-12-16")

    def test_rates_family_as_fresh_as_oldest_currency(self):
        updates = collect(self.dir)
        self.assertEqual(
            updates["rates_2y10y_usd_jpy"]["last_observation"],
            "2026-12-18")
        self.assertEqual(
            updates["rates_2y10y_chf"]["last_observation"],
            "2026-09-30")

    def test_blocked_and_broken_overrides(self):
        updates = collect(self.dir)
        self.assertEqual(
            updates["ois_short_eur_usd_cad_nzd"]["status_override"],
            "blocked_rights")
        self.assertEqual(
            updates["calendar_consensus"]["status_override"],
            "broken_matching")

    def test_missing_files_leave_families_seed(self):
        with tempfile.TemporaryDirectory() as empty:
            self.assertEqual(collect(empty), {})

    def test_apply_reports_changes(self):
        contract = {"families": [{
            "id": "fx_fixing_ecb_upstream", "label": "FX fixing",
            "last_observation": "2026-12-18"}]}
        updated, changes = apply(contract, collect(self.dir))
        self.assertEqual(updated["families"][0]["last_observation"],
                         "2026-12-21")
        self.assertEqual(len(changes), 1)
        # Il contratto originale non viene mutato.
        self.assertEqual(contract["families"][0]["last_observation"],
                         "2026-12-18")


if __name__ == "__main__":
    unittest.main()
