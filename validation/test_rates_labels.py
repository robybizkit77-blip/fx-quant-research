"""Test etichette tassi sui valori audit 22/12/2026."""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                       / "tools" / "rates_labels"))

from rates_labels import label, labels_from_audit, ois_labels  # noqa: E402

AS_OF = date(2026, 12, 22)


class TestLabels(unittest.TestCase):
    def test_daily_fresh_and_stale(self):
        self.assertEqual(label("USD", "2026-12-21", AS_OF)["verdict"],
                         "in cadenza")
        self.assertEqual(label("CHF", "2026-09-30", AS_OF)["verdict"],
                         "ritardo vero")

    def test_weekly_cadence_aud(self):
        self.assertEqual(label("AUD", "2026-12-16", AS_OF)["verdict"],
                         "in cadenza")
        self.assertEqual(label("NZD", "2026-12-01", AS_OF)["verdict"],
                         "ritardo vero")

    def test_audit_and_ois(self):
        audit = {"rates": {"EUR": {"current_as_of": "2026-12-18",
                                   "status": "RECENT"}}}
        labels = labels_from_audit(audit, AS_OF)
        self.assertEqual(labels[0]["age_days"], 4)
        ois = ois_labels({"currencies": {
            "EUR": {"status": "WITHHELD",
                    "operational_as_of": "2026-12-21"},
            "CHF": {"status": "GREEN_ESTIMATED",
                    "operational_as_of": "2026-12-21"}}})
        by_ccy = {item["currency"]: item for item in ois}
        self.assertIn("non disponibile", by_ccy["EUR"]["ois_label"])
        self.assertIn("stima dichiarata", by_ccy["CHF"]["ois_label"])


if __name__ == "__main__":
    unittest.main()
