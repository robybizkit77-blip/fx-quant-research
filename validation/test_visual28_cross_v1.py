import unittest,hashlib
from datetime import date,timedelta
from validation.visual28_cross_v1 import apply,SOURCES
class TestCross(unittest.TestCase):
    def fixture(self):
        ds=[(date(2026,10,1)+timedelta(days=i)).isoformat() for i in range(60)]
        history=[[t,float(100+i)] for i,t in enumerate(ds)]
        d={"cross":{k:{"date":ds[-1],"value":history[-1][1],"history":[row[:] for row in history],"max_source_age_days":7} for k in SOURCES}}
        records={k:{"status":"UNAVAILABLE"} for k in SOURCES}
        end=(date.fromisoformat(ds[-1])+timedelta(days=1)).isoformat()
        raw="observation_date,SP500\n"+"".join(f"{t},{v}\n" for t,v in history)+f"{end},160\n"
        records["SP500"]={"status":"RECEIVED","url":SOURCES["SP500"],"text":raw,"sha256":hashlib.sha256(raw.encode()).hexdigest()}
        return d,{"schema":"FXQ_CROSS_REPLAY_V1","as_of":end,"acquired_at":end,"sources":records}
    def test_append(self):
        d,r=self.fixture();old=d["cross"]["SP500"]["history"][:]
        self.assertEqual(apply(d,r)["added"],1)
        self.assertEqual(d["cross"]["SP500"]["history"][:-1],old)
    def test_revision(self):
        d,r=self.fixture();q=r["sources"]["SP500"];q["text"]=q["text"].replace(",100.0\n",",101.0\n");q["sha256"]=hashlib.sha256(q["text"].encode()).hexdigest()
        self.assertEqual(apply(d,r)["added"],0)
    def test_digest(self):
        d,r=self.fixture();r["sources"]["SP500"]["sha256"]="0"*64
        self.assertEqual(apply(d,r)["added"],0)

    def test_vix_fallback(self):
        from validation.visual28_cross_v1 import VIX_FALLBACK
        d,r=self.fixture()
        r["sources"]["SP500"]={"status":"UNAVAILABLE"}
        old=d["cross"]["VIX"]["history"][:]
        raw="observation_date,VIXCLS\n"+"".join(f"{day},{v}\n" for day,v in old)+f"{r['as_of']},160\n"
        r["sources"]["VIX"]={"status":"RECEIVED","url":VIX_FALLBACK,"text":raw,"sha256":hashlib.sha256(raw.encode()).hexdigest()}
        self.assertEqual(apply(d,r)["added"],1)
        self.assertEqual(d["cross"]["VIX"]["history"][:-1],old)
        self.assertEqual(d["cross"]["VIX"]["source_receipt"]["source"],VIX_FALLBACK)

    def test_current_cboe_endpoint(self):
        from validation.visual28_cross_v1 import VIX_PRIMARY
        from tools.cross_asset_append import OTHER
        for url in (VIX_PRIMARY,OTHER["VIX"]):
            d,r=self.fixture()
            r["sources"]["SP500"]={"status":"UNAVAILABLE"}
            old=d["cross"]["VIX"]["history"][:]
            from datetime import date
            raw="DATE,OPEN,HIGH,LOW,CLOSE\n"+"".join(f"{date.fromisoformat(day):%m/%d/%Y},0,0,0,{v}\n" for day,v in old)+f"{date.fromisoformat(r['as_of']):%m/%d/%Y},0,0,0,160\n"
            r["sources"]["VIX"]={"status":"RECEIVED","url":url,"text":raw,"sha256":hashlib.sha256(raw.encode()).hexdigest()}
            self.assertEqual(apply(d,r)["added"],1)
            self.assertEqual(d["cross"]["VIX"]["history"][:-1],old)
            self.assertEqual(d["cross"]["VIX"]["source_receipt"]["source"],url)
    def reconciliation_fixture(self):
        from validation.visual28_cross_v1 import VIX_PRIMARY,VIX_RECONCILIATION
        d,r=self.fixture()
        r["sources"]["SP500"]={"status":"UNAVAILABLE"}
        ds=[(date(2026,10,1)+timedelta(days=i)).isoformat() for i in range(65)]
        old=[[day,VIX_RECONCILIATION.get(day,(100.0,100.0))[0]] for day in ds]
        d["cross"]["VIX"].update(history=old,date=ds[-1],value=old[-1][1])
        r["as_of"]="2026-12-07";r["acquired_at"]=r["as_of"]
        raw="DATE,OPEN,HIGH,LOW,CLOSE\n"+"".join(f"{date.fromisoformat(day):%m/%d/%Y},0,0,0,{VIX_RECONCILIATION.get(day,(v,v))[1]}\n" for day,v in old)
        r["sources"]["VIX"]={"status":"RECEIVED","url":VIX_PRIMARY,"text":raw,"sha256":hashlib.sha256(raw.encode()).hexdigest()}
        return d,r
    def test_reviewed_vix_correction_without_new_period(self):
        from validation.visual28_cross_v1 import VIX_RECONCILIATION
        d,r=self.reconciliation_fixture()
        report=apply(d,r)
        self.assertEqual(report["revised"],4)
        self.assertEqual(report["added"],0)
        self.assertEqual(report["status"],"RECONCILED")
        self.assertEqual({x["date"]:x["archive"] for x in d["cross"]["VIX"]["reviewed_closing_reconciliation"]["previous_values"]},{k:v[0] for k,v in VIX_RECONCILIATION.items()})
        self.assertEqual(apply(d,r).get("revised",0),0)
    def test_unreviewed_vix_correction_blocked(self):
        d,r=self.reconciliation_fixture()
        q=r["sources"]["VIX"];q["text"]=q["text"].replace(",23.76\n",",23.77\n");q["sha256"]=hashlib.sha256(q["text"].encode()).hexdigest()
        before=[x[:] for x in d["cross"]["VIX"]["history"]]
        self.assertEqual(apply(d,r).get("revised",0),0)
        self.assertEqual(d["cross"]["VIX"]["history"],before)
    def test_revision_diagnostics(self):
        d,r=self.fixture();q=r["sources"]["SP500"];q["text"]=q["text"].replace(",100.0\n",",101.0\n");q["sha256"]=hashlib.sha256(q["text"].encode()).hexdigest()
        report=apply(d,r)
        row=next(x for x in report["series"] if x["key"]=="SP500")
        self.assertEqual(row["conflict_count"],1)
        self.assertEqual(row["max_absolute_difference"],1.0)
        self.assertEqual(row["added"],0)
