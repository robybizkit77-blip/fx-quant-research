"""Test pilota Forex: incroci, classifica, narrativa condizionata."""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                       / "tools" / "forex_pilot"))

from build_snapshot import build_snapshot, cross, load_rows, narrative  # noqa: E402

SEED = {"rows": [
    {"Date": f"2026-12-{day:02d}", "EUR": 1.0, "USD": 1.10,
     "GBP": 0.85, "JPY": 160.0, "CHF": 0.95, "CAD": 1.50,
     "AUD": 1.65, "NZD": 1.80}
    for day in (14, 15, 16, 17, 18)] + [
    {"Date": "2026-12-21", "EUR": 1.0, "USD": 1.10, "GBP": 0.85,
     "JPY": 160.0, "CHF": 0.95, "CAD": 1.50, "AUD": 1.65, "NZD": 1.80}]}


class TestPilot(unittest.TestCase):
    def test_cross_math(self):
        row = SEED["rows"][0]
        self.assertAlmostEqual(cross(row, "EUR", "USD"), 1.10)
        self.assertAlmostEqual(cross(row, "USD", "JPY"), 160.0 / 1.10)
        self.assertAlmostEqual(cross(row, "GBP", "EUR"), 1.0 / 0.85)

    def test_28_pairs(self):
        snapshot = build_snapshot(load_rows(SEED), date(2026, 12, 22))
        self.assertEqual(len(snapshot["pairs"]), 28)
        self.assertEqual(snapshot["fixing_date"], "2026-12-21")

    def test_flat_day_narrative(self):
        snapshot = build_snapshot(load_rows(SEED), date(2026, 12, 22))
        text = " ".join(narrative(snapshot))
        self.assertIn("quasi ferma", text)

    def test_stale_fixing_no_daily_judgment(self):
        snapshot = build_snapshot(load_rows(SEED), date(2026, 12, 30))
        text = " ".join(narrative(snapshot))
        self.assertIn("troppo vecchio", text)
        self.assertNotIn("piu' forte della giornata", text)

    def test_strongest_currency_detected(self):
        rows = [dict(r) for r in SEED["rows"]]
        # CHF si rafforza: meno CHF per 1 EUR.
        rows[-1]["CHF"] = 0.93
        snapshot = build_snapshot(load_rows({"rows": rows}),
                                  date(2026, 12, 22))
        self.assertEqual(snapshot["ranking_1d"][0], "CHF")


if __name__ == "__main__":
    unittest.main()
