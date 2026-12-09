"""ASX EOD receipts for the previously reviewed fixed AUD IB/NZD BB contracts.
No automatic roll, constant maturity claim, or meeting probabilities.
Original pricingHistory arrays and earlier observations are preserved.
"""
import argparse,copy,hashlib,json,re,urllib.request,urllib.parse
from datetime import date,datetime,timedelta
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo
from tools.cot_g8_append import read_const
H=("3m","6m","12m")
MAP={"AUD":("IB","SFT",{"3m":"Dec 2026","6m":"Mar 2027","12m":"Sep 2027"}),"NZD":("BB","ZFT",{"3m":"Mar 2027","6m":"Jun 2027","12m":"Dec 2027"})}
START=date(2026,11,27)
END=date(2026,12,31)
MAX=500000
HOST="www.asx.com.au"
def need(ok,msg):
    if not ok:raise ValueError(msg)
def strip_history(raw):
    s=raw.decode()
    h,i,j=read_const(s,"pricingHistory")
    need(set(h)=={"USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD"},"pricing history inventory")
    return (s[:i]+s[j:]).encode()
def source_url(c,day):
    return f"https://{HOST}/data/futures/reports/EODWebMarketSummary{day:%y%m%d}{MAP[c][1]}.htm"
class Table(HTMLParser):
    def __init__(self):
        super().__init__();self.rows=[];self.row=None;self.cell=None
    def handle_starttag(self,t,a):
        if t=="tr":self.row=[]
        if t=="td" and self.row is not None:self.cell=[]
    def handle_data(self,d):
        if self.cell is not None:self.cell.append(d)
    def handle_endtag(self,t):
        if t=="td" and self.cell is not None:self.row.append("".join(self.cell).strip());self.cell=None
        if t=="tr" and self.row is not None:self.rows.append(self.row);self.row=None
def parse(c,day,raw):
    need(day.strftime("%d/%m/%y") in raw,"wrong ASX report date")
    t=Table();t.feed(raw);contract=None;rows={}
    product,_,mapping=MAP[c]
    for x in t.rows:
        if len(x)==1 and re.match(r"^[A-Z]{2} - ",x[0]):contract=x[0].split(" - ",1)[0]
        if contract==product and len(x)==10 and x[0] in mapping.values():
            need(x[0] not in rows,"duplicate named contract")
            p=Decimal(x[5].replace(",",""))
            need(p.is_finite() and 0<p<110,"invalid settlement")
            rows[x[0]]=p
    need(set(rows)==set(mapping.values()),"missing named contract")
    return rows
def dates_between(a,b):
    return [a+timedelta(days=i) for i in range((b-a).days+1) if (a+timedelta(days=i)).weekday()<5]
def quote_date(x):return date.fromisoformat(x)
def apply(raw,receipt):
    no={"status":"NOT_REQUESTED","added":0,"currencies":{}}
    if not receipt:return raw,no
    from validation.visual28_continuity_v1 import PAT,read
    d=read(raw);before=copy.deepcopy(d);s=raw.decode();hist,_,_=read_const(s,"pricingHistory");orig=copy.deepcopy(hist)
    report={"status":"NO_ADMITTED_OBSERVATIONS","added":0,"currencies":{}}
    if receipt.get("schema")!="ASX_NAMED_V1":return raw,{**no,"status":"REVIEW_REQUIRED"}
    for c in MAP:
        audit={"status":"REVIEW_REQUIRED","added":0}
        try:
            q=d["ois"]["currencies"][c];_,_,mapping=MAP[c]
            need(q["kind"]==("FUTURES" if c=="AUD" else "PROXY FUTURES") and q.get("official_ois") is False and q.get("eligible_for_fx_engine") is False and q["contract_mapping"]==mapping,"instrument or contract changed")
            need(d["ois"]["ui_only"] is True and d["ois"]["eligible_for_fx_engine"] is False,"pricing policy")
            last=quote_date(q["as_of"]);end=quote_date(receipt["as_of"])
            need(START<=last<=end<=END,"named segment expired; explicit roll review")
            records=receipt["currencies"][c]
            src={}
            for rec in records:
                dt=quote_date(rec["date"])
                need(START<=dt<=end and dt.weekday()<5 and dt not in src,"source period")
                if rec.get("status")!="RECEIVED":continue
                txt=rec["text"];body=txt.encode()
                need(rec["url"]==source_url(c,dt) and 0<len(body)<=MAX and hashlib.sha256(body).hexdigest()==rec["sha256"],"ASX receipt")
                src[dt]=parse(c,dt,txt)
            audit.update(anchor_date=str(last),received_dates=[str(t) for t in sorted(src)],unavailable=[{"date":rec["date"],"reason":rec.get("reason","unknown")} for rec in records if rec.get("status")!="RECEIVED"])
            need(last in src,"no current settlement overlap")
            histories=copy.deepcopy(hist[c]);common=None
            for h in H:
                hs=histories[h];ds=[quote_date(x[0]) for x in hs]
                need(ds==sorted(set(ds)) and ds[-1]==last and len(hs)>=6,"history chronology")
                z=q["horizons"][h];k=mapping[h]
                need(hs[-1][2]==k and hs[-1][1]==z["rate"] and z["contract"]==k and z["as_of"]==str(last),"pricing summary")
                matched={quote_date(x[0]) for x in hs if x[2]==k and quote_date(x[0])>=START and quote_date(x[0]) in src}
                need(len(matched)>=6 and all(Decimal(str(x[1]))==100-src[quote_date(x[0])][k] for x in hs if quote_date(x[0]) in matched),"same-contract history mismatch")
                common=matched if common is None else common&matched
            need(len(common)>=6,"insufficient common overlap")
            tail=sorted(t for t in src if t>last)
            if not tail:
                report["currencies"][c]={"status":"NO_NEW_PERIOD","added":0,"last_date":str(last),"matched_days":len(common)}
                continue
            need(tail==dates_between(last+timedelta(days=1),tail[-1]),"missing intermediate session; holiday/roll review")
            new=copy.deepcopy(q);asof=tail[-1]
            for h in H:
                hs=histories[h];k=mapping[h]
                hs.extend([[str(t),float(100-src[t][k]),k] for t in tail])
                need(hs[:len(orig[c][h])]==orig[c][h],"historical prefix")
                recent=hs[-6:];need(all(x[2]==k for x in recent),"weekly roll")
                rate=Decimal(str(recent[-1][1]))
                new["horizons"][h].update(rate=float(rate),as_of=str(asof),settlement_price=float(100-rate),daily_reference=recent[-2][0],weekly_reference=recent[0][0],change_1d_bp=float((rate-Decimal(str(recent[-2][1])))*100),change_1w_bp=float((rate-Decimal(str(recent[0][1])))*100))
            new.update(as_of=str(asof),source_receipt={**q["source_receipt"],"last_named_replay":{"matched_days":len(common),"new_sessions":len(tail),"sources":[{"date":x["date"],"url":x["url"],"sha256":x["sha256"]} for x in records if x.get("status")=="RECEIVED"],"no_roll":True,"fixed_contract_not_constant_maturity":True}})
            d["ois"]["currencies"][c]=new;hist[c]=histories
            report["currencies"][c]={"status":"APPENDED","added":3*len(tail),"last_date":str(asof),"matched_days":len(common),"contracts":mapping,"official_ois":False}
        except (ValueError,TypeError,KeyError,IndexError,ArithmeticError) as e:
            audit["reason"]=str(e)[:200];report["currencies"][c]=audit
    report["added"]=sum(x["added"] for x in report["currencies"].values())
    if not report["added"]:return raw,report
    need(all(d[k]==v for k,v in before.items() if k!="ois"),"nonpricing data changed")
    need(all(hist[c]==orig[c] for c in orig if c not in MAP),"unrelated price history changed")
    m=PAT.search(raw);payload=json.dumps(d,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
    out=(raw[:m.start(1)]+payload+raw[m.end(1):]).decode()
    _,i,j=read_const(out,"pricingHistory");out=(out[:i]+json.dumps(hist,separators=(",",":"),allow_nan=False)+out[j:]).encode()
    need(strip_history(PAT.sub(b"",out))==strip_history(PAT.sub(b"",raw)) and read(out)==d,"pricing archive roundtrip")
    report["status"]="APPENDED"
    return out,report
def acquire(raw):
    from validation.visual28_continuity_v1 import read
    d=read(raw);end=datetime.now(ZoneInfo("Europe/Rome")).date()
    jobs=[]
    if end<=END:
        for c in MAP:
            last=quote_date(d["ois"]["currencies"][c]["as_of"])
            if START<=last<=end:
                jobs.extend((c,t) for t in dates_between(max(START,last-timedelta(days=12)),end))
    def get(job):
        c,t=job;u=source_url(c,t)
        try:
            req=urllib.request.Request(u,headers={"User-Agent":"FXQuantResearch acquisition pilot/2.0"})
            with urllib.request.urlopen(req,timeout=12) as f:
                need(f.status==200 and urllib.parse.urlsplit(f.url).scheme=="https" and urllib.parse.urlsplit(f.url).hostname==HOST,"ASX response identity")
                raw=f.read(MAX+1)
            need(0<len(raw)<=MAX,"ASX response size")
            # Historical ASX reports can contain legacy Western European characters.
            # Keep decoding strict and verify the named contracts and report date.
            try:txt=raw.decode("utf-8-sig")
            except UnicodeDecodeError:txt=raw.decode("cp1252")
            parse(c,t,txt)
            return c,{"date":str(t),"status":"RECEIVED","url":u,"text":txt,"sha256":hashlib.sha256(txt.encode()).hexdigest()}
        except (OSError,ValueError,UnicodeError,ArithmeticError) as e:return c,{"date":str(t),"status":"UNAVAILABLE","reason":str(e)[:200],"url":u}
    out={c:[] for c in MAP}
    with ThreadPoolExecutor(max_workers=5) as ex:
        for c,r in ex.map(get,jobs):out[c].append(r)
    return {"schema":"ASX_NAMED_V1","as_of":str(end),"currencies":out}
def main():
    p=argparse.ArgumentParser();p.add_argument("--current",type=Path,required=True);p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    raw=a.current.read_bytes();r=acquire(raw);_,report=apply(raw,r)
    assembly=json.loads(a.receipt.read_text());assembly["asx_pricing_v1"]=r
    payload=json.dumps(assembly,ensure_ascii=False,indent=2)
    if len(payload.encode())>7500000:
        assembly.pop("asx_pricing_v1");payload=json.dumps(assembly,ensure_ascii=False,indent=2)
        report={"status":"REVIEW_REQUIRED","added":0,"reason":"receipt capacity guard"}
    print("ASX_PRICING_ACQUISITION "+json.dumps(report,ensure_ascii=False))
    a.receipt.write_text(payload)
if __name__=="__main__":main()
