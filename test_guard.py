import unittest, copy, datetime as dt, json, pathlib, tempfile
from unittest.mock import patch
import sync_guard as s
ROOT=pathlib.Path(__file__).parent
H=(ROOT/'baseline.html').read_text(); A,RAW,POST,D=s.load_snapshot(H); TODAY=dt.date(2026,12,2)
FEED=copy.deepcopy(D['rates']); RECEIPT={'test_only':True}
class Test(unittest.TestCase):
 def test_no_change(self):
  new,a=s.build(H,FEED,TODAY,RECEIPT);self.assertEqual(new,H);self.assertEqual(sum(r['status']=='PRESERVED' for r in a),4)
 def test_older(self):
  f=copy.deepcopy(FEED)
  for k in ('history2','history10'):
   x=f['USD'][k];x['dates'].pop();x['values'].pop();x.update(last_date=x['dates'][-1],last_value=x['values'][-1])
  f['USD']['date']=f['USD']['history2']['last_date'];new,a=s.build(H,f,TODAY,RECEIPT);self.assertEqual(new,H);self.assertEqual(a[0]['status'],'PRESERVED')
 def appended(self):
  f=copy.deepcopy(FEED);r=f['USD'];r['date']='2026-12-01'
  for k,v in [('history2',4.8),('history10',4.95)]:
   x=r[k];x['dates'].append(r['date']);x['values'].append(v);x.update(last_date=r['date'],last_value=v)
  return f
 def test_append_and_alias_and_idempotence(self):
  f=self.appended();new,a=s.build(H,f,TODAY,RECEIPT);self.assertEqual(a[0]['status'],'CANDIDATE_UPDATED');self.assertEqual(a[0]['added'],2)
  _,_,post,d=s.load_snapshot(new);self.assertEqual(post,POST)
  for k,l in [('history2','Treasury 2Y'),('history10','Treasury 10Y')]:
   old=D['rates']['USD'][k];newseries=d['rates']['USD'][k];self.assertEqual(newseries['dates'][:-1],old['dates']);self.assertEqual(newseries['values'][:-1],old['values']);alias=next(x for x in d['macro']['USD'] if x['label']==l);self.assertEqual(alias['last_date'],'2026-12-01')
  self.assertEqual(s.build(new,f,TODAY,RECEIPT)[0],new)
  self.assertEqual(d['rates']['USD']['2Y'],4.8)
 def test_conflict(self):
  f=self.appended();f['USD']['history2']['values'][-2]+=.1;new,a=s.build(H,f,TODAY,RECEIPT);self.assertEqual(new,H);self.assertEqual(a[0]['status'],'QUARANTINED')
 def test_future(self):
  f=self.appended();new,a=s.build(H,f,dt.date(2026,11,30),RECEIPT);self.assertEqual(new,H);self.assertEqual(a[0]['status'],'QUARANTINED')
 def test_mismatch(self):
  f=self.appended();f['USD']['history2']['label']='other';new,a=s.build(H,f,TODAY,RECEIPT);self.assertEqual(new,H);self.assertEqual(a[0]['status'],'QUARANTINED')
 def test_partial(self):
  f=self.appended();f['USD']['history10']=copy.deepcopy(FEED['USD']['history10']);new,a=s.build(H,f,TODAY,RECEIPT);self.assertEqual(new,H);self.assertEqual(a[0]['status'],'QUARANTINED')
 def test_missing(self):
  f=copy.deepcopy(FEED);del f['USD'];new,a=s.build(H,f,TODAY,RECEIPT);self.assertEqual(new,H);self.assertEqual(a[0]['status'],'QUARANTINED')
 def test_bad_values(self):
  f=self.appended();f['USD']['history2']['values'][-1]=float('nan');new,a=s.build(H,f,TODAY,RECEIPT);self.assertEqual(new,H);self.assertEqual(a[0]['status'],'QUARANTINED')
 def test_hash_rejection(self):
  commit='a'*40;manifest={'schema':'GMFQ_LIVE_DATA_MANIFEST_V2','status':'PASS','failures':[],'sections':[{'key':'NATIVE_RATES_DATA','direct_update_allowed':True,'file':'NATIVE_RATES_DATA.json','bytes':2,'sha256':'bad'}]}
  with patch.object(s,'get',side_effect=[json.dumps({'sha':commit}).encode(),json.dumps(manifest).encode(),b'{}']):
   with self.assertRaisesRegex(ValueError,'checksum mismatch'):s.fetch()
 def test_atomic(self):
  with tempfile.TemporaryDirectory() as t:
   p=pathlib.Path(t)/'output';s.atomic(p,b'old');s.atomic(p,b'new');self.assertEqual(p.read_bytes(),b'new')
if __name__=='__main__':unittest.main(verbosity=2)
