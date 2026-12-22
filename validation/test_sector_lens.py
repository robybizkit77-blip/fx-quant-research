"""Test lente settori."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                       / "tools" / "sector_lens"))

from render_lens import active_sectors, load, render  # noqa: E402


class TestLens(unittest.TestCase):
    def setUp(self):
        self.config = load()

    def test_housing_chain(self):
        housing = self.config["sectors"]["immobiliare"]
        self.assertIn("permessi", housing["leading"])
        self.assertIn("cantieri", housing["coincident"])
        self.assertIn("insolvenze", housing["stress"])

    def test_relevance_filters_low(self):
        self.assertIn("immobiliare", active_sectors(self.config, "CAD"))
        self.assertNotIn("immobiliare",
                         active_sectors(self.config, "JPY"))

    def test_render_declares_inventory(self):
        text = render(self.config)
        self.assertIn("da inventariare", text)
        self.assertIn("## NZD", text)


if __name__ == "__main__":
    unittest.main()
