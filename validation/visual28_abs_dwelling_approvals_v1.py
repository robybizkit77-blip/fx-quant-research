"""ABS national total dwelling approvals: reconciled official October 2026 vintage."""
import base64,copy,io
from datetime import date,datetime
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urljoin
from openpyxl import load_workbook
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_abs_inventory_v1 import archive,Links,scan,norm,HOST
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint

ROOT="/statistics/industry/building-and-construction/building-approvals-australia"
PAGE="https://"+HOST+ROOT+"/latest-release"
FILE="8731006.xlsx"
OLD_URL="https://"+HOST+ROOT+"/sep-2026/"+FILE
CUR_URL="https://"+HOST+ROOT+"/oct-2026/"+FILE
OLD_SHA="5919a871f6db028e960e26a6510760b13d1fec4c0b87a33a78cde426964346f9"
CUR_SHA="9325ff8e640546ca80551cb45c0c048b92e13946913501671025f34c96024e1b"
OLD="2ccc1773f117f5d39957124ae18de2cd24d9dbc723b2eaccb9808429354d4525"
CUR="f0cc550c0736389498b5fabd7e9727703154d892c7975eb366d53b1f248d2702"
CODE="A422070J"
STATUS="ABS_DWELLING_APPROVALS_RECONCILED"
def pack(u):
    b,h=get(u);need(0<len(b)<=12000000 and sha(b)==h,"source bytes")
    return {"url":u,"sha":h,"b64":base64.b64encode(b).decode()}
def unpack(e):
    b=base64.b64decode(e["b64"],validate=True)
    need(0<len(b)<=12000000 and sha(b)==e["sha"],"source digest")
    return b
def discover(raw):
    p=Links();p.feed(raw.decode("utf-8-sig"));matches=set()
    for href in p.links:
        u=urljoin(PAGE,href)
        try:
            if archive(u)==(ROOT,FILE):matches.add(u)
        except Exception:continue
    need(len(matches)==1,"latest national workbook")
    return next(iter(matches))
def acquire(cutoff):
    try:
        p=pack(PAGE);u=discover(unpack(p))
        return {"cutoff":cutoff.isoformat(),"page":p,"current":pack(u),"old":pack(OLD_URL)}
    except Exception as e:return {"cutoff":cutoff.isoformat(),"error":str(e)[:250]}
def values(e):
    wb=load_workbook(io.BytesIO(unpack(e)),read_only=True,data_only=True)
    try: hits=scan(wb,[(24,{"source_series_id":CODE})])[CODE]
    finally:wb.close()
    need(len(hits)==1,"unique ABS series")
    x=hits[0]
    need((norm(x["title"]),x["unit"],x["type"],x["frequency"])==("total number of dwelling units total (type of building) total sectors","Number","Seasonally Adjusted","Month"),"ABS national identity")
    z={}
    for dt,v in x["values"]:
        k=dt.strftime("%Y-%m");q=Decimal(str(v))
        need(k not in z and q.is_finite() and q>=0 and q==q.to_integral_value(),"unique nonnegative integer")
        z[k]=q
    return z
class Tables(HTMLParser):
    def __init__(self):super().__init__();self.tables=[];self.t=None;self.row=None;self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=="table":self.t=[]
        elif tag=="tr" and self.t is not None:self.row=[]
        elif tag in ("td","th") and self.row is not None:self.cell=[]
    def handle_data(self,t):
        if self.cell is not None:self.cell.append(t)
    def handle_endtag(self,tag):
        if tag in ("td","th") and self.cell is not None:self.row.append(" ".join("".join(self.cell).split()));self.cell=None
        elif tag=="tr" and self.row is not None:self.t.append(self.row);self.row=None
        elif tag=="table" and self.t is not None:self.tables.append(self.t);self.t=None
def html_check(raw,b):
    t=Tables();t.feed(raw.decode("utf-8-sig"));checks=[]
    for table in t.tables:
        if not any(len(r)==3 and "seasonally adjusted" in norm(r[1]) and "trend" in norm(r[2]) for r in table[:5]):continue
        z={}
        for row in table:
            if len(row)!=3:continue
            try:k=datetime.strptime(row[0],"%b-%y").strftime("%Y-%m");v=Decimal(row[1].replace(",",""))
            except Exception:continue
            z[k]=v
        common=set(b)&set(z)
        if len(common)>=12 and max(b) in common and all(b[k]==z[k] for k in common):checks.append(len(common))
    need(len(checks)==1,"unique HTML crosscheck")
    return checks[0]
def ordinal(k):return int(k[:4])*12+int(k[-2:])
def promote(d,current,ev,linked):
    i=24
    try:
        cutoff=date.fromisoformat(ev["cutoff"]);s=current["macro"]["AUD"][i]
        need(d["macro"]["AUD"][i]==s and ("AUD",i) not in linked and not s.get("engine_series_id"),"independent approvals")
        need((s["label"],s["unit"],s["frequency"])==("Permessi per nuove abitazioni","Number of units, SA","monthly"),"site identity")
        a=history(s,"M");p=ev["page"];r=ev["current"]
        need(p["url"]==PAGE and discover(unpack(p))==r["url"],"release link replay")
        z=values(r);b={k:v for k,v in z.items() if k>=min(a) and ending(k,"M")<=cutoff}
        need(set(a)<=set(b),"complete history")
        n=html_check(unpack(p),b)
        delta=[k for k in a if a[k]!=b[k]];tail=sorted(set(b)-set(a))
        need(all(ordinal(q)==ordinal(p)+1 for p,q in zip([max(a)]+tail,tail)),"month continuity")
        prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
        if first:
            old=ev["old"];need(old["url"]==OLD_URL and old["sha"]==OLD_SHA and r["url"]==CUR_URL and r["sha"]==CUR_SHA,"reviewed edition")
            v=values(old);need(len(a)==182 and sum(a[k]==v.get(k) for k in a if k<"2025-09")==168 and all(a[k]==b[k] for k in sorted(a)[-14:]),"original mixed vintage")
            need(fingerprint(a)==OLD and fingerprint(b)==CUR and len(delta)==154 and not tail and n==181,"reviewed revision scope")
        else:need(fingerprint(history(prior["previous_site_history"],"M"))==OLD and not delta,"new revision requires review")
        rows=[]
        if first or tail:
            out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail]
            out["values"]=[int(b[k]) for k in sorted(b)];out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
            need(history(out,"M")==b,"numeric roundtrip")
            rec=copy.deepcopy(prior) if not first else {"status":STATUS,"first_release_PIT_certified":False,"original_site_history_mixed_vintage":True,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
            rec.setdefault("events",[]).append({"as_of":cutoff.isoformat(),"source_url":r["url"],"source_sha256":r["sha"],"source_id":CODE,"page_sha256":p["sha"],"html_overlap":n,"added":len(tail),"revised":len(delta)})
            out["staging_update_receipt"]=rec;d["macro"]["AUD"][i]=out
            rows.append({"currency":"AUD","site_index":i,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
        return rows,{"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"html_overlap":n}
    except Exception as e:return [],{"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0,"revised":0}
