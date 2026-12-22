"""Test del semaforo di freschezza (passo 1).

Verifica la regola centrale: il giudizio e' rispetto alla cadenza
della famiglia, non alla data di oggi.
"""

import json
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "freshness"))

from check_freshness import evaluate  # noqa: E402

AS_OF = date(2026, 12, 22)


def family(last, green, yellow, **extra):
    base = {"last_observation": last,
            "green_max_age_days": green,
            "yellow_max_age_days": yellow}
    base.update(extra)
    return base


class TestEvaluate(unittest.TestCase):
    def test_daily_fresh_is_green(self):
        status, age = evaluate(family("2026-12-21", 3, 5), AS_OF)
        self.assertEqual((status, age), ("green", 1))

    def test_daily_stale_is_yellow_then_red(self):
        self.assertEqual(evaluate(family("2026-12-18", 3, 5), AS_OF)[0],
                         "yellow")
        self.assertEqual(evaluate(family("2026-12-10", 3, 5), AS_OF)[0],
                         "red")

    def test_monthly_at_last_release_is_green(self):
        # Inflazione di ottobre pubblicata a novembre: a dicembre
        # e' ancora l'ultima che esiste, quindi in cadenza.
        status, _ = evaluate(family("2026-11-15", 45, 75), AS_OF)
        self.assertEqual(status, "green")

    def test_weekly_cot_in_cadence(self):
        status, age = evaluate(family("2026-12-16", 9, 14), AS_OF)
        self.assertEqual((status, age), ("green", 6))

    def test_override_blocked_rights(self):
        status, age = evaluate(
            family(None, 3, 5, status_override="blocked_rights"), AS_OF)
        self.assertEqual((status, age), ("blocked_rights", None))

    def test_contract_seed_loads_and_evaluates(self):
        path = (Path(__file__).resolve().parents[1] / "tools"
                / "freshness" / "freshness_contract.json")
        contract = json.loads(path.read_text(encoding="utf-8"))
        as_of = date.fromisoformat(contract["as_of"])
        statuses = {f["id"]: evaluate(f, as_of)[0]
                    for f in contract["families"]}
        self.assertEqual(statuses["fx_fixing_ecb_upstream"], "green")
        self.assertEqual(statuses["fx_fixing_ecb_site"], "yellow")
        self.assertEqual(statuses["cot_cftc"], "green")
        self.assertEqual(statuses["rates_2y10y_chf"], "red")
        self.assertEqual(statuses["ois_short_eur_usd_cad_nzd"],
                         "blocked_rights")
        self.assertEqual(statuses["calendar_consensus"], "broken_matching")


if __name__ == "__main__":
    unittest.main()
