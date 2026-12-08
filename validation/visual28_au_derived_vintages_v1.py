"""Reproduce the original and revised ABS derived vintages independently."""
from collections import Counter,defaultdict
from decimal import Decimal,ROUND_HALF_EVEN
from validation.visual28_guarded_append_v1 import need,digest,snapshot
from validation.visual28_abs_inventory_v1 import archive,fetch,scan,norm
from validation.visual28_abs_vintage_review_v1 import read_old,identity,vals
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_revision_policy_v1 import apply
PINS={
27:("A2304110W",1,"Investimenti fissi lordi reali · crescita trimestrale","% QoQ, SA","All sectors ;  Gross fixed capital formation ;",267),
28:("A2304081W",1,"Consumi privati reali · crescita trimestrale (conti nazionali)","% QoQ, SA","Households ;  Final consumption expenditure ;",267),
86:("A2304081W",4,"Consumi reali famiglie YoY","% YoY SA","Households ;  Final consumption expenditure ;",264),
87:("A2302939L",4,"Reddito disponibile lordo famiglie nominale YoY","% YoY SA","GROSS DISPOSABLE INCOME ;",264)}
def derive(x,lag,cutoff):
    v=vals(x,"Q",Decimal(1));out={}
    for d,q in v.items():
        n=int(d[:4])*4+int(d[-1])-1-lag;prev=f"{n//4}-Q{n%4+1}"
        if prev in v and v[prev]!=0 and ending(d,"Q")<=cutoff:
            out[d]=(100*(q/v[prev]-1)).quantize(Decimal("0.000001"),rounding=ROUND_HALF_EVEN)
    return out
def collect(data,cutoff):
    rows=[];overlays=[];pages={};groups=defaultdict(list)
    for i,(code,lag,label,unit,title,minimum) in PINS.items():
        s=data["macro"]["AUD"][i];r={"currency":"AUD","site_index":i,"label":label,"source_series_id":s.get("source_series_id"),"added":0}
        try:
            p=s["current_vintage_provenance"]
            need((s["label"],s["unit"],s["frequency"],s["source_series_id"])==(label,unit,"quarterly","DERIVED_"+code+("_QoQ" if lag==1 else "_YoY")),"pinned site definition")
            need(p["source_series_ids"]==[code] and p["definition"]==[title] and p["source_unit"]==["$ Millions"] and p["status"]=="CURRENT_ARCHIVE_NOT_POINT_IN_TIME" and p["automatic_sync_approved"] is False and digest(p["sha256"]) and p["source_url"]==s["source_url"],"pinned provenance")
            need(p["transformation"]==("QoQ: 100*(X_t/X_t-1-1) dai livelli SA" if lag==1 else "YoY: 100*(X_t/X_t-k-1) dai livelli SA"),"pinned formula")
            groups[s["source_url"]].append((i,s,code,lag,title,minimum,r))
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250]);rows.append(r)
    for oldurl,entries in groups.items():
        wb=None
        try:
            root,name=archive(oldurl);requests=[(i,{"source_series_id":code}) for i,s,code,lag,title,minimum,r in entries]
            oldhash,old=read_old(oldurl,requests)
            url,h,ph,wb=fetch(root,name,pages);current=scan(wb,requests);err=None
        except Exception as e:err=str(e)[:250]
        finally:
            if wb is not None:wb.close()
        for i,s,code,lag,title,minimum,r in entries:
            try:
                need(err is None,err or "ABS vintage unavailable");p=s["current_vintage_provenance"]
                need(oldhash==p["sha256"] and digest(h),"original source fingerprint")
                need(len(old[code])==len(current[code])==1,"unique ABS component")
                x,y=old[code][0],current[code][0]
                need(identity(x)==identity(y) and x["sheet"]==y["sheet"]==p["sheet"] and x["title"]==title and x["unit"]=="$ Millions" and norm(x["type"])=="seasonally adjusted" and norm(x["frequency"])=="quarter","exact component definition")
                a=history(s,"Q");v=derive(x,lag,cutoff);w=derive(y,lag,cutoff);lo,hi=min(a),max(a)
                oldwindow={d:q for d,q in v.items() if lo<=d<=hi};window={d:q for d,q in w.items() if lo<=d<=hi}
                r.update(original_source_sha256=oldhash,current_source_sha256=h,old_overlap=len(set(a)&set(oldwindow)),old_different=sum(a[d]!=oldwindow[d] for d in set(a)&set(oldwindow)),current_overlap=len(set(a)&set(window)),current_different=sum(a[d]!=window[d] for d in set(a)&set(window)))
                need(len(a)>=minimum and oldwindow==a,"original formula history not reproduced")
                need(set(window)==set(a),"current full overlap")
                tail=sorted(d for d in w if d>hi and ending(d,"Q")<=cutoff)
                delta=[{"period":d,"old":str(a[d]),"current":str(w[d])} for d in sorted(a) if a[d]!=w[d]]
                dates=list(s["dates"])+[format_period(d,"Q",s["last_date"]) for d in tail];keys=sorted(a)+tail;values=[float(w[d]) for d in keys]
                test=dict(s,dates=dates,values=values,last_date=dates[-1],last_value=values[-1],observation_count=len(dates))
                need(history(test,"Q")=={d:w[d] for d in keys},"vintage roundtrip")
                overlays.append({"currency":"AUD","site_index":i,"source_series_id":s["source_series_id"],"label":s["label"],"unit":s["unit"],"frequency":s["frequency"],"original_dates":list(s["dates"]),"original_values":list(s["values"]),"original_source_sha256":oldhash,"revised_dates":dates,"revised_values":values,"current_source_sha256":h,"current_source_url":url,"observed_as_of":cutoff.isoformat(),"first_release_PIT_certified":False,"revisions":delta,"added":len(tail)})
                r.update(status="OFFICIAL_VINTAGE_REVISION_VERIFIED",revised=len(delta),prospective_new=len(tail))
            except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
            rows.append(r)
    need(len(rows)==4,"derived revision inventory")
    return rows,overlays
def review(data,cutoff):
    rows,overlays=collect(data,cutoff)
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows}
def extend(raw,candidate,cutoff):
    rows,overlays=collect(snapshot(raw),cutoff)
    candidate,receipts=apply(raw,candidate,overlays,cutoff)
    return candidate,receipts
