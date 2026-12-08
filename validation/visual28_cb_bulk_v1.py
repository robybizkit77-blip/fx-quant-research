"""Grouped official central-bank review. No admissions; retain exact source and overlap evidence."""
import json,re,csv,io
from collections import Counter,defaultdict
from decimal import Decimal
from urllib.parse import urlencode
from datetime import date
from validation.visual28_guarded_append_v1 import need,digest
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending
from validation.visual28_japan_family_v1 import metadata
from validation.visual28_canada_family_v1 import qperiod
def compare(s,values,f,cutoff,r,minimum=20):
    a=history(s,f);lo,hi=min(a),max(a);b={k:v for k,v in values.items() if lo<=k<=hi};common=set(a)&set(b)
    r.update(overlap=len(common),different=sum(a[k]!=b[k] for k in common),missing_source=len(set(a)-set(b)),extra_source=len(set(b)-set(a)),prospective_new=sum(k>hi and ending(k,f)<=cutoff for k in values))
    r["status"]="READ_ONLY_EXACT_MATCH" if len(common)>=minimum and a==b else "HISTORY_REVIEW"
def review(data,cutoff):
    reports=[];groups=defaultdict(list)
    for i in [69,71,77,78,79,80,81,82,83,84,85,86,87,88,89,90,91]:
        s=data["macro"]["JPY"][i];p=s["current_vintage_provenance"]
        need(not s.get("engine_series_id") and p["status"]=="OFFICIAL_CSV_VERIFIED_CURRENT_VINTAGE_NOT_PIT" and p["source_series_id"]==s["source_series_id"] and digest(p["sha256"]),"BoJ archive identity")
        db,code=s["source_series_id"].split("'");groups[db].append((i,s,p,code))
    for db,entries in groups.items():
        # BoJ API accepts comma-separated series codes, up to 10 per request.
        for start in range(0,len(entries),5):
            batch=entries[start:start+5];codes=[x[3] for x in batch]
            try:
                lo=min(min(history(s,"M")) for i,s,p,c in batch)
                url="https://www.stat-search.boj.or.jp/api/v1/getDataCode?"+urlencode({"format":"json","lang":"en","db":db,"startDate":lo.replace("-",""),"endDate":cutoff.strftime("%Y%m"),"code":",".join(codes)})
                raw,h=get(url);j=json.loads(raw);need(str(j.get("STATUS"))=="200" and j.get("NEXTPOSITION") in (None,""),"BoJ response status")
                rows=j["RESULTSET"];need(len(rows)==len(codes),"BoJ batch response count");err=None
            except Exception as e:err=str(e)[:250]
            for i,s,p,c in batch:
                r={"currency":"JPY","site_index":i,"label":s["label"],"source_series_id":s["source_series_id"],"added":0}
                try:
                    need(err is None,err or "BoJ unavailable")
                    hits=[x for x in rows if str(x.get("SERIES_CODE","")).split("'")[-1]==c];need(len(hits)==1,"BoJ exact code")
                    x=hits[0]
                    need(x["SERIES_CODE"]==c and x["NAME_OF_TIME_SERIES"]==p["definition"] and x["FREQUENCY"]=="MONTHLY","BoJ definition")
                    unit=" ".join(str(x["UNIT"]).casefold().split())
                    expected=p["source_unit"].casefold()
                    aliases={"100 million yen":{"100 million yen","hundred million yen","hundreds of millions of yen","100 millions of yen","100 millions yen"},"percent per annum":{"percent per annum","% per annum","percent per year"},"%":{"%","percent"}}
                    need(unit in aliases[expected],"BoJ source unit "+unit)
                    factor={"identity":Decimal(1),"100 million yen / 10":Decimal("0.1")}[p["transform"]]
                    v=x["VALUES"];need(len(v["SURVEY_DATES"])==len(v["VALUES"]),"BoJ array size")
                    values={}
                    for d,q in zip(v["SURVEY_DATES"],v["VALUES"]):
                        if q in (None,"","NA","--"):continue
                        d=str(d);need(re.fullmatch(r"\d{6}",d)!=None,"BoJ date")
                        k=d[:4]+"-"+d[4:];z=Decimal(str(q))*factor;need(k not in values and z.is_finite(),"BoJ unique finite");values[k]=z
                    r.update(source_sha256=h,source_url=url,source_unit=p["source_unit"],conversion=str(factor));compare(s,values,"M",cutoff,r)
                except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
                reports.append(r)
    url="https://www.bankofcanada.ca/valet/observations/group/Business_Outlook_Survey/json"
    try:raw,h=get(url);j=json.loads(raw);err=None
    except Exception as e:err=str(e)[:250]
    for i,c in [(36,"FSI"),(37,"FUTURESALES"),(38,"INVESTMACHEQUIP"),(39,"EMPLOY")]:
        s=data["macro"]["CAD"][i];r={"currency":"CAD","site_index":i,"label":s["label"],"source_series_id":c,"added":0}
        try:
            need(err is None,err or "BoC unavailable")
            p=s["external_sync_route"];need(s["source_series_id"]==p["source_series_id"]==c and url in p["official_release_urls"] and p["stored_history_validation"]["homogeneous_latest_vintage_verified"],"BoC archived identity")
            meta=j["seriesDetail"][c];values={}
            for z in j["observations"]:
                v=z.get(c,{}).get("v")
                if v in ("",None):continue
                k=qperiod(z["d"],"Q");q=Decimal(v);need(k not in values and q.is_finite(),"BoC unique finite");values[k]=q
            r.update(source_sha256=h,source_url=url,source_metadata=meta);compare(s,values,"Q",cutoff,r,minimum=14)
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    for cube,indices,f,dims in [("snbmonagg",range(79,83),"M",["D0","D1"]),("bopoverq",range(147,155),"Q",["D0"])]:
        entries=[(i,data["macro"]["CHF"][i]) for i in indices]
        try:
            codes=[s["source_series_id"].split("/")[-2:] if cube=="snbmonagg" else [s["source_series_id"].split(":")[-1]] for i,s in entries]
            selector=",".join(d+"("+",".join(sorted(set(x[n] for x in codes)))+")" for n,d in enumerate(dims))
            lo=min(min(history(s,f)) for i,s in entries)
            url="https://data.snb.ch/api/cube/"+cube+"/data/csv/en?"+urlencode({"dimSel":selector,"fromDate":lo,"toDate":cutoff.strftime("%Y-%m") if f=="M" else str(cutoff.year)+"-Q"+str((cutoff.month-1)//3+1)})
            raw,h=get(url);table=list(csv.reader(io.StringIO(raw.decode("utf-8-sig")),delimiter=";"))
            heads=[n for n,x in enumerate(table) if set(["Date","Value"]+dims)<=set(x)];need(len(heads)==1,"SNB CSV header");n=heads[0]
            vals=[dict(zip(table[n],x)) for x in table[n+1:] if x and any(x)];err=None
        except Exception as e:err=str(e)[:250]
        for i,s in entries:
            r={"currency":"CHF","site_index":i,"label":s["label"],"source_series_id":s["source_series_id"],"added":0}
            try:
                need(err is None,err or "SNB unavailable")
                p=s["current_vintage_provenance"];code=s["source_series_id"].split("/")[-2:] if cube=="snbmonagg" else [s["source_series_id"].split(":")[-1]]
                need(digest(p.get("sha256") or p.get("file_sha256")) and (p.get("source_series_id")==s["source_series_id"] or p.get("dimension_key")==code[0]),"SNB archive identity")
                values={}
                for x in vals:
                    if any(x.get(d)!=v for d,v in zip(dims,code)):continue
                    k=x["Date"];v=x["Value"]
                    if v in ("","-","NA"):continue
                    q=Decimal(v);need(k not in values and q.is_finite(),"SNB unique finite");values[k]=q
                r.update(source_url=url,source_sha256=h,dimensions=dict(zip(dims,code)),source_unit_review=True);compare(s,values,f,cutoff,r)
            except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
            reports.append(r)
    need(len(reports)==33,"central bank cohort conservation")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in reports)),"rows":reports}
