"""Read-only comparison of exact archived ABS vintages against latest official editions.
Never overwrite histories; never assume a changed index is merely a rebase."""
from collections import Counter,defaultdict
from decimal import Decimal
from io import BytesIO
from openpyxl import load_workbook
from validation.visual28_guarded_append_v1 import need,digest
from validation.visual28_abs_inventory_v1 import inventory,metadata,scan,fetch,archive,norm
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
PINNED=set("A2304151T A2304157F A2304183K A2304187V A2303944X A2718577A A2718603V A2718594C A2302939L A2716040R A2716043W A2716046C A2716055F A2716059R A2716060X A2716061A A2716062C A2716063F A2716068T A2716069V A2716070C A2716071F A2716072J A2716073K A2716074L A2716075R A2716076T A2716077V A3605670A A3605672F A83722606A A2716600A A2716601C A2716610F A2298671X A2298672A".split())
def vals(x,f,factor):
    out={}
    for d,v in x["values"]:
        if isinstance(v,str) and v.strip().lower() in ("","..","-","na","n.p."):continue
        need(type(v) in (float,int),"ABS nonnumeric value")
        if f=="Q":need(d.month in (3,6,9,12),"ABS quarter date")
        k=d.strftime("%Y-%m") if f=="M" else f"{d.year}-Q{(d.month-1)//3+1}"
        q=Decimal(str(v))*factor
        need(k not in out and q.is_finite(),"ABS unique finite date")
        out[k]=q
    return out
def identity(x):
    return tuple(norm(x[k]) for k in ("title","unit","type","frequency"))
def read_old(url,entries):
    raw,h=get(url)
    wb=load_workbook(BytesIO(raw),read_only=True,data_only=True)
    try:return h,scan(wb,entries)
    finally:wb.close()
def review(data,cutoff):
    groups,_=inventory(data);reports=[];pages={};cohorts=0;overlays=[]
    for (root,name),entries in groups.items():
        entries=[(i,s) for i,s in entries if s["source_series_id"] in PINNED]
        if not entries:continue
        cohorts+=1
        wb=None
        try:
            src,h,ph,wb=fetch(root,name,pages);current=scan(wb,entries);error=None
        except Exception as e:current={};error=str(e)[:250]
        finally:
            if wb is not None:wb.close()
        by_old=defaultdict(list)
        for i,s in entries:by_old[s["source_url"]].append((i,s))
        for url,old_entries in by_old.items():
            try:
                need(archive(url)==(root,name),"archived workbook route")
                old_hash,old=read_old(url,old_entries);old_error=None
            except Exception as e:old={};old_error=str(e)[:250]
            for i,s in old_entries:
                code=s["source_series_id"]
                r={"site_index":i,"source_series_id":code,"label":s["label"],"old_url":url,"archive":name,"added":0}
                try:
                    need(error is None,error or "current unavailable")
                    need(old_error is None,old_error or "old unavailable")
                    p,factor=metadata(s)
                    expected=p.get("sha256") if "sha256" in p else p["source_files"][0]["sha256"]
                    need(digest(expected),"old archived fingerprint missing")
                    r.update(old_sha256=old_hash,expected_old_sha256=expected,current_sha256=h,current_url=src,release_page_sha256=ph)
                    need(old_hash==expected,"old workbook hash differs from pinned archive")
                    need(len(old.get(code,[]))==len(current.get(code,[]))==1,"publisher column identity")
                    a,b=old[code][0],current[code][0]
                    need(identity(a)==identity(b) and a["sheet"]==b["sheet"],"publisher definition changed")
                    f={"monthly":"M","quarterly":"Q"}[s["frequency"]]
                    z=history(s,f);v=vals(a,f,factor);w=vals(b,f,factor)
                    lo,hi=min(z),max(z)
                    previous={k:q for k,q in v.items() if lo<=k<=hi}
                    revised={k:q for k,q in w.items() if lo<=k<=hi}
                    common=sorted(set(z)&set(revised));changes=[k for k in common if z[k]!=revised[k]]
                    tail=sorted(k for k in w if k>hi and ending(k,f)<=cutoff)
                    r.update(old_exact=(previous==z),old_overlap=len(set(previous)&set(z)),old_different=sum(previous[k]!=z[k] for k in set(previous)&set(z)),old_missing=len(set(z)-set(previous)),current_overlap=len(common),current_different=len(changes),current_missing=len(set(z)-set(revised)),current_extra=len(set(revised)-set(z)),new_periods=tail)
                    need(previous==z and len(z)>=20,"canonical not reproduced from original")
                    need(set(revised)==set(z),"current vintage incomplete overlap")
                    r["examples"]=[{"period":k,"old":str(z[k]),"current":str(revised[k])} for k in changes[-3:]]
                    r["new_values"]=[{"period":k,"value":str(w[k])} for k in tail]
                    r["max_abs_change"]=str(max((abs(revised[k]-z[k]) for k in common),default=Decimal(0)))
                    if norm(a["unit"])=="index numbers":
                        ratios=[revised[k]/z[k] for k in common if z[k]!=0]
                        if ratios:r["ratio_min"],r["ratio_max"]=str(min(ratios)),str(max(ratios))
                        r["status"]="INDEX_VINTAGE_CHANGE_REVIEW" if changes else "EXACT_MATCH"
                    else:
                        r["status"]="OFFICIAL_VINTAGE_REVISION_VERIFIED" if changes else "EXACT_MATCH"
                        need(not any(k>hi and ending(k,f)>cutoff for k in w),"future source observation")
                        keys=sorted(z)+tail
                        dates=list(s["dates"])+[format_period(k,f,s["last_date"]) for k in tail]
                        values=[float(w[k]) for k in keys]
                        test=dict(s,dates=dates,values=values,last_date=dates[-1],last_value=values[-1],observation_count=len(dates))
                        need(history(test,f)=={k:w[k] for k in keys},"vintage overlay numeric roundtrip")
                        overlays.append({"currency":"AUD","site_index":i,"source_series_id":code,"label":s["label"],"unit":s["unit"],"frequency":s["frequency"],"original_dates":list(s["dates"]),"original_values":list(s["values"]),"original_source_sha256":old_hash,"revised_dates":dates,"revised_values":values,"current_source_sha256":h,"current_source_url":src,"observed_as_of":cutoff.isoformat(),"first_release_PIT_certified":False,"revisions":[{"period":k,"old":str(z[k]),"current":str(w[k])} for k in changes],"added":len(tail)})
                except Exception as e:r.update(status="BLOCKED_VINTAGE_REVIEW",reason=str(e)[:250])
                reports.append(r)
    need(cohorts==5 and len(reports)==36 and {r["source_series_id"] for r in reports}==PINNED,"ABS vintage cohort conservation")
    need(len(overlays)==sum(r["status"] in ("OFFICIAL_VINTAGE_REVISION_VERIFIED","EXACT_MATCH") for r in reports),"ABS overlay conservation")
    return {"publication":False,"new_admissions":0,"archives":cohorts,"statuses":dict(Counter(r["status"] for r in reports)),"rows":reports,"revision_overlays":overlays,"overlay_new_observations":sum(x["added"] for x in overlays)}
