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
def review(data,cutoff):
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
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        rows.append(r)
    need(len(rows)==9,"derived cohort")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows}
