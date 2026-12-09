import unittest
from validation.visual28_continuity_v1 import strict_tail,source_backed,REVIEWED_SHARED_RATES
class TestAtomic(unittest.TestCase):
    def row(self,ds,vs):
        return dict(dates=ds,values=vs,last_date=ds[-1],last_value=vs[-1],observation_count=len(ds),unit='Percent')
    def test_append(self):
        a=self.row(['2026-12-04'],[1.2]);b=self.row(['2026-12-04','2026-12-07'],[1.2,1.3])
        self.assertTrue(strict_tail(a,b))
        b['values'][0]=1.1;self.assertFalse(strict_tail(a,b))
    def test_bad_date(self):
        self.assertFalse(strict_tail(self.row(['2026-12-04'],[1.2]),self.row(['2026-12-04','2026-12-03'],[1.2,1.3])))
    def test_receipt(self):
        self.assertFalse(source_backed({}))
        self.assertTrue(source_backed({'staging_update_receipt':{'status':'DIRECT_APPEND_TESTED','source_sha256':'a'*64}}))
    def test_scope(self):
        from validation.visual28_continuity_v1 import REVIEWED_STANDALONE_RATES,CAD_VECTOR
        self.assertEqual(len(REVIEWED_SHARED_RATES),6)
        self.assertEqual(len(REVIEWED_STANDALONE_RATES),4)
        self.assertEqual(len(CAD_VECTOR),5)
        self.assertIn(('liq','liquidity'),REVIEWED_SHARED_RATES.values())
    def test_canadian_contract(self):
        from validation.visual28_continuity_v1 import reviewed_source
        a={'frequency':'daily','engine_series_id':'CAD_RATES_2016_2026_Long','source_series_id':'v39056'}
        y={'staging_update_receipt':{'status':'DIRECT_APPEND_TESTED','different':0,'source_unit':'Percent','source_sha256':'a'*64}}
        self.assertTrue(reviewed_source('CAD',a,y))
        a['source_series_id']='v39055'
        self.assertFalse(reviewed_source('CAD',a,y))
