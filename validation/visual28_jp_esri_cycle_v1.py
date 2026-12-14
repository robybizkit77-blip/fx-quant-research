"""ESRI composite and leading series, reviewed edition with original history retained."""
import copy,re
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from html.parser import HTMLParser
from urllib.parse import urljoin
from validation.visual28_continuity_v1 import need
from validation.visual28_jp_machinery_orders_v1 import ev,unpack
from validation.visual28_jp_activity_housing_reviewed_v1 import cells
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,period,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
TOP="https://www.esri.cao.go.jp/en/stat/di/di-e.html"
SPECS={
43:("ci1","P","ESRI_CI_L11_SMALL_BUSINESS_SALES","Sales Forecast DI of Small Businesses","85a80cc3344a6fda8d5c7b93aff66a2d14f1aa2197c599a7f64af1a6ba3f91dd","ef7f4dd54b21b55f2203734cc43468706e002c4c212143185bfeb5b6829074d0",0,1),
40:("ci","D","ESRI_CI_LEADING_2020","Leading Index","6a5c273812f7b36d8f921c320a561ee9e1f0d1dd873f310b36557012bbe2ad4a","1a902d9e419a90f6548308df458a99537a7259f4c8eea306af117e594d3ba020",78,1),
58:("ci","E","ESRI_CI_COINCIDENT_2020","Coincident Index","1969259a81f5801333abf055ad6537626261fdbe5f11fb5ac9637da7992616cb","35847ae687909e780e46afdcd4eea522ecd7b9ee5659f25a8bfae5d5e048a430",110,1),
41:("ci1","G","ESRI_CI_L4_REAL_MACHINERY_MFG","Machinery Orders at Constant Prices (Manufacturing)","66f40fde5defc88f59f477143b363657a505c3da39eb95874418ce42a37f547e","731461090ca85a549fef7ca1b3746c3fba2ed92e9d264496d1c875c218b9aba9",3,0)}
SHAS={"ci":"c69b735d60fb30beb687b4f0a7e66c17f52a0deba6648a6a0083157fc22b53d1","ci1":"40717dbf5127c764b2bcc6ab40106fd90d2ebb3a459086bd80f58bb4448b2d3d"}
STATUS="JP_ESRI_CYCLE_REVIEWED_VERIFIED"
class Links(HTMLParser):
    def __init__(self):super().__init__();self.urls=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            u=urljoin(TOP,dict(attrs).get("href",""))
            if re.fullmatch(r"https://www.esri.cao.go.jp/jp/stat/di/\d{4}ci1?\.xlsx",u):self.urls.append(u)
def selected(raw):
    p=Links()
    try:t=raw.decode("utf-8")
    except UnicodeDecodeError:t=raw.decode("cp932")
    p.feed(t);r={}
    for k in SHAS:
        u={u for u in p.urls if re.search(r"/\d{4}"+k+r"\.xlsx$",u)}
        need(len(u)==1,"unique latest official workbook");r[k]=u.pop()
    return r
def acquire(cutoff):
    r={"cutoff":cutoff.isoformat()}
    try:
        r["catalog"]=ev(TOP);r["archives"]={k:ev(u) for k,u in selected(unpack(r["catalog"])).items()}
    except Exception as e:r["error"]=str(e)[:250]
    return r
def promote(d,current,receipt,linked):
    r=receipt.get("jp_esri_cycle_v1") or {};rows=[];reports=[]
    if not r:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(r["cutoff"])
    for i,(kind,col,site_id,title,oldfp,newfp,nrev,nadd) in SPECS.items():
        try:
            s=current["macro"]["JPY"][i];need(d["macro"]["JPY"][i]==s and ("JPY",i) not in linked,"independent scope")
            need(s["source_series_id"]==site_id and s["frequency"]=="monthly","site identity")
            e=r["archives"][kind];need(r["catalog"]["url"]==TOP and selected(unpack(r["catalog"]))[kind]==e["url"],"latest catalog")
            x=cells(unpack(e),1)
            if kind=="ci":need(x[col+"2"]=="Composite Indexes" and x[col+"4"]==title and x[col+"6"]=="2020=100","composite definition")
            else:need(x[col+"3"]==title and x[col+"1"]==("L4" if i==41 else "L11"),"leading component identity")
            a=history(s,"M");z={}
            for addr,y in x.items():
                if not re.fullmatch(r"B\d+",addr) or not re.fullmatch(r"\d{4}",y):continue
                n=addr[1:];m=x.get("C"+n,"");q=x.get(col+n,"")
                if not m.isdigit() or not 1<=int(m)<=12 or not re.fullmatch(r"[+-]?[0-9]+(?:[.][0-9]+)?",q):continue
                k=y+"-"+f"{int(m):02d}"
                if k>=min(a) and ending(k,"M")<=cutoff:
                    need(k not in z,"unique month");z[k]=Decimal(q).quantize(Decimal("1" if i==41 else ".1"),rounding=ROUND_HALF_UP)
            b={k:v for k,v in z.items() if k<=max(a)};need(set(b)==set(a),"complete history")
            delta=[k for k in a if a[k]!=b[k]];tail=sorted(k for k in z if k>max(a));prior=s.get("staging_update_receipt") or {}
            first=prior.get("status")!=STATUS
            if first:need(e["sha"]==SHAS[kind] and fingerprint(a)==oldfp and fingerprint(z)==newfp and len(delta)==nrev and len(tail)==nadd,"reviewed edition")
            else:need(fingerprint(history(prior["previous_site_history"],"M"))==oldfp and not delta,"active revision requires review")
            ordinal=lambda k:int(k[:4])*12+int(k[-2:]);need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"month continuity")
            if delta or tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"]=[float(z[period(k,"M")]) for k in out["dates"]]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,"M")==z,"numeric roundtrip")
                rec=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":49306767007,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
                rec.setdefault("events",[]).append({"as_of":r["cutoff"],"source_url":e["url"],"source_sha256":e["sha"],"revised":len(delta),"added":len(tail),"revisions":[[k,str(a[k]),str(z[k])] for k in delta]})
                out["staging_update_receipt"]=rec;d["macro"]["JPY"][i]=out
                rows.append({"currency":"JPY","site_index":i,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
