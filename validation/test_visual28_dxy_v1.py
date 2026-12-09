import unittest
from validation.visual28_dxy_v1 import value,apply
class TestProxy(unittest.TestCase):
    def test_formula(self):
        p={"USD":1.0801,"JPY":173.95,"GBP":0.83413,"CAD":1.5412,"CHF":0.9223}
        self.assertAlmostEqual(value(p,11.0),50.14348112*1.0801**(-.576)*(173.95/1.0801)**.136*(1.0801/.83413)**(-.119)*(1.5412/1.0801)**.091*(11/1.0801)**.042*(.9223/1.0801)**.036,places=3)
    def test_missing_receipt(self):
        d={};self.assertEqual(apply(d,None)["added"],0)
    def test_unavailable(self):
        d={};self.assertEqual(apply(d,{"status":"SOURCE_UNAVAILABLE"})["status"],"SOURCE_UNAVAILABLE")
