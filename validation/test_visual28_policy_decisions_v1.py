import copy,json,unittest
from validation.visual28_policy_decisions_v1 import apply,RECEIPT
class PolicyTests(unittest.TestCase):
 def setUp(self):
    self.receipt=json.loads(RECEIPT.read_text())
    self.data={'macro':{'USD':[{'dates':['2026-10-01'],'values':[1]}]},'rates':{'USD':{'date':'2026-12-04'}},'banks':{c:{**r['previous'],'market_pricing':{'as_of':'2026-11-27'},'context':'prior context'} for c,r in self.receipt['decisions'].items()}}
 def test_reviewed_five_and_preserve(self):
    old=copy.deepcopy(self.data)
    self.assertEqual(apply(self.data,self.receipt)['added'],5)
    for c,r in self.receipt['decisions'].items():
      self.assertEqual(self.data['banks'][c]['rate'],r['update']['rate'])
      self.assertEqual(self.data['banks'][c]['policy_decision_history'][0]['context'],'prior context')
      self.assertEqual(self.data['banks'][c]['market_pricing'],old['banks'][c]['market_pricing'])
    self.assertEqual(self.data['macro'],old['macro']);self.assertEqual(self.data['rates'],old['rates'])
    saved=copy.deepcopy(self.data);self.assertEqual(apply(self.data,self.receipt)['added'],0);self.assertEqual(saved,self.data)
 def test_bad_rate(self):
    self.receipt['decisions']['USD']['update']['rate']=19
    with self.assertRaises(ValueError):apply(self.data,self.receipt)
 def test_wrong_previous(self):
    self.data['banks']['USD']['rate']=1
    with self.assertRaises(ValueError):apply(self.data,self.receipt)
 def test_unofficial_source(self):
    self.receipt['decisions']['USD']['update']['policy_decision_source']='https://example.com'
    with self.assertRaises(ValueError):apply(self.data,self.receipt)
 def test_future_date(self):
    self.receipt['reviewed_as_of']='2026-12-01'
    with self.assertRaises(ValueError):apply(self.data,self.receipt)
 def test_conflicting_same_date(self):
    apply(self.data,self.receipt);self.data['banks']['USD']['rate']=3
    with self.assertRaises(ValueError):apply(self.data,self.receipt)
 def test_no_receipt(self):
    old=copy.deepcopy(self.data);self.assertEqual(apply(self.data,None)['added'],0);self.assertEqual(self.data,old)
if __name__=='__main__':unittest.main()
