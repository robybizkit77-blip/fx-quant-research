"""BNZ/BusinessNZ PSI and GDP-weighted PCI rolling releases.
Partial archive validation, never claim full historical certification."""
import base64,copy,io,re
from datetime import date,datetime
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urljoin,urlparse
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,format_period
INDEX="https://www.bnz.co.nz/institutional-banking/research/publications/economy-watch"
SPECS=[
(46,"BNZ_PSI_SA","BNZ — PSI servizi",3,"BNZ – BusinessNZ PSI"),
(47,"BNZ_PSI_ORDERS_SA","BNZ — PSI nuovi ordini",3,"New Orders/Business"),
(48,"BNZ_PCI_GDP_SA","BNZ — PCI composito ponderato PIL",5,"GDP-Weighted Index")]
NOV="4d54553e2d5fb480b5dd495a19bf508917414756336e3b7fd4706723752858a6"
OCT="22828cb615f2c39aa8a7688879b7d313247e8c4ccdfe092d80b24a59e583b280"
def pack(u):
    b,h=get(u);need(0<len(b)<=8000000 and sha(b)==h,"source digest")
    return {"url":u,"sha":h,"b64":base64.b64encode(b).decode()}
def unpack(r):
    b=base64.b64decode(r["b64"],validate=True);need(0<len(b)<=8000000 and sha(b)==r["sha"],"receipt digest");return b
def discover(b):
    class P(HTMLParser):
        def __init__(self):super().__init__();self.urls=set()
        def handle_starttag(self,t,a):
            if t!="a":return
            u=urljoin(INDEX,dict(a).get("href",""));p=urlparse(u)
            if p.scheme=="https" and p.hostname=="www.bnz.co.nz" and re.fullmatch(r"/assets/markets/research/[^/]*BNZ-BusinessNZ-PSI[^/]*\.pdf",p.path,re.I):self.urls.add(u)
    p=P();p.feed(b.decode("utf-8",errors="replace"));need(0<len(p.urls)<=12,"bounded PSI link discovery");return sorted(p.urls)
def acquire(cutoff):
    try:
        index=pack(INDEX);urls=discover(unpack(index))
        def fetch(u):
            try:return pack(u)
            except Exception as e:return {"url":u,"error":str(e)[:200]}
        with ThreadPoolExecutor(max_workers=4) as pool:docs=list(pool.map(fetch,urls))
        return {"cutoff":cutoff.isoformat(),"index":index,"docs":docs}
    except Exception as e:return {"error":str(e)[:250]}
def table(r,p,cutoff):
    from pypdf import PdfReader
    b=unpack(r);need(b.startswith(b"%PDF-"),"PDF format");w=PdfReader(io.BytesIO(b))
    i,code,label,page,name=p
    t=w.pages[page-1].extract_text(extraction_mode="layout") or ""
    need("The results are seasonally adjusted." in t and ("PSI Time Series Table" if page==3 else "PCI Time Series") in t,"official table scope")
    h=[l for l in t.splitlines() if l.strip().startswith("National Indicies")]
    need(len(h)==1,"one header")
    dates=[datetime.strptime(x,"%b %Y").strftime("%Y-%m") for x in re.findall(r"[A-Z][a-z]{2}\s+\d{4}",h[0])]
    q=[l.strip() for l in t.splitlines() if re.fullmatch(re.escape(name)+r"\s+(?:\d+\.\d\s+){5}\d+\.\d",l.strip())]
    need(len(q)==1 and len(dates)==6 and len(set(dates))==6 and dates==sorted(dates) and dates[-1]<cutoff.strftime("%Y-%m"),"table periods")
    n=[Decimal(x) for x in q[0][len(name):].split()];need(all(0<=x<=100 for x in n),"index bounds")
    return dict(zip(dates,n))
def promote(d,current,ev,linked):
    rows=[];reports=[]
    for p in SPECS:
        i,code,label,_,_=p
        try:
            cutoff=date.fromisoformat(ev["cutoff"]);need(ev["index"]["url"]==INDEX,"publisher index")
            urls=discover(unpack(ev["index"]));s=current["macro"]["NZD"][i];need(d["macro"]["NZD"][i]==s and ("NZD",i) not in linked,"independent scope")
            need((s["label"],s["unit"],s["frequency"],s["source_series_id"])==(label,"Punti indice","monthly",code),"site identity")
            a=history(s,"M");docs=[]
            for r in ev["docs"]:
                need(r["url"] in urls,"publisher link")
                try:z=table(r,p,cutoff);docs.append((max(z),z,r))
                except Exception:continue
            need(docs,"no valid release")
            docs.sort(key=lambda v:v[0]);latest,z,r=docs[-1];need(sum(x[0]==latest for x in docs)==1,"unique latest edition")
            prev=s.get("staging_update_receipt") or {}
            overlap=set(a)&set(z);need(len(overlap)>=5 and latest>=max(a),"recent coverage")
            delta={k:z[k] for k in overlap if a[k]!=z[k]};tail=sorted(k for k in z if k>max(a))
            ordm=lambda k:int(k[:4])*12+int(k[-2:])
            need(all(ordm(v)==ordm(u)+1 for u,v in zip([max(a)]+tail,tail)),"gap")
            if prev.get("status")!="BNZ_ROLLING_WINDOW":
                need(r["sha"]==NOV and max(a)=="2026-10" and len(a)==94 and tail==["2026-11"],"initial reviewed edition")
                old=[x for _,x,t in docs if t["sha"]==OCT];need(len(old)==1 and all(a.get(k)==v for k,v in old[0].items()),"previous published window")
            else:
                need(not delta,"new seasonal revisions require review")
            if delta or tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail]
                b=a|delta|{k:z[k] for k in tail};out["values"]=[float(b[k]) for k in sorted(b)]
                out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                need(history(out,"M")==b,"roundtrip")
                rec=copy.deepcopy(prev) if prev.get("status")=="BNZ_ROLLING_WINDOW" else {"status":"BNZ_ROLLING_WINDOW","older_history_certified":False,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_receipt":s.get("staging_update_receipt")}
                rec.setdefault("events",[]).append({"source_url":r["url"],"source_sha256":r["sha"],"as_of":ev["cutoff"],"revised":{k:[str(a[k]),str(v)] for k,v in sorted(delta.items())},"added":tail})
                out["staging_update_receipt"]=rec;d["macro"]["NZD"][i]=out
                rows.append({"currency":"NZD","site_index":i,"label":label,"state":"ROLLING_WINDOW_UPDATED","reason":"BNZ_ROLLING_WINDOW","added":len(tail),"revised":len(delta)})
            reports.append({"currency":"NZD","i":i,"status":"ROLLING_WINDOW_ONLY","older_history_certified":False,"overlap":len(overlap),"added":len(tail),"revised":len(delta),"latest":latest})
        except Exception as e:reports.append({"currency":"NZD","i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0,"revised":0})
    return rows,{"verified":0,"rolling_verified":sum(r["status"]=="ROLLING_WINDOW_ONLY" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
