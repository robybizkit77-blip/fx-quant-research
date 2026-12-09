import unittest
from validation.visual28_g8_rates_v1 import candidates,curve,select_pins,UNIT,narrative
class G8RatesTests(unittest.TestCase):
    def test_nominal_candidates_exclude_real_mortgage_spread(self):
        rows=[{"label":x,"unit":"%"} for x in ["Rendimento 10Y","Rendimento reale 10Y","Mutuo 2Y","Spread Treasury 2Y 10Y","Bund 2Y"]]
        r=candidates(rows)
        self.assertEqual([x["index"] for x in r["10Y"]],[0])
        self.assertEqual([x["index"] for x in r["2Y"]],[4])
    def test_curve_uses_common_dates(self):
        a={f"2026-12-0{i}":4+i/100 for i in range(1,8)}
        b={f"2026-12-0{i}":4+i/50 for i in range(1,7)}
        r=curve(a,b)
        self.assertEqual(r["to"],"2026-12-06")
        self.assertEqual(r["shape"],"steepening")
        self.assertEqual(r["direction"],"both_up")

    def test_pinned_cad_empty_unit_only(self):
        row={"label":"Rendimento 2Y","engine_series_id":"CAD_RATES_2016_2026_2Y","source_series_id":"v39051","frequency":"daily","unit":"","dates":["2026-12-01"],"values":[3.0],"last_date":"2026-12-01","last_value":3.0,"observation_count":1}
        selected,evidence=select_pins("CAD",[row])
        self.assertIn("2Y",selected)
        self.assertEqual(evidence["2Y"]["unit_evidence"],"STATCAN_VECTOR_PERCENT_CONTRACT")
        self.assertEqual(select_pins("CAD",[dict(row,source_series_id="wrong")])[0],{})

    def test_percent_per_annum(self):
        self.assertIn("% p.a.",UNIT)
    def test_no_invented_causality(self):
        self.assertEqual(narrative("GBP",{"status":"MISSING"}),"Dati comuni insufficienti.")
