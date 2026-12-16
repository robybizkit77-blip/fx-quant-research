"""Nine explicitly reviewed FRED quarterly series; preserve original numerical precision."""
import copy,json,base64,re
from datetime import date
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_fred_direct_bulk_v1 import fetch,ending
from validation.visual28_fred_residual_us_v1 import csv_values,survey_date
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_full_revision_v1 import fingerprint
# Reviewed FRED/Eurostat EA20 GDP release, 11 December 2026.
GDP_EDITION={
    35:("9a03e04239627a207ccf9196ef2c6826c4129d461b8971b5832b419ecd6b7b26","7830e159ee72df809f62af97ea578a4cc22cd40177533ae240809cce84a4e35f",4),
    36:("9dd9c1d6325c75aed306b76be2305d1cf9b1fdd2ffe5b2f7619ad0065101cde7","993d1594118a40adfc22e75b46319fd7e9cbef7037a734186ecefb7f3944ee6b",87)
}
GDP_SHA="53b5d7a8faf520a71be18b523b9541dec0a6b661da057157e06c7a187f36ca46"

SPECS=json.loads("[{\"c\":\"EUR\",\"i\":35,\"code\":\"CLV10MNACB1GQSCAEA20Q\",\"n\":87,\"label\":\"PIL reale · crescita trimestrale\",\"unit\":\"% QoQ SA\",\"engine\":null,\"source_id\":\"CLV10MNACB1GQSCAEA20Q\",\"source\":\"https://fred.stlouisfed.org/data/CLV10MNACB1GQSCAEA20Q\",\"meta\":[\"Real Gross Domestic Product for Euro Area (20 Countries)\",\"Eurostat\",\"Millions of Chained 2010 Euros\",\"Seasonally Adjusted\",\"Quarterly\"],\"mode\":\"growth\",\"tol\":\"0.05000001\",\"digits\":1},{\"c\":\"EUR\",\"i\":36,\"code\":\"CLV10MNACB1GQSCAEA20Q\",\"n\":87,\"label\":\"PIL reale · livello\",\"unit\":\"Millions of chained 2010 EUR SA / calendar adjusted\",\"engine\":null,\"source_id\":\"CLV10MNACB1GQSCAEA20Q\",\"source\":\"https://fred.stlouisfed.org/data/CLV10MNACB1GQSCAEA20Q\",\"meta\":[\"Real Gross Domestic Product for Euro Area (20 Countries)\",\"Eurostat\",\"Millions of Chained 2010 Euros\",\"Seasonally Adjusted\",\"Quarterly\"],\"mode\":\"identity\",\"tol\":\"0.00000051\",\"digits\":1},{\"c\":\"GBP\",\"i\":32,\"code\":\"NAEXKP02GBQ657S\",\"n\":87,\"label\":\"Consumi privati reali · crescita trimestrale (conti nazionali)\",\"unit\":\"% QoQ, SA\",\"engine\":null,\"source_id\":\"NAEXKP02GBQ657S\",\"source\":\"https://fred.stlouisfed.org/series/NAEXKP02GBQ657S\",\"meta\":[\"National Accounts: GDP by Expenditure: Constant Prices: Private Final Consumption Expenditure for United Kingdom\",\"Organization for Economic Co-operation and Development\",\"Growth rate previous period\",\"Seasonally Adjusted\",\"Quarterly\"],\"mode\":\"identity\",\"tol\":\"0.00000051\",\"digits\":6},{\"c\":\"GBP\",\"i\":33,\"code\":\"NAEXKP04GBQ657S\",\"n\":87,\"label\":\"Investimenti fissi lordi reali · crescita trimestrale\",\"unit\":\"% QoQ, SA\",\"engine\":null,\"source_id\":\"NAEXKP04GBQ657S\",\"source\":\"https://fred.stlouisfed.org/series/NAEXKP04GBQ657S\",\"meta\":[\"National Accounts: GDP by Expenditure: Constant Prices: Gross Fixed Capital Formation for United Kingdom\",\"Organization for Economic Co-operation and Development\",\"Growth rate previous period\",\"Seasonally Adjusted\",\"Quarterly\"],\"mode\":\"identity\",\"tol\":\"0.00000051\",\"digits\":6},{\"c\":\"JPY\",\"i\":36,\"code\":\"LCEAMN01JPQ659S\",\"n\":86,\"label\":\"Salari orari manifatturieri · crescita annua\",\"unit\":\"% YoY\",\"engine\":null,\"source_id\":\"LCEAMN01JPQ659S\",\"source\":\"https://fred.stlouisfed.org/data/LCEAMN01JPQ659S\",\"meta\":[\"Labor Compensation: Earnings: Manufacturing: Hourly for Japan\",\"Organization for Economic Co-operation and Development\",\"Growth rate same period previous year\",\"Seasonally Adjusted\",\"Quarterly\"],\"mode\":\"identity\",\"tol\":\"0.00000051\",\"digits\":10},{\"c\":\"CAD\",\"i\":31,\"code\":\"NAEXKP02CAQ657S\",\"n\":86,\"label\":\"Consumi privati reali · crescita trimestrale (conti nazionali)\",\"unit\":\"% QoQ, SA\",\"engine\":null,\"source_id\":\"NAEXKP02CAQ657S\",\"source\":\"https://fred.stlouisfed.org/series/NAEXKP02CAQ657S\",\"meta\":[\"National Accounts: GDP by Expenditure: Constant Prices: Private Final Consumption Expenditure for Canada\",\"Organization for Economic Co-operation and Development\",\"Growth rate previous period\",\"Seasonally Adjusted\",\"Quarterly\"],\"mode\":\"identity\",\"tol\":\"0.00000051\",\"digits\":6},{\"c\":\"NZD\",\"i\":8,\"code\":\"LRUNTTTTNZQ156S\",\"n\":107,\"label\":\"Disoccupazione\",\"unit\":\"%\",\"engine\":\"NZ_UNEMP_RATE_history_value\",\"source_id\":\"LRUNTTTTNZQ156S\",\"source\":\"https://fred.stlouisfed.org/data/LRUNTTTTNZQ156S\",\"meta\":[\"Infra-Annual Labor Statistics: Unemployment Rate Total: 15 Years or over for New Zealand\",\"Organization for Economic Co-operation and Development\",\"Percent\",\"Seasonally Adjusted\",\"Quarterly\"],\"mode\":\"identity\",\"tol\":\"0\",\"digits\":1},{\"c\":\"NZD\",\"i\":32,\"code\":\"NAEXKP01NZQ657S\",\"n\":86,\"label\":\"PIL reale · indice di volume derivato\",\"unit\":\"Index 2005 Q1=100\",\"engine\":null,\"source_id\":\"NAEXKP01NZQ657S\",\"source\":\"https://fred.stlouisfed.org/data/NAEXKP01NZQ657S\",\"meta\":[\"National Accounts: GDP by Expenditure: Constant Prices: Gross Domestic Product: Total for New Zealand\",\"Organization for Economic Co-operation and Development\",\"Growth rate previous period\",\"Seasonally Adjusted\",\"Quarterly\"],\"mode\":\"chain\",\"tol\":\"0.00000051\",\"digits\":12},{\"c\":\"NZD\",\"i\":36,\"code\":\"NAEXKP04NZQ657S\",\"n\":86,\"label\":\"Investimenti fissi lordi reali · crescita trimestrale\",\"unit\":\"% QoQ, SA\",\"engine\":null,\"source_id\":\"NAEXKP04NZQ657S\",\"source\":\"https://fred.stlouisfed.org/series/NAEXKP04NZQ657S\",\"meta\":[\"National Accounts: GDP by Expenditure: Constant Prices: Gross Fixed Capital Formation for New Zealand\",\"Organization for Economic Co-operation and Development\",\"Growth rate previous period\",\"Seasonally Adjusted\",\"Quarterly\"],\"mode\":\"identity\",\"tol\":\"0.00000051\",\"digits\":6}]")
def normalize(d):
    x=date.fromisoformat(d+"-01" if len(d)==7 else d)
    need(x.day==1 and (x.month in (3,6,9,12) if len(d)==7 else x.month in (1,4,7,10)),"quarter date convention")
    return date(x.year,((x.month-1)//3)*3+1,1).isoformat()
def qnext(d):
    x=date.fromisoformat(d);return date(x.year+(x.month==10),1 if x.month==10 else x.month+3,1).isoformat()
def fmt(d,last):
    if len(last)==7:
        x=date.fromisoformat(d);return f"{x.year:04d}-{x.month+2:02d}"
    return d
def history(r):
    a={normalize(d):Decimal(str(v)) for d,v in zip(r["dates"],r["values"])}
    need(len(a)==len(r["dates"])==len(r["values"])==r["observation_count"] and list(a)==sorted(a) and all(v.is_finite() for v in a.values()),"site history")
    need(r["last_date"]==r["dates"][-1] and r["last_value"]==r["values"][-1],"summary")
    return a
def transform(b,a,mode):
    if mode=="growth":
        ds=sorted(b);return {d:(b[d]/b[ds[j-1]]-1)*100 for j,d in enumerate(ds) if j and qnext(ds[j-1])==d}
    if mode=="chain":
        out={min(a):Decimal(100)}
        for d in sorted(b):
            if d>min(a):
                need(qnext(max(out))==d,"chain period gap")
                out[d]=out[max(out)]*(1+b[d]/100)
        return out
    return b
def acquire_one(code):
    try:
        m,t,h,u=fetch(code)
        url="https://fred.stlouisfed.org/graph/fredgraph.csv?id="+code+"&cosd=1900-01-01"
        raw,digest=get(url);v=csv_values(raw,code)
        eps=Decimal("1e-8" if code=="CLV10MNACB1GQSCAEA20Q" else "1e-12")
        need(set(t)<=set(v) and all(abs(v[k]-x)<=eps for k,x in t.items()),"CSV/table precision reconciliation")
        return code,{"status":"ACQUIRED","code":code,"meta":m,"table_sha256":h,"source_sha256":digest,"csv_b64":base64.b64encode(raw).decode(),"table_overlap":len(t),"table_max_abs":str(max(abs(v[k]-x) for k,x in t.items()))}
    except Exception as e:return code,{"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
def acquire(cutoff):
    with ThreadPoolExecutor(max_workers=4) as pool:r=dict(pool.map(acquire_one,sorted({s["code"] for s in SPECS})))
    return {"status":"ACQUIRED","cutoff":cutoff.isoformat(),"rows":r}
def promote(data,current,receipt,linked):
    p=receipt.get("fred_precision_v1") or {}
    if p.get("status")!="ACQUIRED":return [],{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(p["cutoff"]);updates=[];reports=[]
    for s in SPECS:
        c,i,code=s["c"],s["i"],s["code"]
        try:
            old=current["macro"][c][i];need(data["macro"][c][i]==old and (c,i) not in linked,"independent source identity")
            need((old["label"],old["unit"],old["frequency"],old.get("source_series_id"),old.get("engine_series_id"),old["source_url"])==(s["label"],s["unit"],"quarterly",s["source_id"],s["engine"],s["source"]),"site definition")
            ev=p["rows"][code];need(ev["status"]=="ACQUIRED" and ev["code"]==code,"source unavailable")
            m=ev["meta"];need([m[k] for k in ("Series ID","Title","Source","Units","Seasonal Adjustment","Frequency")]==[code]+s["meta"],"publisher definition")
            survey_date(m,cutoff)
            raw=base64.b64decode(ev["csv_b64"],validate=True)
            need(sha(raw)==ev["source_sha256"] and re.fullmatch(r"[a-f0-9]{64}",ev["table_sha256"]),"receipt digest")
            eps=Decimal("1e-8" if code=="CLV10MNACB1GQSCAEA20Q" else "1e-12")
            need(ev["table_overlap"]>=s["n"] and Decimal(ev["table_max_abs"])<=eps,"dual-format evidence")
            a=history(old);b=transform(csv_values(raw,code),a,s["mode"])
            lo,hi=min(a),max(a);need(len(a)>=s["n"] and set(a)=={d for d in b if lo<=d<=hi},"full period coverage")
            need(ending(hi,"quarterly")<=cutoff,"future observation")
            maxdiff=max(abs(a[d]-b[d]) for d in a)
            revised_pair=False
            revised_cad=False
            if c=="EUR" and i in GDP_EDITION and maxdiff>Decimal(s["tol"]):
                previous,edition,different=GDP_EDITION[i]
                need(fingerprint(a)==previous and fingerprint({k:b[k] for k in b if k>=min(a)})==edition and ev["source_sha256"]==GDP_SHA and sum(abs(a[k]-b[k])>Decimal(s["tol"]) for k in a)==different,"unreviewed GDP edition")
                revised_pair=True
            elif c=="CAD" and i==31 and maxdiff>Decimal(s["tol"]):
                need(fingerprint(a)=="b26da37fe805cbbaa0cfbb59a6fc98b6b4901f26a1ef80a902f5eb7366637044" and fingerprint({k:b[k] for k in b if k>=min(a)})=="43e5c539e390f5402ca54c9b7b79c2530571e4d66fc79ece5d0e9d6b99ad262a" and ev["source_sha256"]=="64a369ad8b391f25570bafd16284d9afa25185b7a11ef0804f17988fa849296d" and sum(abs(a[k]-b[k])>Decimal(s["tol"]) for k in a)==14,"unreviewed Canadian consumption edition")
                revised_cad=True
            else:
                need(maxdiff<=Decimal(s["tol"]),"historical revision beyond reviewed precision")
            tail=sorted((d,v) for d,v in b.items() if d>hi and ending(d,"quarterly")<=cutoff)
            d=hi
            for k,v in tail:d=qnext(d);need(d==k,"missing intervening quarter")
            out=copy.deepcopy(old)
            if revised_pair:
                out["values"]=[float(round(b[d],s["digits"])) for d in a]
                out.update(last_value=out["values"][-1],observation_count=len(out["dates"]))
                need(all(abs(history(out)[d]-b[d])<=Decimal(s["tol"]) for d in a),"reviewed GDP roundtrip")
                out["staging_update_receipt"]={"status":"FRED_GDP_PAIR_REVIEWED","fred_id":code,"source_sha256":ev["source_sha256"],"table_sha256":ev["table_sha256"],"reviewed_run":49338450548,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(old[k]) for k in ("dates","values","last_date","last_value","observation_count")},"prior_staging_update_receipt":old.get("staging_update_receipt")}
                need(not tail,"reviewed edition excludes new periods")
                updates.append((c,i,out,{"currency":c,"site_index":i,"label":s["label"],"state":"REVISED","reason":"FRED_GDP_PAIR_REVIEWED","added":0,"revised":sum(x!=y for x,y in zip(old["values"],out["values"]))}))
            elif revised_cad:
                out["values"]=[float(round(b[d],s["digits"])) for d in a]+[float(round(v,s["digits"])) for d,v in tail]
                out["dates"] += [fmt(d,old["last_date"]) for d,v in tail]
                out.update(last_value=out["values"][-1],last_date=out["dates"][-1],observation_count=len(out["dates"]))
                need(all(abs(v-b[d])<=Decimal(s["tol"]) for d,v in history(out).items()),"reviewed Canada roundtrip")
                out["staging_update_receipt"]={"status":"FRED_CAD_CONSUMPTION_REVIEWED","fred_id":code,"source_sha256":ev["source_sha256"],"table_sha256":ev["table_sha256"],"reviewed_run":49800207060,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(old[k]) for k in ("dates","values","last_date","last_value","observation_count")},"prior_staging_update_receipt":old.get("staging_update_receipt")}
                updates.append((c,i,out,{"currency":c,"site_index":i,"label":s["label"],"state":"REVISED","reason":"FRED_CAD_CONSUMPTION_REVIEWED","added":len(tail),"revised":sum(x!=y for x,y in zip(old["values"],out["values"]))}))
            elif tail:
                out["dates"] += [fmt(d,old["last_date"]) for d,v in tail]
                out["values"] += [float(round(v,s["digits"])) for d,v in tail]
                out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                # NZ unemployment is exact at its published one decimal; retain exact source if not rounded.
                need(all(abs(history(out)[d]-v)<=Decimal(s["tol"]) for d,v in tail) and list(history(out).items())[:len(a)]==list(a.items()),"append precision and preservation")
                out["staging_update_receipt"]={"status":"FRED_PRECISION_VERIFIED","fred_id":code,"source_sha256":ev["source_sha256"],"table_sha256":ev["table_sha256"],"tolerance":s["tol"],"transform":s["mode"],"added":len(tail),"first_release_PIT_certified":False,"prior_staging_update_receipt":old.get("staging_update_receipt")}
                updates.append((c,i,out,{"currency":c,"site_index":i,"label":s["label"],"state":"APPENDED","reason":"FRED_PRECISION_VERIFIED","added":len(tail)}))
            reports.append({"c":c,"i":i,"code":code,"status":"REVISED_VERIFIED" if revised_pair or revised_cad else ("APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD"),"added":len(tail),"revised":sum(x!=y for x,y in zip(old["values"],out["values"])) if revised_pair or revised_cad else 0,"overlap":len(a),"max_abs_difference":str(maxdiff)})
        except Exception as e:reports.append({"c":c,"i":i,"code":code,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    pair=[r for r in reports if r["c"]=="EUR"]
    if any(r["status"]=="BLOCKED_REVIEW" for r in pair) or len({r["added"] for r in pair})!=1 or len({r["status"]=="REVISED_VERIFIED" for r in pair})!=1:
        updates=[x for x in updates if x[0]!="EUR"]
        for r in pair:r.update(status="BLOCKED_REVIEW",added=0,reason="paired GDP level/growth atomic guard")
    rows=[]
    for c,i,out,r in updates:data["macro"][c][i]=out;rows.append(r)
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    r=json.loads(a.receipt.read_text());r["fred_precision_v1"]=acquire(date.today());a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2))
if __name__=="__main__":main()
