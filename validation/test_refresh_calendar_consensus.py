import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.calendar_consensus.refresh_receipt import build_receipt

FEED = [
 {"title":"Unemployment Claims","country":"USD","date":"2026-12-31T08:30:00-05:00","forecast":"188K","previous":"181K"},
 {"title":"FOMC Meeting Minutes","country":"USD","date":"2026-12-30T14:00:00-05:00","forecast":"","previous":""},
 {"title":"ISM Manufacturing PMI","country":"USD","date":"2027-01-05T10:00:00-05:00","forecast":"48.4","previous":"48.2"},
 {"title":"Bank Holiday","country":"AUD","date":"2026-12-31T16:00:00-05:00","forecast":"","previous":""},
]
class Refresh(unittest.TestCase):
    def test_only_forecast_matches_in_receipt(self):
        r = build_receipt(FEED, "2026-12-31")
        self.assertEqual(r["as_of"], "2026-12-31")
        self.assertIn("secondaria", r["source"])
        self.assertEqual(r["matched"]["2026-12-31|USD|Unemployment Claims"]["consensus"], "188K")
        self.assertEqual(r["matched"]["2027-01-05|USD|ISM Manufacturing PMI"]["consensus"], "48.4")
        self.assertFalse(any("FOMC" in k for k in r["matched"]))  # forecast vuoto = N.V.
    def test_past_events_dropped(self):
        r = build_receipt(FEED, "2027-01-06")
        self.assertEqual(r["matched"], {})
    def test_empty_feed_rejected(self):
        with self.assertRaises(ValueError):
            build_receipt([], "2026-12-31")
if __name__ == "__main__":
    unittest.main()
