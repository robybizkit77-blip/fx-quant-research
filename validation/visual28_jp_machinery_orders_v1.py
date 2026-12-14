"""ESRI official machinery order growth, full overlap and latest publication discovery."""
import base64,copy,re
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from html.parser import HTMLParser
from urllib.parse import urljoin,urlparse
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_jp_activity_housing_reviewed_v1 import cells
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
TOP="https://www.esri.cao.go.jp/jp/stat/juchu/juchu.html"
SPECS={38:("D","ESRI_MACHINE_ORDERS_TOTAL_MOM_SA"),39:("J","ESRI_MACHINE_ORDERS_CORE_MOM_SA")}
class Links(HTMLParser):
    def __init__(self):super().__init__();self.urls=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            u=urljoin(TOP,dict(attrs).get("href",""))
            if re.fullmatch(r"https://www.esri.cao.go.jp/jp/stat/juchu/\d{4}/\d{4}chouki-1\.xlsx",u):self.urls.append(u)
def selected(b):
    p=Links()
    try:t=b.decode("utf-8")
    except UnicodeDecodeError:t=b.decode("cp932")
    p.feed(t);urls=set(p.urls);need(len(urls)==1,"unique latest machinery archive");return urls.pop()
def ev(u):
    b,h=get(u);need(0<len(b)<=16000000 and sha(b)==h,"source digest")
    return {"url":u,"sha":h,"b64":base64.b64encode(b).decode()}
def unpack(r):
    b=base64.b64decode(r["b64"],validate=True);need(0<len(b)<=16000000 and sha(b)==r["sha"],"receipt digest");return b
def acquire(cutoff):
    r={"cutoff":cutoff.isoformat()}
    try:
        r["catalog"]=ev(TOP);r["archive"]=ev(selected(unpack(r["catalog"])))
    except Exception as e:r["error"]=str(e)[:250]
    return r
def promote(d,current,receipt,linked):
    ev=receipt.get("jp_machinery_orders_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for i,(col,site_id) in SPECS.items():
        try:
            s=current["macro"]["JPY"][i];need(d["macro"]["JPY"][i]==s and ("JPY",i) not in linked,"independent scope")
            need(s["source_series_id"]==site_id and s["frequency"]=="monthly" and s["unit"]=="% MoM","site identity")
            need(ev["catalog"]["url"]==TOP and selected(unpack(ev["catalog"]))==ev["archive"]["url"],"current official archive")
            x=cells(unpack(ev["archive"]),2)
            need(x["D3"]=="Machinery Orders by Sectors, Sales and Remainders(Seasonally adjusted, Monthly)" and x["D7"]=="Total" and x["J8"]=="(Exc. Volatile" and x["J9"]=="orders*)","exact SA definition")
            a=history(s,"M");levels={}
            for addr,y in x.items():
                if not re.fullmatch(r"B\d+",addr) or not re.fullmatch(r"\d{4}",y):continue
                n=addr[1:];m=x.get("C"+n,"");q=x.get(col+n,"")
                if not m.isdigit() or not 1<=int(m)<=12 or not q:continue
                k=y+"-"+f"{int(m):02d}";v=Decimal(q);need(k not in levels and v.is_finite() and v>0,"unique positive monthly level")
                if ending(k,"M")<=cutoff:levels[k]=v
            z={}
            for k,v in levels.items():
                y,m=map(int,k.split("-"));prev=f"{y-1}-12" if m==1 else f"{y}-{m-1:02d}"
                if k>=min(a):
                    need(prev in levels,"previous monthly level");z[k]=((v/levels[prev]-1)*100).quantize(Decimal(".1"),rounding=ROUND_HALF_UP)
            need({k:v for k,v in z.items() if k<=max(a)}==a,"full exact overlap; historical revision requires review")
            tail=sorted(k for k in z if k>max(a));ordinal=lambda k:int(k[:4])*12+int(k[-2:])
            need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"month continuity")
            if tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"] += [float(z[k]) for k in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,"M")==z,"numeric roundtrip")
                out["staging_update_receipt"]={"status":"JP_MACHINERY_ORDERS_VERIFIED","source_url":ev["archive"]["url"],"source_sha256":ev["archive"]["sha"],"catalog_sha256":ev["catalog"]["sha"],"as_of":ev["cutoff"],"first_release_PIT_certified":False,"added":len(tail),"prior_receipt":s.get("staging_update_receipt")}
                d["macro"]["JPY"][i]=out;rows.append({"currency":"JPY","site_index":i,"label":s["label"],"state":"APPENDED","reason":"JP_MACHINERY_ORDERS_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"].startswith("VERIFIED") for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
