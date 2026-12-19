import copy,csv,io,json,unittest
from validation.visual28_fx_credit_review_v1 import *
def example():
    dates=['2026-08','2026-09','2026-10']
    data={'fxResearchInputs':{'schema':'FXQR_ALT_MACRO_V13','status':'BASELINE_FIXTURE_ONLY','asOf':'2026-12-06'}}
    b=data['fxResearchInputs']
    for c,ids,unit in [('EUR',ECB_IDS,'% YoY, SA'),('CAD',CAD_IDS,'CAD millions, SA')]:
        b[c]=[{'source_series_id':i,'unit':unit,'frequency':'monthly','label':i,'dates':dates[:2],'values':[1.,2.],'last_date':dates[1],'last_value':2.,'observation_count':2} for i in ids]
    raw={}
    for key,ident in zip(('eur_hh','eur_nfc'),ECB_IDS):
        f=io.StringIO();w=csv.writer(f);w.writerow(['KEY','FREQ','ADJUSTMENT','UNIT','UNIT_MULT','OBS_CONF','OBS_STATUS','TIME_PERIOD','OBS_VALUE'])
        for d,v in zip(dates,[1,2.1,3]):w.writerow([ident,'M','Y','PCCH','0','F','P' if d==dates[-1] else 'A',d,v])
        raw[key]=f.getvalue().encode()
    m=[];s=[]
    for k,(pid,title,coordinate) in VECTORS.items():
        a={'vectorId':k,'productId':pid,'coordinate':coordinate,'responseStatusCode':0}
        m.append({'status':'SUCCESS','object':{**a,'SeriesTitleEn':'Canada;Seasonally adjusted data;'+title,'scalarFactorCode':6,'frequencyCode':6,'memberUomCode':81,'terminated':0}})
        s.append({'status':'SUCCESS','object':{**a,'vectorDataPoint':[{'refPer':d+'-01','refPerRaw':d+'-01','frequencyCode':6,'scalarFactorCode':6,'symbolCode':0,'statusCode':0,'securityLevelCode':0,'value':v,'releaseTime':'2026-12-18T08:30'} for d,v in zip(dates,[1,2,3])]}})
    raw['cad_data']=json.dumps(s).encode();raw['cad_meta']=json.dumps(m).encode()
    return data,raw
class CreditReviewTests(unittest.TestCase):
    def setUp(self):self.data,self.raw=example()
    def apply(self,review='2026-12-20'):
        return apply(self.data,receipt_from_raw(self.raw,review))
    def test_exact_revisions_preserve_fixture_and_no_full_admission(self):
        old=copy.deepcopy(self.data);r=self.apply()
        self.assertEqual(r['changed'],1);self.assertEqual(sum(x['new'] for x in r['rows']),4)
        self.assertEqual(self.data['fxResearchInputs']['reviewedCredit']['CAD'][1]['values'],[2,4,6])
        self.assertEqual({k:v for k,v in self.data['fxResearchInputs'].items() if k!='reviewedCredit'},old['fxResearchInputs'])
        self.assertEqual(self.apply()['changed'],0)
    def test_next_review_unmodified_vintage(self):
        self.apply();before=copy.deepcopy(self.data['fxResearchInputs']['reviewedCredit'])
        self.assertEqual(self.apply('2026-12-21')['changed'],1)
        p=self.data['fxResearchInputs']['reviewedCredit'];self.assertEqual(p['vintage_sha256'],before['vintage_sha256']);self.assertEqual(p['prior_vintages'],[])
    def test_revised_vintage_append_exact_previous(self):
        self.apply();old=copy.deepcopy(self.data['fxResearchInputs']['reviewedCredit'])
        self.raw['eur_hh']=self.raw['eur_hh'].replace(b',2.1\r\n',b',2.2\r\n')
        self.assertEqual(self.apply('2026-12-21')['changed'],1)
        p=self.data['fxResearchInputs']['reviewedCredit'];self.assertEqual(p['prior_vintages'],[{k:v for k,v in old.items() if k!='prior_vintages'}]);self.assertEqual(p['EUR'][0]['values'][1],2.2)
    def test_digest_tampering(self):
        r=receipt_from_raw(self.raw,'2026-12-20');r['sources']['cad_data']['sha256']='0'*64
        with self.assertRaises(ValueError):apply(self.data,r)
        self.assertNotIn('reviewedCredit',self.data['fxResearchInputs'])
    def test_wrong_vector_metadata(self):
        self.raw['cad_meta']=self.raw['cad_meta'].replace(b'Non-mortgage loans',b'Other loans')
        with self.assertRaises(ValueError):self.apply()
    def test_missing_history(self):
        self.raw['eur_hh']=b'\n'.join(self.raw['eur_hh'].splitlines()[0:1]+self.raw['eur_hh'].splitlines()[2:])
        with self.assertRaises(ValueError):self.apply()
    def test_failed_source_preserves(self):
        self.apply();old=copy.deepcopy(self.data)
        self.assertEqual(apply(self.data,{'status':'UNAVAILABLE'})['changed'],0);self.assertEqual(self.data,old)
    def test_no_future_release(self):
        self.raw['cad_data']=self.raw['cad_data'].replace(b'2026-12-18T08:30',b'2026-12-21T08:30')
        with self.assertRaises(ValueError):self.apply()
    def test_review_rollback(self):
        self.apply()
        with self.assertRaises(ValueError):self.apply('2026-12-19')
if __name__=='__main__':unittest.main()
