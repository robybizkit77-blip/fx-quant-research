"""Three official Japanese customs series, exact append-only history."""
import base64,copy,csv,io,json,re
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[{\"i\":59,\"label\":\"Esportazioni nominali doganali · crescita annua\",\"unit\":\"% YoY, NSA\",\"frequency\":\"monthly\",\"id\":\"JPCUSTOMS_EXPORT_YOY\",\"engine\":null,\"source\":\"https://www.customs.go.jp/toukei/suii/html/data/d41ma.csv\",\"n\":562},{\"i\":60,\"label\":\"Importazioni nominali doganali · crescita annua\",\"unit\":\"% YoY, NSA\",\"frequency\":\"monthly\",\"id\":\"JPCUSTOMS_IMPORT_YOY\",\"engine\":null,\"source\":\"https://www.customs.go.jp/toukei/suii/html/data/d41ma.csv\",\"n\":562},{\"i\":61,\"label\":\"Bilancia commerciale doganale · saldo\",\"unit\":\"Mld JPY, NSA\",\"frequency\":\"monthly\",\"id\":\"JPCUSTOMS_TRADE_BALANCE\",\"engine\":null,\"source\":\"https://www.customs.go.jp/toukei/suii/html/data/d41ma.csv\",\"n\":574}]")
URL="https://www.customs.go.jp/toukei/suii/html/data/d41ma.csv"
def acquire(d,cutoff):
    try:
        b,h=get(URL);need(0<len(b)<=4_000_000 and sha(b)==h,"source digest")
        return {"status":"ACQUIRED","cutoff":cutoff.isoformat(),"url":URL,"sha":h,"b64":base64.b64encode(b).decode()}
    except Exception as e:return {"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
def parse(ev):
    need(ev["status"]=="ACQUIRED" and ev["url"]==URL,"source route")
    b=base64.b64decode(ev["b64"],validate=True);need(0<len(b)<=4_000_000 and sha(b)==ev["sha"],"source digest")
    t=list(csv.reader(io.StringIO(b.decode("cp932"))))
    need(t[2]==["Years/Months","Exp-Total","Imp-Total"] and "a thousand yen" in t[1][0],"trade units and header")
    v={}
    for r in t[4:]:
        if not r or not r[0].strip():continue
        need(re.fullmatch(r"\d{4}/\d{2}",r[0]) is not None,"monthly date")
        k=r[0].replace("/","-");x,y=map(lambda z:Decimal(z.strip()),r[1:3])
        if x==0 and y==0:continue
        need(x.is_finite() and y.is_finite() and x>0 and y>0 and k not in v,"valid unique levels");v[k]=(x,y)
    return v
def values(v,i):
    if i==61:return {k:(x-y)/1000000 for k,(x,y) in v.items()}
    j=i-59;q={}
    for k,z in v.items():
        lag=str(int(k[:4])-1)+k[4:]
        if lag in v:q[k]=round(100*(z[j]/v[lag][j]-1),6)
    return q
def promote(d,current,receipt,linked):
    ev=receipt.get("japan_customs_residual_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    try:cutoff=date.fromisoformat(ev["cutoff"]);levels=parse(ev)
    except Exception as e:return [],{"verified":0,"added":0,"rows":[{"i":p["i"],"status":"BLOCKED_REVIEW","added":0,"reason":str(e)[:250]} for p in SPECS]}
    for p in SPECS:
        i=p["i"]
        try:
            s=current["macro"]["JPY"][i];need(d["macro"]["JPY"][i]==s and ("JPY",i) not in linked,"independent scope")
            need((s["label"],s["unit"],s["frequency"],s.get("source_series_id"),s.get("engine_series_id"),s["source_url"])==(p["label"],p["unit"],p["frequency"],p["id"],p["engine"],p["source"]),"site identity")
            a=history(s,"M");v={k:q for k,q in values(levels,i).items() if ending(k,"M")<=cutoff}
            need(len(a)>=p["n"] and a=={k:q for k,q in v.items() if min(a)<=k<=max(a)},"full exact overlap")
            tail=sorted((k,q) for k,q in v.items() if k>max(a))
            if tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k,q in tail];out["values"] += [float(q) for k,q in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,"M")==a|dict(tail),"append precision")
                out["staging_update_receipt"]={"status":"JAPAN_CUSTOMS_RESIDUAL_VERIFIED","source_url":URL,"source_sha256":ev["sha"],"as_of":cutoff.isoformat(),"added":len(tail),"first_release_PIT_certified":False}
                d["macro"]["JPY"][i]=out;rows.append({"currency":"JPY","site_index":i,"label":p["label"],"state":"APPENDED","reason":"JAPAN_CUSTOMS_RESIDUAL_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(v)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
