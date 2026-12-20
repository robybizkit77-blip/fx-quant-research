"""Regression tests for the conservative automatic macro reading."""
import unittest
from tools.visual28_auto_macro_v1 import observe, growth_text, inflation_text, policy_text

class MacroReading(unittest.TestCase):
    def row(self):
        spec=dict(label="PIL",source_series_id="official",unit="% QoQ",frequency="quarterly",source_url="https://example.org/official",source_name="Official",mode="rate")
        row=dict(spec,dates=["2026-04","2026-07"],values=[0.6,0.2],last_date="2026-07",last_value=0.2)
        return row,spec
    def test_growth_turning_points(self):
        row,spec=self.row()
        g,hold=observe([row],spec,"2026-12-20")
        self.assertIsNone(hold)
        self.assertIn("ritmo più lento",growth_text(g))
        row.update(values=[-0.4,0.2])
        g,hold=observe([row],spec,"2026-12-20")
        self.assertIn("torna a crescere",growth_text(g))
        row.update(values=[0.6,-0.2],last_value=-0.2)
        g,hold=observe([row],spec,"2026-12-20")
        self.assertIn("passa dalla crescita alla contrazione",growth_text(g))
    def test_reject_stale_future_missing_and_changed_provenance(self):
        row,spec=self.row()
        for change in (dict(dates=["2026-01","2026-07"]),dict(dates=["2026-01","2026-04"],last_date="2026-04"),dict(dates=["2026-10","2027-01"],last_date="2027-01"),dict(source_url="https://example.net/"),dict(unit="Index"),dict(source_name="fonte primaria non esposta"),dict(values=[None,0.2])):
            with self.subTest(change=change):
                g,hold=observe([dict(row,**change)],spec,"2026-12-20")
                self.assertIsNone(g);self.assertTrue(hold)
    def test_index_yoy_and_policy(self):
        row,spec=self.row()
        spec.update(frequency="monthly",unit="index",mode="index_yoy",label="Core PCE")
        dates=[f"{y}-{m:02}" for y,m in [(2025,9),(2025,10),(2025,11),(2025,12)]+[(2026,m) for m in range(1,11)]]
        values=[100]*12+[102,103]
        row=dict(spec,dates=dates,values=values,last_date=dates[-1],last_value=103)
        i,hold=observe([row],spec,"2026-12-20")
        self.assertIsNone(hold);self.assertAlmostEqual(i["previous"],2);self.assertAlmostEqual(i["latest"],3)
        self.assertIn("PCE core accelera",inflation_text("USD",i))
        self.assertIn("dilemma",policy_text("USD",i,dict(mode="rate",change=0.2)))
        self.assertIn("Non emerge una base sufficiente",policy_text("USD",i,None))

if __name__=="__main__":unittest.main()
