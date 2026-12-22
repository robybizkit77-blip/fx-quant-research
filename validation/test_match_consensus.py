"""Test matcher consensi sui casi reali del 23/12/2026.

Titoli ufficiali BEA e titoli feed ForexFactory letti il 22/12/2026:
il caso che oggi produce zero consensi deve produrre i candidati
giusti, senza inventare forecast vuoti.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                       / "tools" / "calendar_consensus"))

from match_consensus import match, match_calendar  # noqa: E402

OFFICIAL_GDP = {
    "ccy": "USD", "date": "2026-12-23", "time_local": "08:30",
    "timezone": "America/New_York",
    "title": "GDP (Third Estimate), Industries, Corporate Profits, "
             "State GDP, and State Personal Income",
}
OFFICIAL_PCE = {
    "ccy": "USD", "date": "2026-12-23", "time_local": "08:30",
    "timezone": "America/New_York",
    "title": "Personal Income and Outlays",
}
FEED = [
    {"title": "Core PCE Price Index m/m", "country": "USD",
     "date": "2026-12-23T08:30:00-05:00", "forecast": "0.2%",
     "previous": "0.3%"},
    {"title": "Final GDP q/q", "country": "USD",
     "date": "2026-12-23T08:30:00-05:00", "forecast": "4.3%",
     "previous": "4.3%"},
    {"title": "Final GDP Price Index q/q", "country": "USD",
     "date": "2026-12-23T08:30:00-05:00", "forecast": "1.9%",
     "previous": "1.9%"},
    {"title": "Personal Income m/m", "country": "USD",
     "date": "2026-12-23T08:30:00-05:00", "forecast": "0.3%",
     "previous": "0.7%"},
    {"title": "Personal Spending m/m", "country": "USD",
     "date": "2026-12-23T08:30:00-05:00", "forecast": "0.3%",
     "previous": "0.3%"},
    {"title": "GDP m/m", "country": "CAD",
     "date": "2026-12-23T08:30:00-05:00", "forecast": "0.2%",
     "previous": "-0.3%"},
    {"title": "Crude Oil Inventories", "country": "USD",
     "date": "2026-12-23T10:30:00-05:00", "forecast": "",
     "previous": "-2.1M"},
]


class TestMatch(unittest.TestCase):
    def test_gdp_long_title_matches_final_gdp(self):
        candidates = match(OFFICIAL_GDP, FEED)
        titles = [c["feed_title"] for c in candidates]
        self.assertIn("Final GDP q/q", titles)
        gdp = next(c for c in candidates
                   if c["feed_title"] == "Final GDP q/q")
        self.assertEqual(gdp["forecast"], "4.3%")

    def test_gdp_does_not_attract_personal_metrics(self):
        # Il titolo BEA contiene "State Personal Income": non deve
        # attirare Personal Income/PCE dell'altro rilascio stessa ora.
        titles = [c["feed_title"] for c in match(OFFICIAL_GDP, FEED)]
        self.assertNotIn("Personal Income m/m", titles)
        self.assertNotIn("Core PCE Price Index m/m", titles)

    def test_personal_income_release_has_multiple_metrics(self):
        candidates = match(OFFICIAL_PCE, FEED)
        titles = {c["feed_title"] for c in candidates}
        self.assertIn("Core PCE Price Index m/m", titles)
        self.assertIn("Personal Income m/m", titles)
        self.assertIn("Personal Spending m/m", titles)

    def test_wrong_currency_never_matches(self):
        candidates = match(OFFICIAL_GDP, FEED)
        self.assertNotIn("GDP m/m",
                         [c["feed_title"] for c in candidates])

    def test_empty_forecast_is_not_invented(self):
        official = {"ccy": "USD", "date": "2026-12-23",
                    "time_local": "10:30",
                    "timezone": "America/New_York",
                    "title": "Crude Oil Inventories"}
        self.assertEqual(match(official, FEED), [])

    def test_calendar_counts(self):
        enriched, counts = match_calendar(
            [OFFICIAL_GDP, OFFICIAL_PCE], FEED)
        self.assertEqual(counts["consensus_available_events"], 2)
        self.assertTrue(all(
            e["consensus_status"] == "MATCHED_SECONDARY"
            for e in enriched))


if __name__ == "__main__":
    unittest.main()
