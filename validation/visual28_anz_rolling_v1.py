"""ANZ Business Outlook recent-release connector; older archive not certified."""
import copy,io,re
from datetime import date
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urljoin,urlparse
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_continuity_v1 import need
from validation.visual28_bnz_rolling_v1 import pack,unpack
from validation.visual28_eurostat_direct_bulk_v1 import history,format_period
INDEX="https://www.anz.co.nz/about-us/economic-markets-research/business-outlook/"
SPECS=((42,"ANZ_NZ_BUSINESS_CONFIDENCE","ANZ — fiducia imprese","Business Confidence"),(43,"ANZ_NZ_OWN_ACTIVITY_OUTLOOK","ANZ — attività propria attesa","Own Activity Outlook"))
def month(u):
    p=urlparse(u)
    m=re.fullmatch(r"/content/dam/anzconz/documents/economics-and-market-research/(\d{4})/ANZ-BusinessOutlook-(\d{8})(?:-1)?\.pdf",p.path)
    need(p.scheme=="https" and p.hostname=="www.anz.co.nz" and not p.query and not p.fragment and m and m[1]==m[2][:4],"official dated final release URL")
    return date(int(m[2][:4]),int(m[2][4:6]),int(m[2][6:8]))
def discover(b,cutoff):
    class Parser(HTMLParser):
        def __init__(self):super().__init__();self.urls=set()
        def handle_starttag(self,t,a):
            if t!="a":return
            u=urljoin(INDEX,dict(a).get("href",""))
            try:
                if month(u)<=cutoff:self.urls.add(u)
            except Exception:pass
    p=Parser();p.feed(b.decode("utf-8",errors="replace"))
    u=sorted(p.urls,key=month)
    need(2<=len(u)<=100,"bounded dated archive")
    need(month(u[-1])!=month(u[-2]),"unique final release")
    return u[-2:]
def acquire(cutoff):
    try:
        index=pack(INDEX);u=discover(unpack(index),cutoff)
        with ThreadPoolExecutor(max_workers=2) as pool:docs=list(pool.map(pack,u))
        return {"cutoff":cutoff.isoformat(),"index":index,"docs":docs}
    except Exception as e:return {"error":str(e)[:250]}
def table(r):
    from pypdf import PdfReader
    published=month(r["url"]);b=unpack(r);need(b.startswith(b"%PDF-"),"PDF format")
    t=PdfReader(io.BytesIO(b)).pages[0].extract_text(extraction_mode="layout") or ""
    need("ANZ New Zealand Business Outlook" in t and "Table 1" in t and "Results versus last month" in t,"official table scope")
    need(re.search(r"\b"+str(published.day)+r"\s+"+published.strftime("%B")+r"\s+"+str(published.year)+r"\b",t),"release date")
    prev=date(published.year-1,12,1) if published.month==1 else date(published.year,published.month-1,1)
    need(re.search(r"\b"+published.strftime("%b")+r"\s+"+prev.strftime("%b")+r"\s+Comment\b",t),"current and prior month columns")
    results={}
    for i,_,_,name in SPECS:
        rows=re.findall(r"(?m)^\s*"+re.escape(name)+r"\s+([+-]?\d+(?:\.\d+)?)\s+([+-]?\d+(?:\.\d+)?)(?:\s|$)",t)
        need(len(rows)==1,"one nationwide row "+name)
        a,b=map(Decimal,rows[0]);need(-100<=a<=100 and -100<=b<=100,"net balance bounds")
        results[i]={published.strftime("%Y-%m"):a,prev.strftime("%Y-%m"):b}
    return results
def promote(d,current,ev,linked):
    rows=[];report=[]
    try:
        cutoff=date.fromisoformat(ev["cutoff"]);need(ev["index"]["url"]==INDEX,"publisher index")
        expected=discover(unpack(ev["index"]),cutoff)
        need([r["url"] for r in ev["docs"]]==expected,"exact latest two editions")
        older,fresh=ev["docs"];old=table(older);new=table(fresh)
        for i in new:
            overlap=set(old[i])&set(new[i]);need(len(overlap)==1 and all(old[i][k]==new[i][k] for k in overlap),"cross-edition exact overlap")
    except Exception as e:
        return [],{"verified":0,"rolling_verified":0,"added":0,"rows":[{"currency":"NZD","i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250]} for i,*_ in SPECS]}
    for i,code,label,_ in SPECS:
        try:
            s=current["macro"]["NZD"][i];need(d["macro"]["NZD"][i]==s and ("NZD",i) not in linked,"independent scope")
            need((s["label"],s["unit"],s["frequency"],s["source_series_id"])==(label,"Saldo netto (%)","monthly",code),"series identity")
            a=history(s,"M");z=new[i];latest=max(z);need(latest>=max(a),"freshness")
            common=set(a)&set(z);need(common and all(a[k]==z[k] for k in common),"exact protected overlap")
            tail=sorted(k for k in z if k>max(a));idx=lambda k:int(k[:4])*12+int(k[-2:])
            need(len(tail)<=1 and all(idx(v)==idx(u)+1 for u,v in zip([max(a)]+tail,tail)),"one contiguous append")
            if tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"] += [float(z[k]) for k in tail]
                out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                need(history(out,"M")==a|{k:z[k] for k in tail},"exact roundtrip")
                prev=copy.deepcopy(s.get("staging_update_receipt"))
                rec=prev if isinstance(prev,dict) and prev.get("status")=="ANZ_ROLLING_WINDOW" else {"status":"ANZ_ROLLING_WINDOW","older_history_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","last_date","last_value")},"prior_receipt":prev}
                rec.setdefault("events",[]).append({"source_url":fresh["url"],"source_sha256":fresh["sha"],"as_of":ev["cutoff"],"added":tail})
                out["staging_update_receipt"]=rec;d["macro"]["NZD"][i]=out
                rows.append({"currency":"NZD","site_index":i,"label":label,"state":"ROLLING_WINDOW_UPDATED","reason":"ANZ_ROLLING_WINDOW","added":len(tail),"revised":0})
            report.append({"currency":"NZD","i":i,"status":"ROLLING_WINDOW_ONLY","older_history_certified":False,"overlap":len(common),"added":len(tail),"latest":latest})
        except Exception as e:report.append({"currency":"NZD","i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":0,"rolling_verified":sum(r["status"]=="ROLLING_WINDOW_ONLY" for r in report),"added":sum(r["added"] for r in report),"rows":report}
