"""Direct StatCan dwelling permits and employment with reviewed revisions and exact overlap."""
import copy,json
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period,period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
from validation.visual28_statcan_direct_bulk_v1 import fetch,coord
SPECS=json.loads("[{\"i\":24,\"label\":\"Permessi residenziali · abitazioni autorizzate\",\"unit\":\"Number of units, SA\",\"linked\":false,\"metadata\":{\"vector\":1675217265,\"cube\":34100292,\"scalar\":0,\"title\":\"Canada;Total residential;Types of work, total;Number of dwelling-units created;Seasonally adjusted, current\",\"coordinate\":\"1.4.1.2.2.0.0.0.0.0\",\"metadata_sha\":\"6c6c9b0cd977c2dfdbdc8e6a550268a49f4fa0172c72b49f6000c66b4b665a8a\"},\"source_sha\":\"b0cabc6c88cb45e6c3bfe32ae20e070ce0ba1be80d91de42e175e1eb443a6671\",\"n\":93,\"overlap\":93,\"missing\":0,\"extra\":0,\"different\":2,\"max_abs_difference\":\"370.0\",\"examples\":[[\"2026-08\",\"25115\",\"25453.0\"],[\"2026-09\",\"22934\",\"22564.0\"]],\"tail\":[[\"2026-10\",\"25839.0\"]],\"added\":1,\"old\":\"7bafccd9c39ba304c58137185cf744db50563481369dd7a9c6816704f008389d\",\"current\":\"09de81f1465e3402969d4f024175d165ba9d2b690e574dddda17cb846a115aa4\"},{\"i\":7,\"label\":\"Occupazione\",\"unit\":\"thousand persons SA\",\"linked\":false,\"metadata\":{\"vector\":2062811,\"cube\":14100287,\"scalar\":3,\"title\":\"Canada;Employment;Total - Gender;15 years and over;Estimate;Seasonally adjusted\",\"coordinate\":\"1.3.1.1.1.1.0.0.0.0\",\"metadata_sha\":\"4af004944ac63937a7a4bd6a1a9efd32a1063d025d32fd1501efa09a2b22d4e4\"},\"source_sha\":\"bfe6b542127e53fe7f5a5d7b77a6721bd00a78aa4388ded38d0d8ae10d1b56dd\",\"n\":611,\"overlap\":611,\"missing\":0,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0.0\",\"examples\":[],\"tail\":[],\"added\":0,\"old\":\"08354a9ddd0cf47735becc58ad8110efb93c57fe582474838aacd97085463514\",\"current\":\"08354a9ddd0cf47735becc58ad8110efb93c57fe582474838aacd97085463514\"}]")
STATUS="STATCAN_RESIDUAL_HOUSING_LABOUR_VERIFIED"
def acquire(d,cutoff):
    rows={}
    for p in SPECS:
        i=p["i"];v=p["metadata"]["vector"];s=d["macro"]["CAD"][i]
        try:
            a,m,h,mh,err=fetch([(v,len(s["dates"])+24)])[v];need(err is None,err or "WDS unavailable")
            rows[str(i)]={"a":a,"m":m,"sha":h,"meta_sha":mh}
        except Exception as e:rows[str(i)]={"error":str(e)[:250]}
    # WDS parses JSON numbers as Decimal. Preserve their exact representation
    # in the shared acquisition receipt; promote() reconstructs Decimal(str(value)).
    def encode_decimal(value):
        if isinstance(value, Decimal) and value.is_finite():
            return str(value)
        raise TypeError("Unsupported or non-finite receipt value: " + type(value).__name__)
    return json.loads(json.dumps({"cutoff":cutoff.isoformat(),"rows":rows}, default=encode_decimal, allow_nan=False))
def promote(d,current,receipt,linked):
    ev=receipt.get("statcan_housing_labour_residual_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for p in SPECS:
        i=p["i"];spec=p["metadata"];v=spec["vector"];pid=spec["cube"];sc=spec["scalar"];uom={24:223,7:428}[i]
        try:
            s=current["macro"]["CAD"][i];need(d["macro"]["CAD"][i]==s and ("CAD",i) not in linked,"independent scope")
            need(s["label"]==p["label"] and s["unit"]==p["unit"] and s["frequency"]=="monthly","site identity")
            if i==24:need(s["current_vintage_provenance"]["vector"]=="v1675217265","archive identity")
            else:need(s["official_archive_extension"]["source_series_id"]=="v2062811","archive identity")
            r=ev["rows"][str(i)];a,m=r["a"],r["m"]
            need(all(int(x["vectorId"])==v and int(x["productId"])==pid and coord(x["coordinate"])==coord(spec["coordinate"]) for x in (a,m)),"vector identity")
            need(m["SeriesTitleEn"]==spec["title"] and int(m["frequencyCode"])==6 and int(m["scalarFactorCode"])==sc and int(m["memberUomCode"])==uom and int(m["terminated"])==0,"metadata unit")
            old=history(s,"M");z={}
            for x in a["vectorDataPoint"]:
                if x.get("value") is None:continue
                k=period(x["refPer"],"M");q=Decimal(str(x["value"]))
                need(int(x["frequencyCode"])==6 and int(x["scalarFactorCode"])==sc and int(x.get("securityLevelCode",0))==0 and q.is_finite() and k not in z,"observation identity")
                if min(old)<=k and ending(k,"M")<=cutoff:z[k]=q
            b={k:q for k,q in z.items() if k<=max(old)};need(set(old)==set(b),"complete overlap")
            delta=[k for k in old if old[k]!=b[k]];tail=sorted(k for k in z if k>max(old));prior=s.get("staging_update_receipt") or {}
            first=prior.get("status")!=STATUS
            if delta:
                need(i==24 and first and fingerprint(old)==p["old"] and fingerprint(z)==p["current"] and len(delta)==p["different"] and len(tail)==p["added"],"revision requires review")
            if delta or tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"]=[float(z[period(k,"M")]) for k in out["dates"]]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,"M")==z,"roundtrip")
                rec=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":49027639547,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
                rec.setdefault("events",[]).append({"as_of":cutoff.isoformat(),"vector":v,"source_sha256":r["sha"],"metadata_sha256":r["meta_sha"],"added":len(tail),"revised":len(delta)})
                out["staging_update_receipt"]=rec;d["macro"]["CAD"][i]=out
                rows.append({"currency":"CAD","site_index":i,"label":p["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if delta or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(old),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
