"""BLS CPI component MoM, official release cross-check with seasonally adjusted FRED index.
Only explicitly reviewed first-vintage differences; all later revisions blocked."""
import base64,copy,csv,io,re
from datetime import date,datetime
from decimal import Decimal,ROUND_HALF_UP
from html.parser import HTMLParser
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
SPECS=[
 {"i":51,"code":"CUSR0000SACL1E","label":"CPI beni core MoM SA","id":"BLS_CPI_COMMODITIES_LESS_FOOD_ENERGY_MOM_SA","bls":"Commodities less food and energy commodities","old":"91ef9521e7f420fa06dc5517991a4dd6e3678054c5cf36c68df971d6d1f42b62","current":"bdf5e13cb75167ffbff4a940ce8fc34eea332b92d69bc81942ce52908fab95b6","sha":"140e32e9bb14e32d6059769b20cdbafbeab8c23dbc252b2f64eb4ee6b923d31a","revisions":[["2025-08","0.3","0.2"]],"n":20},
 {"i":52,"code":"CUSR0000SASLE","label":"CPI servizi esclusa energia MoM SA","id":"BLS_CPI_SERVICES_LESS_ENERGY_MOM_SA","bls":"Services less energy services","old":"b0a590b0d5bed42c113425670f08128d24308fbf3755119f62102d0790914039","current":"58afd50e9ad3a6e9d22e27b311fe2aaa66beb9d997375c27e92b9dafe891824d","sha":"69b69eaaf0d760e12d9578fdb02f53b1522c730ca43369225bf25adcfe0b8f41","revisions":[["2024-06","0.1","0.2"],["2024-10","0.3","0.4"],["2024-12","0.3","0.2"]],"n":92}]
STATUS="BLS_CPI_COMPONENT_MOM_REVIEWED"
RELEASE="https://www.bls.gov/news.release/cpi.t01.htm"
INITIAL="https://www.bls.gov/news.release/archives/cpi_12102026.htm"
def url(p):return "https://fred.stlouisfed.org/graph/fredgraph.csv?id="+p["code"]
def pack(u):
    b,h=get(u);need(0<len(b)<=8_000_000 and sha(b)==h,"source digest")
    return {"url":u,"sha":h,"b64":base64.b64encode(b).decode()}
def unpack(r):
    b=base64.b64decode(r["b64"],validate=True);need(0<len(b)<=8_000_000 and sha(b)==r["sha"],"receipt digest");return b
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
def published(r,p):
    need(r["url"] in (RELEASE,INITIAL),"official release route")
    t=Tables();t.feed(unpack(r).decode("utf-8",errors="replace"));matches=[]
    for a in t.tables:
        if len(a)<4 or "Seasonally adjusted changes from preceding month" not in a[0]:continue
        dates=[]
        for x in a[1]:
            m=re.fullmatch(r"([A-Za-z]+)\.?\s*(\d{4})",x.strip())
            if m:
                mon=datetime.strptime(m[1][:3],"%b").month;dates.append(f"{m[2]}-{mon:02d}")
        for row in a:
            if row and row[0]==p["bls"] and len(dates)==7 and len(row)==9:
                matches.append(dict(zip(dates,map(Decimal,row[1:8]))))
    need(len(matches)==1,"unique BLS Table 1 monthly series")
    return matches[0]
def derived(r,p,cutoff):
    need(r["url"]==url(p),"FRED source route");reader=csv.DictReader(io.StringIO(unpack(r).decode("utf-8-sig")));code=p["code"];z={}
    need(reader.fieldnames in (["observation_date",code],["DATE",code]),"CSV identity")
    for x in reader:
        if x.get(code) in ("",".",None):continue
        k=(x.get("observation_date") or x["DATE"]);need(date.fromisoformat(k).day==1 and k[:7] not in z,"unique month")
        v=Decimal(x[code]);need(v.is_finite() and v>0,"positive index");z[k[:7]]=v
    b={}
    for k,v in z.items():
        y,m=map(int,k.split("-"));prev=f"{y-1 if m==1 else y:04d}-{12 if m==1 else m-1:02d}"
        if prev in z and ending(k,"M")<=cutoff:b[k]=((v/z[prev]-1)*100).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP)
    return b
def acquire(cutoff):
    out={"cutoff":cutoff.isoformat(),"rows":{}}
    try:
        try:out["release"]=pack(RELEASE);published(out["release"],SPECS[0])
        except Exception:
            need(cutoff>=date(2026,12,10),"archive release not yet eligible");out["release"]=pack(INITIAL);published(out["release"],SPECS[0])
    except Exception as e:out["error"]=str(e)[:250];return out
    for p in SPECS:
        try:out["rows"][str(p["i"])]=pack(url(p))
        except Exception as e:out["rows"][str(p["i"])]={"error":str(e)[:250]}
    return out
def promote(d,current,ev,linked):
    rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for p in SPECS:
        i=p["i"]
        try:
            s=current["macro"]["USD"][i];need(d["macro"]["USD"][i]==s and ("USD",i) not in linked,"independent scope")
            need((s["label"],s["unit"],s["frequency"],s["source_series_id"],s.get("engine_series_id"),s["source_url"])==(p["label"],"% MoM","monthly",p["id"],None,"https://www.bls.gov/news.release/archives/cpi_11102026.htm"),"site identity")
            a=history(s,"M");r=ev["rows"][str(i)];b={k:v for k,v in derived(r,p,cutoff).items() if k>=min(a)};pub=published(ev["release"],p)
            need(set(a)<=set(b) and max(b)==max(pub),"complete history and latest published month")
            need(all(b.get(k)==v for k,v in pub.items() if k>=min(a)),"BLS release cross-check")
            delta=[[k,str(a[k]),str(b[k])] for k in sorted(a) if a[k]!=b[k]]
            tail=sorted(set(b)-set(a));prior=s.get("staging_update_receipt") or {}
            ordinal=lambda k:int(k[:4])*12+int(k[-2:])
            need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"month continuity")
            if delta:
                need(prior.get("status")!=STATUS and len(a)==p["n"] and fingerprint(a)==p["old"] and fingerprint(b)==p["current"] and r["sha"]==p["sha"] and delta==p["revisions"] and tail==["2026-11"],"only reviewed differences allowed")
            if delta or tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"]=[float(b[k]) for k in sorted(b)]
                out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]));need(history(out,"M")==b,"numeric roundtrip")
                rec=copy.deepcopy(prior) if prior.get("status")==STATUS else {"status":STATUS,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_receipt":s.get("staging_update_receipt")}
                rec.setdefault("events",[]).append({"as_of":ev["cutoff"],"source_url":r["url"],"source_sha256":r["sha"],"bls_release_url":ev["release"]["url"],"bls_release_sha256":ev["release"]["sha"],"revised":len(delta),"added":len(tail),"transform":"seasonally adjusted index month-on-month percent rounded to one decimal"})
                out["staging_update_receipt"]=rec;d["macro"]["USD"][i]=out
                rows.append({"currency":"USD","site_index":i,"label":p["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if delta or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(b),"published_overlap":len(set(pub)&set(b))})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0,"revised":0})
    return rows,{"verified":sum(r["status"].startswith("VERIFIED") for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
