"""Savanta household expectations; do not concatenate Ipsos with Savanta."""
import base64,copy,json,re
from datetime import date,datetime
from decimal import Decimal
from html.parser import HTMLParser
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
SPECS=[{"i":43,"h":1,"id":"UK_BOE_SAVANTA_IAS_INFL_1Y_MEDIAN"},{"i":44,"h":2,"id":"UK_BOE_SAVANTA_IAS_INFL_2Y_MEDIAN"},{"i":45,"h":5,"id":"UK_BOE_SAVANTA_IAS_INFL_5Y_MEDIAN"}]
BASE="https://www.bankofengland.co.uk/inflation-attitudes-survey/"
MONTHS={2:"february",5:"may",8:"august",11:"november"}
class Page(HTMLParser):
    def __init__(self):super().__init__();self.words=[]
    def handle_data(self,t):
        x=" ".join(t.split())
        if x:self.words.append(x)
def url(k):
    y,m=map(int,k.split("-"));return BASE+str(y)+"/"+MONTHS[m]+"-"+str(y)
def parse(raw,k,cutoff):
    p=Page();p.feed(raw.decode("utf-8",errors="strict"));y,m=map(int,k.split("-"))
    title="Bank of England/Savanta Inflation Attitudes Survey - "+MONTHS[m].capitalize()+" "+str(y)
    need(title in p.words,"survey provider and period")
    pub=[x for x in p.words if re.fullmatch(r"Published on \d{1,2} [A-Za-z]+ \d{4}",x)];need(len(pub)==1,"publication date")
    dt=datetime.strptime(pub[0][13:],"%d %B %Y").date();need(date(y,m,1)<=dt<=cutoff,"publication chronology")
    patterns=[r"Median expectations of the rate of inflation over the coming year were ([0-9.]+)%",r"Asked about expected inflation in the twelve months after that, respondents gave a median answer of ([0-9.]+)%",r"Asked about expectations of inflation in the longer term, say in five years’ time, respondents gave a median answer of ([0-9.]+)%"]
    values=[]
    for pat in patterns:
        hits=[q.group(1) for t in p.words if (q:=re.search(pat,t))];need(len(hits)==1,"unique median");values.append(Decimal(hits[0]))
    may=None
    if k=="2026-08":
        hits=[re.search(r"Median one-year, two-year and five-year ahead expectations were ([0-9.]+)%, ([0-9.]+)% and ([0-9.]+)% respectively in the Savanta survey",t) for t in p.words]
        hits=[x for x in hits if x];need(len(hits)==1,"parallel Savanta May survey");may=list(map(Decimal,hits[0].groups()))
    return values,may,dt
def acquire(d,cutoff):
    rows={}
    for y in range(2026,cutoff.year+1):
        for m in MONTHS:
            k=f"{y}-{m:02d}"
            if k<"2026-08" or k>cutoff.strftime("%Y-%m"):continue
            try:
                raw,h=get(url(k));need(0<len(raw)<=4000000 and sha(raw)==h,"source digest")
                rows[k]={"url":url(k),"sha":h,"b64":base64.b64encode(raw).decode()}
            except Exception as e:rows[k]={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:200]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def promote(d,current,receipt,linked):
    ev=receipt.get("boe_savanta_residual_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    try:
        cutoff=date.fromisoformat(ev["cutoff"]);v={};evidence={}
        for k,r in sorted(ev["rows"].items()):
            if "b64" not in r:continue
            raw=base64.b64decode(r["b64"],validate=True);need(r["url"]==url(k) and 0<len(raw)<=4000000 and sha(raw)==r["sha"],"release digest")
            values,may,dt=parse(raw,k,cutoff);v[k]=values;evidence[k]={"url":r["url"],"sha256":r["sha"],"publication_date":dt.isoformat()}
            if may is not None:v["2026-05"]=may
        need("2026-05" in v and "2026-08" in v,"verified historical releases")
        for j,p in enumerate(SPECS):
            i=p["i"];s=current["macro"]["GBP"][i];need(d["macro"]["GBP"][i]==s and ("GBP",i) not in linked,"independent scope")
            need(s["source_series_id"]==p["id"] and s["unit"]=="% a/a" and s["frequency"]=="quarterly" and s.get("context_only") is True,"site identity")
            a=dict(zip(s["dates"],map(lambda x:Decimal(str(x)),s["values"])));need(len(a)==len(s["dates"]) and s["dates"]==sorted(a) and all(k in v and v[k][j]==q for k,q in a.items()),"full Savanta overlap")
            tail=sorted(k for k in v if k>max(a));need(all((int(b[:4])*12+int(b[5:]))-(int(a0[:4])*12+int(a0[5:]))==3 for a0,b in zip([max(a)]+tail,tail)),"quarterly continuity")
            if tail:
                out=copy.deepcopy(s);out["dates"]+=tail;out["values"] += [float(v[k][j]) for k in tail];out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                out["staging_update_receipt"]={"status":"BOE_SAVANTA_RESIDUAL_VERIFIED","releases":evidence,"first_release_PIT_certified":False,"added":len(tail),"provider":"Savanta only; May parallel survey"}
                d["macro"]["GBP"][i]=out;rows.append({"currency":"GBP","site_index":i,"label":s["label"],"state":"APPENDED","reason":"BOE_SAVANTA_RESIDUAL_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(v)})
    except Exception as e:
        for p in SPECS:d["macro"]["GBP"][p["i"]]=copy.deepcopy(current["macro"]["GBP"][p["i"]])
        return [],{"verified":0,"added":0,"rows":[{"status":"BLOCKED_REVIEW","reason":str(e)[:250]}]}
    return rows,{"verified":len(reports),"added":sum(r["added"] for r in reports),"rows":reports}
