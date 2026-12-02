import copy,datetime as dt,unittest
from macro_guard import reconcile
class TestMacro(unittest.TestCase):
 def setUp(self):
  self.x=dict(engine_series_id='a',label='Test',unit='index',category='Crescita',frequency='monthly',dates=[f'2026-{i:02}' for i in range(1,7)],values=list(range(6)),last_date='2026-06',last_value=5)
  self.y=copy.deepcopy(self.x);self.y.update(id='a',frequency='M',source_file='official.csv',current_vintage_provenance={'source_series_id':'A'})
  self.ref=copy.deepcopy(self.y);self.y['dates'].append('2026-07-01');self.y['values'].append(6);self.y.update(last_date='2026-07-01',last_value=6)
 def run_check(self,links=()):return reconcile({'USD':[self.x]},{'USD':[self.y]},{'USD':[self.ref]},links,dt.date(2026,12,2))
 def test_append(self):
  old=copy.deepcopy(self.x);r=self.run_check();self.assertEqual(r['proposals'][0]['observations'],[{'date':'2026-07','value':6}]);self.assertEqual(self.x,old);self.assertFalse(r['deployment'])
 def test_conflict(self):
  self.y['values'][0]=7;self.assertEqual(self.run_check()['rows'][0]['status'],'HISTORICAL_CONFLICT')
 def test_unit(self):
  self.y['unit']='pct';self.assertEqual(self.run_check()['rows'][0]['status'],'METADATA_MISMATCH')
 def test_source(self):
  self.y['current_vintage_provenance']['source_series_id']='B';self.assertEqual(self.run_check()['rows'][0]['status'],'SOURCE_IDENTITY_REVIEW')
 def test_alias(self):self.assertEqual(self.run_check([{'c':'USD','label':'Test'}])['rows'][0]['status'],'SHARED_ALIAS')
 def test_duplicate(self):
  self.y['dates'][-1]='2026-06-01';self.y['last_date']='2026-06-01';self.assertEqual(self.run_check()['rows'][0]['status'],'DATE_VALUE_REVIEW')
 def test_future(self):
  self.y['dates'][-1]=self.y['last_date']='2027-01-01';self.assertEqual(self.run_check()['rows'][0]['status'],'DATE_VALUE_REVIEW')
 def test_no_match(self):
  self.y['id']='b';self.assertEqual(self.run_check()['rows'][0]['status'],'NO_ENGINE_MATCH')
 def test_no_update(self):
  self.y=copy.deepcopy(self.ref);self.assertEqual(self.run_check()['rows'][0]['status'],'PRESERVED')
if __name__=='__main__':unittest.main()
