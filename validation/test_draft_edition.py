"""Test bozza edizione desk: limiti dichiarati, hash stabile."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                       / "tools" / "desk_edition"))

from draft_edition import draft, input_hash  # noqa: E402

CONTRACT = {"families": [
    {"label": "OIS breve", "status_override": "blocked_rights"},
    {"label": "FX fixing", "status_override": None},
]}
SNAPSHOT = {"fixing_date": "2026-12-21", "fixing_age_days": 1,
            "ranking_1d": ["AUD", "NZD", "CHF", "CAD",
                           "EUR", "USD", "JPY", "GBP"]}
CALENDAR = [{"date": "2026-12-23", "ccy": "USD", "title": "GDP",
             "consensus_candidates": [
                 {"feed_title": "Final GDP q/q", "forecast": "4.3%"}]}]


class TestDraft(unittest.TestCase):
    def test_draft_declares_limits_and_approval(self):
        text, _ = draft(CONTRACT, SNAPSHOT, CALENDAR)
        self.assertIn("BOZZA da approvare", text)
        self.assertIn("OIS breve: non usato come prova fresca", text)
        self.assertIn("Thesis Strength", text)
        self.assertIn("Final GDP q/q atteso 4.3%", text)

    def test_hash_stable_and_sensitive(self):
        first = input_hash([CONTRACT, SNAPSHOT])
        self.assertEqual(first, input_hash([CONTRACT, SNAPSHOT]))
        changed = dict(SNAPSHOT, fixing_date="2026-12-22")
        self.assertNotEqual(first, input_hash([CONTRACT, changed]))

    def test_missing_snapshot_no_fake_judgment(self):
        text, _ = draft(CONTRACT, {}, [])
        self.assertIn("insufficienti", text)


if __name__ == "__main__":
    unittest.main()
