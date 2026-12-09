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
        self.assertEqual(len(REVIEWED_SHARED_RATES),2)
        self.assertEqual(set(REVIEWED_SHARED_RATES.values()),{('rates','real'),('rates','breakeven')})
