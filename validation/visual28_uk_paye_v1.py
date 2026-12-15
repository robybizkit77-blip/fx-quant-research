"""ONS PAYE UK seasonally adjusted payrolled employees; exclude flash estimates."""
import copy,csv,io,base64,re
from datetime import date,datetime
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urljoin,urlparse,parse_qs
from urllib.error import HTTPError
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
ROOT="https://www.ons.gov.uk"
BASE="/employmentandlabourmarket/peopleinwork/earningsandworkinghours/bulletins/earningsandemploymentfrompayasyouearnrealtimeinformationuk/"
SPECS={5:"UK_PAYE_PAYROLLED_EMPLOYEES_SA_history_value"}
from validation.visual28_eurostat_full_revision_v1 import fingerprint
PAYE_PIN={"old":"649137f8f83fc735e9eda72d0482e25fe8183e90a1814dc6daa867cc48a58afa","current":"74dcf81234574028e5363f4b934575ae828f42221e6c69d427b017eed58ce270","sha":"b39f916cf43795253727cad22f6c4bb9fe60d7799a8f77ff2fe781cdcc69552d"}
def pack(u):
    b,h=get(u);need(sha(b)==h and 0<len(b)<=8000000,"source digest")
    return {"url":u,"sha":h,"b64":base64.b64encode(b).decode()}
def unpack(e):
    b=base64.b64decode(e["b64"],validate=True);need(sha(b)==e["sha"] and 0<len(b)<=8000000,"receipt digest");return b
class Links(HTMLParser):
    def __init__(self):super().__init__();self.urls=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a" and dict(attrs).get("href"):self.urls.append(dict(attrs)["href"])
def links(e):
    p=Links();p.feed(unpack(e).decode("utf-8"));out=set()
    for v in p.urls:
        u=urljoin(e["url"],v);a=urlparse(u);q=parse_qs(a.query)
        if a.scheme=="https" and a.netloc=="www.ons.gov.uk" and a.path=="/generator" and q.get("format")==["csv"] and len(q.get("uri",[]))==1 and q["uri"][0].startswith(urlparse(e["url"]).path+"/"):out.add(u)
    return sorted(out)
def parse(e):
    rr=list(csv.reader(io.StringIO(unpack(e).decode("utf-8-sig"))))
    if len(rr)<8 or not rr[0][0].startswith("Figure 1:") or not re.match(r"Payrolled employees, seasonally adjusted, UK,",rr[1][0]):return None
    h=[i for i,row in enumerate(rr[:15]) if row==["Date","Payrolled employees","Flash estimate"]]
    need(len(h)==1,"exact non-flash column");z={}
    for row in rr[h[0]+1:]:
        if not row or not row[0].strip():continue
        need(len(row)==3,"payroll row width")
        k=datetime.strptime(row[0],"%b %Y").strftime("%Y-%m")
        if not row[1].strip():continue
        need(row[1].isdigit() and k not in z,"unique non-flash count");z[k]=Decimal(row[1])
    need(bool(z),"non-flash values");return z
def pages(cutoff):
    for i in range(4):
        n=cutoff.year*12+cutoff.month-1-i;y,m=divmod(n,12)
        yield ROOT+BASE+date(y,m+1,1).strftime("%B%Y").lower()
def acquire(cutoff):
    out={"cutoff":cutoff.isoformat()}
    try:
        for u in pages(cutoff):
            try:e=pack(u)
            except HTTPError as x:
                if x.code==404:continue
                raise
            candidates=[]
            for v in links(e):
                r=pack(v)
                if parse(r) is not None:candidates.append(r)
            need(len(candidates)==1,"unique official PAYE Figure 1")
            out.update(page=e,archive=candidates[0]);return out
        raise ValueError("no recent ONS release")
    except Exception as e:out["error"]=str(e)[:250]
    return out
def promote(d,current,receipt,linked):
    ev=receipt.get("uk_paye_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    try:
        cutoff=date.fromisoformat(ev["cutoff"]);i=5;s=current["macro"]["GBP"][i]
        need(d["macro"]["GBP"][i]==s and ("GBP",i) not in linked,"independent scope")
        need(s["engine_series_id"]==SPECS[i] and s["frequency"]=="monthly" and s["unit"]=="persons","site identity")
        need(ev["page"]["url"] in pages(cutoff) and ev["archive"]["url"] in links(ev["page"]),"publisher chart link")
        a=history(s,"M");z={k:v for k,v in parse(ev["archive"]).items() if k>=min(a) and ending(k,"M")<=cutoff}
        need(set(a)<=set(z),"complete period coverage");delta=[k for k in a if a[k]!=z[k]]
        if delta:need(fingerprint(a)==PAYE_PIN["old"] and fingerprint(z)==PAYE_PIN["current"] and ev["archive"]["sha"]==PAYE_PIN["sha"] and len(delta)==83 and set(z)-set(a)=={"2026-10"},"explicitly reviewed ONS revision")
        tail=sorted(k for k in z if k>max(a));ordinal=lambda k:int(k[:4])*12+int(k[-2:])
        need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"month continuity")
        if tail or delta:
            out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"] = [int(z[k]) for k in sorted(z)]
            out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,"M")==z,"numeric roundtrip")
            out["staging_update_receipt"]={"status":"UK_PAYE_VERIFIED","source_url":ev["archive"]["url"],"source_sha256":ev["archive"]["sha"],"as_of":ev["cutoff"],"first_release_PIT_certified":False,"added":len(tail),"prior_receipt":s.get("staging_update_receipt"),"revised":len(delta),"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")} if delta else None}
            d["macro"]["GBP"][i]=out;rows.append({"currency":"GBP","site_index":i,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":"UK_PAYE_VERIFIED","added":len(tail),"revised":len(delta)})
        reports.append({"i":i,"status":"VERIFIED" if tail or delta else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"revised":len(delta),"latest":max(z)})
    except Exception as e:reports.append({"i":5,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"].startswith("VERIFIED") for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
