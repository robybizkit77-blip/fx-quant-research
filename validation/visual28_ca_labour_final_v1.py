"""StatCan unemployment and average hourly wage growth with exact overlap."""
import copy,json
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from validation.visual28_continuity_v1 import need
from validation.visual28_reviewed_dec18_vintages_v1 import approved,preserve
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period,period
from validation.visual28_statcan_direct_bulk_v1 import fetch,coord
SPECS={
1:{"vector":1446870181,"cube":20100067,"coordinate":"1.1.2.0.0.0.0.0.0.0","uom":81,"scalar":6,"title":"Canada;Retail trade;Retail sales Chained Fisher volume index (scaled to equal 100 in 2017)","label":"Retail volume"},
6:{"vector":2062815,"cube":14100287,"coordinate":"1.7.1.1.1.1.0.0.0.0","uom":239,"title":"Canada;Unemployment rate;Total - Gender;15 years and over;Estimate;Seasonally adjusted","label":"Disoccupazione"},
26:{"vector":2132579,"cube":14100063,"coordinate":"1.2.1.1.1.1.0.0.0.0","uom":75,"title":"Canada;Average hourly wage rate;Both full- and part-time employees;Total employees, all industries;Total - Gender;15 years and over","label":"Salari orari medi · crescita annua"}}
STATUS="STATCAN_LABOUR_EXACT_VERIFIED"
def acquire(d,cutoff):
    rows={};group=[(p["vector"],len(d["macro"]["CAD"][i]["dates"])+24) for i,p in SPECS.items()]
    for i,p in SPECS.items():
        try:
            a,m,h,mh,err=fetch([next(x for x in group if x[0]==p["vector"])])[p["vector"]];need(err is None and a and m,err or "missing vector")
            rows[str(i)]={"a":a,"m":m,"sha":h,"meta_sha":mh}
        except Exception as e:rows[str(i)]={"error":str(e)[:250]}
    def enc(v):
        if isinstance(v,Decimal) and v.is_finite():return str(v)
        raise TypeError("receipt type")
    return json.loads(json.dumps({"cutoff":cutoff.isoformat(),"rows":rows},default=enc,allow_nan=False))
def promote(d,current,receipt,linked):
    ev=receipt.get("ca_labour_final_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for i,p in SPECS.items():
        try:
            s=current["macro"]["CAD"][i];need(s==d["macro"]["CAD"][i] and ("CAD",i) not in linked,"independent scope")
            need(s["label"]==p["label"] and s["frequency"]=="monthly","site identity")
            if i==6:need(s.get("source_series_id")=="LRUNTTTTCAM156S" and s.get("engine_series_id")=="CA_UNEMP_RATE_history_value","source identity")
            elif i==1:need(s.get("engine_series_id")=="CA_RETAIL_VOLUME_history_value" and s["unit"]=="million chained 2017 CAD SA","retail volume in millions; official table 20-10-0067-01, release 2026-11-20")
            else:need(s["external_sync_route"]["stored_history_validation"]["table_reference"].endswith("14-10-0063-01"),"wage source definition")
            r=ev["rows"][str(i)];a,m=r["a"],r["m"]
            need(all(int(x["vectorId"])==p["vector"] and int(x["productId"])==p["cube"] and coord(x["coordinate"])==coord(p["coordinate"]) for x in (a,m)),"vector identity")
            need(m["SeriesTitleEn"]==p["title"] and int(m["frequencyCode"])==6 and int(m["scalarFactorCode"])==p.get("scalar",0) and int(m["memberUomCode"])==p["uom"] and int(m["terminated"])==0,"metadata")
            z={}
            for x in a["vectorDataPoint"]:
                if x.get("value") is None:continue
                k=period(x["refPer"],"M");q=Decimal(str(x["value"]))
                need(k not in z and q.is_finite() and int(x["frequencyCode"])==6 and int(x["scalarFactorCode"])==p.get("scalar",0) and int(x.get("securityLevelCode",0))==0,"observation identity")
                z[k]=q
            if i==26:
                w={}
                for k,q in z.items():
                    prev=f"{int(k[:4])-1:04d}"+k[4:]
                    if prev in z and z[prev]>0:w[k]=((q/z[prev]-1)*100).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP)
                z=w
            old=history(s,"M");z={k:q for k,q in z.items() if k>=min(old) and ending(k,"M")<=cutoff}
            overlap={k:q for k,q in z.items() if k<=max(old)};need(set(overlap)==set(old),"complete overlap")
            delta=[k for k in old if old[k]!=overlap[k]]
            if delta:
                need(i==1,"revised release requires review")
                approved("ca_labour_final:1",old,z,{"sha":r["sha"],"meta_sha":r["meta_sha"]})
            tail=sorted(k for k in z if k>max(old));ordinal=lambda k:int(k[:4])*12+int(k[-2:])
            need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(old)]+tail,tail)),"month continuity")
            if tail or delta:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"]=[float(z[k]) for k in sorted(z)]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,"M")==z,"roundtrip")
                out["staging_update_receipt"]={"status":STATUS,"as_of":ev["cutoff"],"vector":p["vector"],"source_sha256":r["sha"],"metadata_sha256":r["meta_sha"],"first_release_PIT_certified":False,"added":len(tail),"prior_staging_update_receipt":s.get("staging_update_receipt")}
                if delta:out["staging_update_receipt"].update(preserve(s),revised=len(delta))
                d["macro"]["CAD"][i]=out;rows.append({"currency":"CAD","site_index":i,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if tail or delta else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(old),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
