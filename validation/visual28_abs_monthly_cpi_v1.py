"""Four official monthly ABS CPI contracts; exact overlap, append only."""
import base64,copy,json
from datetime import date
from decimal import Decimal
from urllib.parse import urljoin
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_abs_inventory_v1 import archive,Links,scan,HOST
from validation.visual28_abs_exact_residual_v1 import workbook
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
SOURCE="https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/consumer-price-index-australia/oct-2026/640106.xlsx"
SPECS=[
(2,"AU_CPI_HEADLINE_M_YOY_context_value","engine_series_id","percent YoY","A130393721F","All groups CPI","Original"),
(4,"AU_CPI_TRIMMED_MEAN_M_YOY_context_value","engine_series_id","percent YoY SA","A130400382R","Trimmed Mean","Seasonally Adjusted"),
(34,"ABS_CPI_SERVICES_YOY_MONTHLY","source_series_id","% YoY","A130396115K","All groups, services component","Original"),
(35,"ABS_CPI_GOODS_YOY_MONTHLY","source_series_id","% YoY","A130397425K","All groups, goods component","Original")]
def acquire(cutoff):
    try:
        root,name=archive(SOURCE);page="https://"+HOST+root+"/latest-release"
        raw,ph=get(page);parser=Links();parser.feed(raw.decode("utf-8-sig"));matches=set()
        for href in parser.links:
            u=urljoin(page,href)
            try:
                if archive(u)==(root,name):matches.add(u)
            except Exception:continue
        need(len(matches)==1,"unique latest workbook")
        u=next(iter(matches));b,h=get(u);need(sha(b)==h and sha(raw)==ph,"acquisition digest")
        ev={"status":"ACQUIRED","url":u,"sha":h,"page_url":page,"page_sha":ph,"page_b64":base64.b64encode(raw).decode(),"b64":base64.b64encode(b).decode()}
    except Exception as e:ev={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"file":ev}
def promote(d,current,receipt,linked):
    ev=receipt.get("abs_monthly_cpi_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    try:
        cutoff=date.fromisoformat(ev["cutoff"]);r=ev["file"];wb=workbook(r,SOURCE)
        try:found=scan(wb,[(i,{"source_series_id":code}) for i,_,_,_,code,_,_ in SPECS])
        finally:wb.close()
    except Exception as e:return rows,{"verified":0,"added":0,"rows":[{"status":"BLOCKED_REVIEW","reason":str(e)[:250]}]}
    for i,ident,field,unit,code,title,typ in SPECS:
        try:
            s=current["macro"]["AUD"][i];need(d["macro"]["AUD"][i]==s and ("AUD",i) not in linked,"independent scope")
            need(s.get(field)==ident and s["unit"]==unit and s["frequency"]=="monthly","site identity")
            hits=found[code];need(len(hits)==1,"unique publisher series");x=hits[0]
            need(x["title"]=="Percentage Change from Corresponding Month of Previous Year ;  "+title+" ;  Australia ;" and x["unit"]=="Percent" and x["type"]==typ and x["frequency"]=="Month","publisher definition")
            z={}
            for dt,val in x["values"]:
                k=dt.strftime("%Y-%m");q=Decimal(str(val));need(k not in z and q.is_finite(),"unique finite period")
                if ending(k,"M")<=cutoff:z[k]=q
            old=history(s,"M");need(len(old)>=19 and old=={k:q for k,q in z.items() if min(old)<=k<=max(old)},"full exact overlap")
            tail=sorted(k for k in z if k>max(old))
            ordinal=lambda k:int(k[:4])*12+int(k[5:7])
            need(all(ordinal(b)-ordinal(a)==1 for a,b in zip([max(old)]+tail,tail)),"monthly continuity")
            if tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"] += [float(z[k]) for k in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,"M")==old|{k:z[k] for k in tail},"precision roundtrip")
                out["staging_update_receipt"]={"status":"ABS_MONTHLY_CPI_VERIFIED","source_sha256":r["sha"],"source_url":r["url"],"release_page_sha256":r["page_sha"],"source_series_id":code,"added":len(tail),"first_release_PIT_certified":False}
                d["macro"]["AUD"][i]=out;rows.append({"currency":"AUD","site_index":i,"label":s["label"],"state":"APPENDED","reason":"ABS_MONTHLY_CPI_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(old),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
