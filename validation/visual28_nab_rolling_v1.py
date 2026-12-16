"""NAB official news monthly survey; recent observations only, never full certification."""
import copy,re
from datetime import date,datetime
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urljoin,urlparse
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_continuity_v1 import need
from validation.visual28_bnz_rolling_v1 import pack,unpack
from validation.visual28_eurostat_direct_bulk_v1 import history,format_period
INDEX="https://www.nab.com.au/news/economy-markets"
SPECS=((31,"NAB_BUSINESS_CONFIDENCE","NAB — fiducia imprese",r"(?:business\s+)?confidence"),(32,"NAB_BUSINESS_CONDITIONS","NAB — condizioni imprese",r"business\s+conditions"),(33,"NAB_FORWARD_ORDERS","NAB — ordini futuri",r"forward\s+orders"))
def approved(u):
    p=urlparse(u);return p.scheme=="https" and p.hostname=="www.nab.com.au" and not p.query and not p.fragment and re.fullmatch(r"/news/economy-markets/nab-monthly-business-survey[^/]*",p.path,re.I)
def discover(b):
    class Parser(HTMLParser):
        def __init__(self):super().__init__();self.urls=[]
        def handle_starttag(self,t,a):
            if t!="a":return
            u=urljoin(INDEX,dict(a).get("href",""))
            if approved(u) and u not in self.urls:self.urls.append(u)
    p=Parser();p.feed(b.decode("utf-8",errors="replace"));need(2<=len(p.urls)<=120,"bounded monthly survey links");return p.urls[:3]
def visible(b):
    class Parser(HTMLParser):
        def __init__(self):super().__init__();self.ignore=0;self.parts=[]
        def handle_starttag(self,t,a):
            if t in ("script","style"):self.ignore+=1
        def handle_endtag(self,t):
            if t in ("script","style"):self.ignore=max(0,self.ignore-1)
        def handle_data(self,d):
            if not self.ignore:self.parts.append(d)
    p=Parser();p.feed(b.decode("utf-8",errors="replace"));return re.sub(r"\s+"," "," ".join(p.parts)).replace("−","-")
def table(r,cutoff):
    need(approved(r["url"]),"official news URL");t=visible(unpack(r))
    m=re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(20\d{2})\b",t)
    need(m,"publication date");pub=datetime.strptime(" ".join(m.groups()),"%d %B %Y").date()
    need(pub<=cutoff and "nab monthly business survey" in t.lower(),"eligible publication "+str(pub)+" cutoff "+str(cutoff)+" title "+str("nab monthly business survey" in t.lower())+" sample "+t[:120])
    ref=date(pub.year-1,12,1) if pub.month==1 else date(pub.year,pub.month-1,1)
    prev=date(ref.year-1,12,1) if ref.month==1 else date(ref.year,ref.month-1,1)
    body=t[m.end():].split("Related Articles")[0];need(re.search(r"\b"+ref.strftime("%B")+r"\b",body,re.I),"survey reference month")
    z={}
    for i,_,_,name in SPECS:
        pattern=r"\b"+name+r"\s+(fell|slid|dropped|declined|eased|edged down|rose|increased|lifted|jumped|edged up)\s+(\d+)\s*(?:pts?|points?)\s*(?:in\s+"+ref.strftime("%B")+r"\s+)?to\s+([+-]?\d+)\s+index points?\b"
        hits=set(re.findall(pattern,body,re.I));need(len(hits)==1,"one precise monthly national change "+name)
        verb,chg,x=next(iter(hits));chg=Decimal(chg);x=Decimal(x)
        delta=chg if verb.lower() in ("rose","increased","lifted","jumped","edged up") else -chg
        need(-100<=x<=100 and -100<=x-delta<=100,"net balance bounds")
        z[i]={ref.strftime("%Y-%m"):x,prev.strftime("%Y-%m"):x-delta}
    return ref.strftime("%Y-%m"),z
def acquire(cutoff):
    try:
        index=pack(INDEX);u=discover(unpack(index))
        with ThreadPoolExecutor(max_workers=3) as pool:docs=list(pool.map(pack,u))
        return {"cutoff":cutoff.isoformat(),"index":index,"docs":docs}
    except Exception as e:return {"error":str(e)[:250]}
def promote(d,current,ev,linked):
    rows=[];report=[]
    try:
        cutoff=date.fromisoformat(ev["cutoff"]);need(ev["index"]["url"]==INDEX,"publisher index")
        expected=discover(unpack(ev["index"]));need([r["url"] for r in ev["docs"]]==expected,"exact discovered links")
        # Index is newest-first; do not silently fall back if its latest article cannot be parsed.
        fresh,older=ev["docs"][:2];latest,new=table(fresh,cutoff);oldperiod,old=table(older,cutoff)
        need(latest>oldperiod,"ordered releases")
        for i in new:
            overlap=set(old[i])&set(new[i]);need(len(overlap)==1 and all(old[i][k]==new[i][k] for k in overlap),"cross-edition exact overlap")
    except Exception as e:return [],{"verified":0,"rolling_verified":0,"added":0,"rows":[{"currency":"AUD","i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250]} for i,*_ in SPECS]}
    for i,code,label,_ in SPECS:
        try:
            s=current["macro"]["AUD"][i];need(d["macro"]["AUD"][i]==s and ("AUD",i) not in linked,"independent scope")
            need((s["label"],s["unit"],s["frequency"],s["source_series_id"])==(label,"Punti indice","monthly",code),"series identity")
            a=history(s,"M");z=new[i];need(latest>=max(a),"freshness")
            common=set(a)&set(z);need(common and all(a[k]==z[k] for k in common),"exact protected overlap")
            tail=sorted(k for k in z if k>max(a));idx=lambda k:int(k[:4])*12+int(k[-2:])
            need(len(tail)<=1 and all(idx(v)==idx(u)+1 for u,v in zip([max(a)]+tail,tail)),"one contiguous append")
            if tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"] += [float(z[k]) for k in tail]
                out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                need(history(out,"M")==a|{k:z[k] for k in tail},"exact roundtrip")
                prev=copy.deepcopy(s.get("staging_update_receipt"))
                rec=prev if isinstance(prev,dict) and prev.get("status")=="NAB_ROLLING_WINDOW" else {"status":"NAB_ROLLING_WINDOW","older_history_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","last_date","last_value")},"prior_receipt":prev}
                rec.setdefault("events",[]).append({"source_url":fresh["url"],"source_sha256":fresh["sha"],"as_of":ev["cutoff"],"added":tail})
                out["staging_update_receipt"]=rec;d["macro"]["AUD"][i]=out
                rows.append({"currency":"AUD","site_index":i,"label":label,"state":"ROLLING_WINDOW_UPDATED","reason":"NAB_ROLLING_WINDOW","added":len(tail),"revised":0})
            report.append({"currency":"AUD","i":i,"status":"ROLLING_WINDOW_ONLY","older_history_certified":False,"overlap":len(common),"added":len(tail),"latest":latest})
        except Exception as e:report.append({"currency":"AUD","i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":0,"rolling_verified":sum(r["status"]=="ROLLING_WINDOW_ONLY" for r in report),"added":sum(r["added"] for r in report),"rows":report}
