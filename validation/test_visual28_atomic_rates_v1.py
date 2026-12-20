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

    def test_exact_fred_receipts(self):
        from validation.visual28_continuity_v1 import REVIEWED_STANDALONE_FRED, reviewed_standalone_fred
        for (c,ident,label),(source,unit,frequency) in REVIEWED_STANDALONE_FRED.items():
            a=dict(engine_series_id=ident,label=label,unit=unit,frequency=frequency)
            r=dict(status="UNPUBLISHED_SHADOW",source_series_id=source,source_units_verified=unit,source_frequency=frequency.capitalize(),first_release_PIT_certified=False,model_estimate_not_market_quote=False,source_csv_sha256="a"*64,source_metadata_sha256="b"*64,overlap_exact=38)
            self.assertTrue(reviewed_standalone_fred(c,a,{"staging_update_receipt":r}))
            for key in ("source_series_id","source_metadata_sha256","source_frequency","overlap_exact"):
                self.assertFalse(reviewed_standalone_fred(c,a,{"staging_update_receipt":{**r,key:"invalid"}}))
            self.assertFalse(reviewed_standalone_fred(c,{**a,"label":"another"},{"staging_update_receipt":r}))
    def test_fred_standalone_no_duplicate_or_revision(self):
        import copy
        from unittest.mock import patch
        from validation.visual28_continuity_v1 import reviewed_rate_update
        x=self.row(["2026-12-03"],[7.21])
        x.update(engine_series_id="US_MORTGAGE30US_history_MORTGAGE30US",label="Mutuo 30Y",frequency="weekly")
        y=copy.deepcopy(x);y.update(dates=["2026-12-03","2026-12-10"],values=[7.21,7.2],last_date="2026-12-10",last_value=7.2,observation_count=2,staging_update_receipt=dict(status="UNPUBLISHED_SHADOW",source_series_id="MORTGAGE30US",source_units_verified="Percent",source_frequency="Weekly",first_release_PIT_certified=False,model_estimate_not_market_quote=False,source_csv_sha256="a"*64,source_metadata_sha256="b"*64,overlap_exact=38))
        a={"macro":{"USD":[x]}};b={"macro":{"USD":[y]}}
        with patch("validation.visual28_continuity_v1.links",return_value=set()):
            result=reviewed_rate_update(b"",a,b,a,"USD",0,set(),[])
            self.assertEqual(result["macro"]["USD"][0],y)
            self.assertEqual(a["macro"]["USD"][0],x)
            self.assertIsNone(reviewed_rate_update(b"",a,b,a,"USD",0,{("USD",0)},[]))
            self.assertIsNone(reviewed_rate_update(b"",{**a,"other":x},b,a,"USD",0,set(),[]))
            y["values"][0]=7.19
            self.assertIsNone(reviewed_rate_update(b"",a,b,a,"USD",0,set(),[]))

    def snb_publisher_fixture(self,c,x,y,r):
        if c!="CHF":return
        from urllib.parse import urlencode
        from validation.visual28_swiss_family_v1 import PUBLIC_MONTHLY
        cube,dims,key,unit=PUBLIC_MONTHLY[x["engine_series_id"]]
        x.update(dates=[f"{2024+i//12:04d}-{i%12+1:02d}-01" for i in range(20)],values=list(range(1,21)),last_date="2025-08-01",last_value=20,observation_count=20)
        y.update(x,dates=x["dates"]+["2025-09-01"],values=x["values"]+[21],last_date="2025-09-01",last_value=21,observation_count=21)
        query=urlencode({"dimSel":",".join(k+"("+v+")" for k,v in dims.items()),"fromDate":"2024-01","toDate":"2025-09"})
        r.update(review_contract="SNB_PUBLIC_MONTHLY_V1",direct_source_checked=True,official_overlap=20,official_unit=unit,source_scale="",conversion="1",added=1,source_url="https://data.snb.ch/api/cube/"+cube+"/data/csv/en?"+query)
        y["staging_update_receipt"]=r

    def test_publisher_exact_receipt(self):
        from validation.visual28_continuity_v1 import REVIEWED_PUBLISHER_CONTRACTS,reviewed_publisher
        self.assertEqual(len(REVIEWED_PUBLISHER_CONTRACTS),8)
        for (c,i,label),(source,unit,freq,pin,hashes) in REVIEWED_PUBLISHER_CONTRACTS.items():
            a=dict(engine_series_id=i,label=label,unit=unit,frequency=freq)
            r=dict(status="UNPUBLISHED_SHADOW",source_series_id=source,first_release_PIT_certified=False,overlap_exact=20,**{k:"a"*64 for k in hashes})
            y={"staging_update_receipt":r}
            self.snb_publisher_fixture(c,a,y,r)
            self.assertTrue(reviewed_publisher(c,a,y))
            for key in ("source_series_id",*hashes,"overlap_exact"):
                self.assertFalse(reviewed_publisher(c,a,{**y,"staging_update_receipt":{**r,key:"wrong"}}))
            if c=="CHF":
                for key in ("review_contract","source_url","official_overlap","added","official_unit"):
                    self.assertFalse(reviewed_publisher(c,a,{**y,"staging_update_receipt":{**r,key:"wrong"}}))
    def test_publishers_atomic_links(self):
        import copy
        from unittest.mock import patch
        from validation.visual28_continuity_v1 import reviewed_rate_update,REVIEWED_PUBLISHER_CONTRACTS
        for (c,ident,label),(source,unit,freq,pin,hashes) in REVIEWED_PUBLISHER_CONTRACTS.items():
            x=self.row(["2026-12-02"],[1]);x.update(engine_series_id=ident,label=label,unit=unit,frequency=freq)
            y=copy.deepcopy(x);y.update(dates=["2026-12-02","2026-12-09"],values=[1,2],last_date="2026-12-09",last_value=2,observation_count=2,staging_update_receipt=dict(status="UNPUBLISHED_SHADOW",source_series_id=source,first_release_PIT_certified=False,overlap_exact=20,**{k:"a"*64 for k in hashes}))
            self.snb_publisher_fixture(c,x,y,y["staging_update_receipt"])
            a={"macro":{c:[x]}};b={"macro":{c:[y]}};linked=set();regs=[]
            if pin:
                sec,k=pin;a[sec]={c:{k:copy.deepcopy(x)}};b[sec]={c:{k:copy.deepcopy(y)}}
                linked={(c,0)};regs=[dict(c=c,label=label,section=sec,k=k,macro_identity={"engine_series_id":ident})]
            with patch("validation.visual28_continuity_v1.links",return_value=linked):
                result=reviewed_rate_update(b"",a,b,a,c,0,linked,regs)
                self.assertEqual(result["macro"][c][0],y)
                if pin:
                    self.assertEqual(result[sec][c][k],y)
                    b[sec][c][k]["values"][0]=99
                    self.assertIsNone(reviewed_rate_update(b"",a,b,a,c,0,linked,regs))
                else:
                    self.assertIsNone(reviewed_rate_update(b"",{**a,"duplicate":x},b,a,c,0,linked,regs))

    def test_direct_family_receipts(self):
        from validation.visual28_continuity_v1 import DIRECT_FAMILY,reviewed_direct_family
        self.assertEqual(len(DIRECT_FAMILY),10)
        for (c,i,label),(source,unit,freq,pin,kind,shift) in DIRECT_FAMILY.items():
            a=dict(engine_series_id=i,label=label,unit=unit,frequency=freq)
            r=dict(status="UNPUBLISHED_SHADOW",first_release_PIT_certified=False,overlap_exact=20,official_overlap=21,upstream_blob="a"*40)
            if kind=="FRED":r.update(direct_source_checked=True,fred_id=source,id=i,currency=c,source_csv_url="https://fred.stlouisfed.org/graph/fredgraph.csv?id="+source,source_csv_sha256="b"*64,engine_receipt_sha256="c"*64,engine_metadata_sha256="d"*64)
            elif kind=="ONS":r.update(direct_source_checked=True,source_series_id=source,id=i,currency=c,period_shift_months=shift,source_json_sha256="b"*64,direct_json_sha256="c"*64)
            else:r.update(source_series_id=source,source="https://www.rba.gov.au/statistics/tables/csv/a1-data.csv",source_unit=unit,source_frequency="W",decimal_resolution="1",source_csv_sha256="b"*64)
            self.assertTrue(reviewed_direct_family(c,a,{"staging_update_receipt":r}))
            self.assertFalse(reviewed_direct_family(c,a,{"staging_update_receipt":{**r,"official_overlap":0}}))
            key="fred_id" if kind=="FRED" else "source_series_id"
            self.assertFalse(reviewed_direct_family(c,a,{"staging_update_receipt":{**r,key:"wrong"}}))
            self.assertFalse(reviewed_direct_family(c,{**a,"label":"unknown"},{"staging_update_receipt":r}))
            if kind=="ONS":self.assertFalse(reviewed_direct_family(c,a,{"staging_update_receipt":{**r,"period_shift_months":shift+1}}))
