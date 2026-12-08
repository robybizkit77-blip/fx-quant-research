"""Read-only derived Australian national accounts and credit spreads.
No formula fitting; report both unrounded and standard one-decimal rates.
"""
from collections import Counter,defaultdict
from decimal import Decimal,ROUND_HALF_UP,ROUND_HALF_EVEN
from validation.visual28_guarded_append_v1 import need,digest
from validation.visual28_abs_inventory_v1 import archive,fetch,scan,norm
from validation.visual28_abs_vintage_review_v1 import vals
from validation.visual28_eurostat_direct_bulk_v1 import history,ending
from validation.visual28_rba_direct_review_v1 import load,period

ABS={27:("A2304110W",1),28:("A2304081W",1),85:("A2304402X",4),86:("A2304081W",4),87:("A2302939L",4),88:("A124797535F",1),89:("A124797536J",1)}
RBA={132:("FNFYBBB3M","FNFYA3M"),133:("FNFYBBB5M","FNFYA5M")}
def compare(s,v,f,r):
    a=history(s,f);b={d:q for d,q in v.items() if min(a)<=d<=max(a)};common=set(a)&set(b)
    r.update(site_unit=s.get("unit"),site_precision_max=max((-q.as_tuple().exponent for q in a.values()),default=0),six_decimal_differences=sum(a[d]!=b[d].quantize(Decimal("0.000001"),rounding=ROUND_HALF_EVEN) for d in common),overlap=len(common),different=sum(a[d]!=b[d] for d in common),missing_source=len(set(a)-set(b)),extra_source=len(set(b)-set(a)),max_abs_difference=str(max((abs(a[d]-b[d]) for d in common),default=Decimal(0))),one_decimal_differences=sum(a[d]!=b[d].quantize(Decimal("0.1"),rounding=ROUND_HALF_UP) for d in common),status="READ_ONLY_EXACT_MATCH_METADATA_REVIEW" if len(common)>=20 and a==b else "HISTORY_REVIEW")
def review(data,cutoff,admit=None):
    rows=[];pages={};groups=defaultdict(list)
    for i,(code,lag) in ABS.items():
        s=data["macro"]["AUD"][i];r={"currency":"AUD","site_index":i,"label":s["label"],"source_series_id":s.get("source_series_id"),"added":0}
        try:
            need(s["source_series_id"]=="DERIVED_"+code+("_QoQ" if lag==1 else "_YoY") and s["frequency"]=="quarterly","pinned derived formula")
            groups[archive(s["source_url"])].append((i,s,code,lag,r))
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250]);rows.append(r)
    for (root,name),entries in groups.items():
        wb=None
        try:
            url,h,ph,wb=fetch(root,name,pages);found=scan(wb,[(i,{"source_series_id":code}) for i,s,code,lag,r in entries]);err=None
        except Exception as e:found={};err=str(e)[:250]
        finally:
            if wb is not None:wb.close()
        for i,s,code,lag,r in entries:
            try:
                need(err is None,err or "ABS unavailable");need(len(found[code])==1,"unique ABS component")
                x=found[code][0];need(norm(x["frequency"])=="quarter","quarter frequency")
                v=vals(x,"Q",Decimal(1));out={}
                for d,q in v.items():
                    n=int(d[:4])*4+int(d[-1])-1-lag;prev=f"{n//4}-Q{n%4+1}"
                    if prev in v and v[prev]!=0 and ending(d,"Q")<=cutoff:out[d]=100*(q/v[prev]-1)
                r.update(source_sha256=h,source_url=url,release_page_sha256=ph,component=code,title=x["title"],unit=x["unit"],adjustment=x["type"],lag=lag,provenance=s.get("current_vintage_provenance"),prospective_new=sum(d>max(history(s,"Q")) for d in out))
                compare(s,out,"Q",r)
                if admit is not None and i in (85,88,89):admit(s,{d:q.quantize(Decimal("0.000001"),rounding=ROUND_HALF_EVEN) for d,q in out.items()},"Q",r)
            except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
            rows.append(r)
    cache={}
    for i,codes in RBA.items():
        s=data["macro"]["AUD"][i];r={"currency":"AUD","site_index":i,"label":s["label"],"source_series_id":s.get("source_series_id"),"added":0}
        try:
            need(s["source_series_id"]=="DERIVED_"+"_".join(codes) and s["frequency"]=="monthly","pinned credit spread")
            url=s["source_url"];need(url.startswith("https://www.rba.gov.au/statistics/tables/csv/"),"RBA official route")
            if url not in cache:cache[url]=load(url)
            h,ids,m,table=cache[url];js=[ids.index(c) for c in codes];need(all(ids.count(c)==1 for c in codes),"RBA component identity")
            need(all(norm(m["frequency"][j])=="monthly" for j in js),"RBA component frequency")
            need(m["units"][js[0]]==m["units"][js[1]],"RBA component units")
            v={}
            for row in table:
                if not row or len(row)<=max(js) or not row[0].strip() or any(row[j].strip().lower() in ("","-","na","n/a",".","..") for j in js):continue
                d=period(row[0].strip(),"M");q=Decimal(row[js[0]])-Decimal(row[js[1]])
                need(q.is_finite() and d not in v,"RBA unique observation")
                if ending(d,"M")<=cutoff:v[d]=q
            r.update(source_sha256=h,source_url=url,components=list(codes),titles=[m["title"][j] for j in js],unit=m["units"][js[0]],provenance=s.get("current_vintage_provenance"),prospective_new=sum(d>max(history(s,"M")) for d in v))
            compare(s,v,"M",r)
            # Yield percentage points to basis points: 1 pp = 100 bp.
            # Diagnostic only, never infer target units from numerical fit.
            a=history(s,"M");scaled={d:q*100 for d,q in v.items() if min(a)<=d<=max(a)};common=set(a)&set(scaled)
            r.update(bps_differences=sum(a[d]!=scaled[d] for d in common),bps_six_decimal_differences=sum(a[d]!=scaled[d].quantize(Decimal("0.000001"),rounding=ROUND_HALF_EVEN) for d in common),bps_max_abs_difference=str(max((abs(a[d]-scaled[d]) for d in common),default=Decimal(0))))
            if admit is not None:admit(s,{d:q*100 for d,q in v.items()},"M",r)
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        rows.append(r)
    need(len(rows)==9,"derived cohort")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows}

# Source definitions and formula precision independently reviewed in run 48133818604.
PINS={
 85:("PIL reale YoY","% YoY SA",265,"GROSS DOMESTIC PRODUCT ;"),
 88:("CAPEX reale costruzioni QoQ","% QoQ SA",156,"Actual Expenditure ;  Total (State) ;  Buildings and Structures ;  Chain Volume Measures ;  Total, including Education and Health ;"),
 89:("CAPEX reale macchinari e attrezzature QoQ","% QoQ SA",156,"Actual Expenditure ;  Total (State) ;  Equipment, Plant and Machinery ;  Chain Volume Measures ;  Total, including Education and Health ;"),
 132:("Differenziale rendimento corporate BBB–A · target 3Y","Punti base",262,"3"),
 133:("Differenziale rendimento corporate BBB–A · target 5Y","Punti base",262,"5")
}
def extend(raw,candidate,cutoff):
    import copy,json
    from validation.visual28_guarded_append_v1 import PAT,snapshot,SHARED_REGISTRY,verify_shared_registry
    from validation.visual28_eurostat_direct_bulk_v1 import format_period
    data=snapshot(candidate);original=copy.deepcopy(data);registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    def admit(s,values,f,r):
        i=r["site_index"];label,unit,n,title=PINS[i];p=s["current_vintage_provenance"]
        need((s["label"],s["unit"])==(label,unit) and s.get("context_only") is True and not s.get("latest_only") and not s.get("engine_series_id"),"derived site contract")
        need(p["status"]=="CURRENT_ARCHIVE_NOT_POINT_IN_TIME" and p["automatic_sync_approved"] is False and digest(r["source_sha256"]),"derived provenance")
        need(not any(link["c"]=="AUD" and all(s.get(k)==v for k,v in link["macro_identity"].items()) for link in registry),"derived linked row")
        if f=="Q":
            code,lag=ABS[i]
            need(p["source_series_ids"]==[code] and p["definition"]==[title] and r["title"]==title and p["source_unit"]==["$ Millions"] and r["unit"]=="$ Millions" and norm(r["adjustment"])=="seasonally adjusted" and digest(p["sha256"]),"ABS component definition")
            need(p["transformation"]==("YoY: 100*(X_t/X_t-k-1) dai livelli SA" if lag==4 else "QoQ: 100*(X_t/X_t-k-1) dai livelli SA"),"ABS formula")
            need(r["six_decimal_differences"]==0,"ABS exact stored precision")
        else:
            codes=RBA[i];need(p["source_series_ids"]==list(codes) and p["derived"] is True and p["definition"]=="Differenza BBB meno A per tenor obiettivo; non spread su governativi." and r["unit"]=="Per cent" and digest(p["source_files"][0]["sha256"]),"RBA formula provenance")
            need(r["titles"]==["Non-financial corporate BBB-rated bonds – Yield – "+title+" year target tenor","Non-financial corporate A-rated bonds – Yield – "+title+" year target tenor"] and r["bps_differences"]==0,"RBA exact basis points")
        a=history(s,f);hi=max(a)
        need(len(a)>=n and a=={d:q for d,q in values.items() if min(a)<=d<=hi} and ending(hi,f)<=cutoff,"full exact transformed history")
        tail=sorted((d,q) for d,q in values.items() if d>hi and ending(d,f)<=cutoff)
        if not tail:r["status"]="DIRECT_CONTRACT_MATCH_NO_TAIL";return
        out=copy.deepcopy(s);out["dates"] += [format_period(d,f,s["last_date"]) for d,q in tail];out["values"] += [float(q) for d,q in tail]
        out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
        need(history(out,f)==a|dict(tail),"derived roundtrip")
        r.update(status="DIRECT_APPEND_TESTED",added=len(tail),first_release_PIT_certified=False,observed_as_of=cutoff.isoformat())
        out["staging_update_receipt"]=copy.deepcopy(r);data["macro"]["AUD"][i]=out
    rows=review(data,cutoff,admit)["rows"]
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(count(data)-count(original)==sum(r["added"] for r in rows),"derived conservation")
    need(verify_shared_registry(raw,data)==46,"derived registry")
    if data!=original:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"derived HTML")
    return candidate,rows
