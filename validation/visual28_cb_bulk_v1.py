"""Grouped official central-bank review. No admissions; retain exact source and overlap evidence."""
import copy,json,re,csv,io
from collections import Counter,defaultdict
from decimal import Decimal
from urllib.parse import urlencode
from datetime import date
from validation.visual28_guarded_append_v1 import need,digest,PAT,snapshot,SHARED_REGISTRY,verify_shared_registry
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_japan_family_v1 import metadata
from validation.visual28_canada_family_v1 import qperiod
def compare(s,values,f,cutoff,r,minimum=20):
    a=history(s,f);lo,hi=min(a),max(a);b={k:v for k,v in values.items() if lo<=k<=hi};common=set(a)&set(b)
    r.update(overlap=len(common),different=sum(a[k]!=b[k] for k in common),missing_source=len(set(a)-set(b)),extra_source=len(set(b)-set(a)),prospective_new=sum(k>hi and ending(k,f)<=cutoff for k in values))
    r["status"]="READ_ONLY_EXACT_MATCH" if len(common)>=minimum and a==b else "HISTORY_REVIEW"
def extend(raw,candidate,cutoff):
    data=snapshot(candidate);original=copy.deepcopy(data);reports=[];groups=defaultdict(list)
    registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    def admit(s,values,f,r):
        if r["status"]!="READ_ONLY_EXACT_MATCH":return
        c,i=r["currency"],r["site_index"];a=history(s,f);hi=max(a)
        need(s.get("context_only") is True and not s.get("latest_only") and not s.get("engine_series_id"),"CB context identity")
        need(not any(link["c"]==c and link["label"]==s["label"] and all(s.get(k)==v for k,v in link["macro_identity"].items()) for link in registry),"CB linked row")
        need(ending(hi,f)<=cutoff,"CB future stored period")
        tail=sorted((d,v) for d,v in values.items() if d>hi and ending(d,f)<=cutoff)
        if not tail:r["status"]="DIRECT_CONTRACT_MATCH_NO_TAIL";return
        out=copy.deepcopy(s)
        out["dates"] += [format_period(d,f,s["last_date"]) for d,v in tail]
        out["values"] += [float(v) for d,v in tail]
        out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
        need(history(out,f)==a|dict(tail),"CB numeric roundtrip")
        r.update(status="DIRECT_APPEND_TESTED",added=len(tail),last_date=out["last_date"],first_release_PIT_certified=False,observed_as_of=cutoff.isoformat())
        out["staging_update_receipt"]=copy.deepcopy(r);data["macro"][c][i]=out
    approved_jp={69,71,77,78,79,81}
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
                rb,h=get(url);j=json.loads(rb);need(str(j.get("STATUS"))=="200" and j.get("NEXTPOSITION") in (None,""),"BoJ response status")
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
                    if i in approved_jp:
                        need(s["unit"] in (("mld JPY",) if factor==Decimal("0.1") else ("% annuo","Percent per annum")),"BoJ target unit")
                        admit(s,values,"M",r)
                except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
                reports.append(r)
    url="https://www.bankofcanada.ca/valet/observations/group/Business_Outlook_Survey/json"
    try:rb,h=get(url);j=json.loads(rb);err=None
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
            expected={"FSI":"Indicators of Future Sales - Compared with 12 months ago, have your recent indicators (order books, advanced bookings, sales inquiries, etc.)…","FUTURESALES":"Future Sales Growth - Over the next 12 months, the rate of increase in your firm’s sales volume (compared with the past 12 months) is expected to be…","INVESTMACHEQUIP":"Investment in Machinery and Equipment - Over the next 12 months, your firm’s investment spending on M&E (compared with the past 12 months) is expected to be…","EMPLOY":"Future Employment Level - Over the next 12 months, your firm’s level of employment is expected to be…"}
            need(meta["label"]=="Balance of Opinion" and meta["description"]==expected[c] and meta["dateFormat"]=="quarterly" and s["unit"]=="Saldo di opinione (punti percentuali)","BoC exact survey metadata")
            admit(s,values,"Q",r)
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    for cube,indices,f,dims in [("snbmonagg",range(79,83),"M",["D0","D1"]),("bopoverq",range(147,155),"Q",["D0"])]:
        entries=[(i,data["macro"]["CHF"][i]) for i in indices]
        try:
            codes=[s["source_series_id"].split("/")[-2:] if cube=="snbmonagg" else [s["source_series_id"].split(":")[-1]] for i,s in entries]
            selector=",".join(d+"("+",".join(sorted(set(x[n] for x in codes)))+")" for n,d in enumerate(dims))
            lo=min(min(history(s,f)) for i,s in entries)
            url="https://data.snb.ch/api/cube/"+cube+"/data/csv/en?"+urlencode({"dimSel":selector,"fromDate":lo,"toDate":cutoff.strftime("%Y-%m") if f=="M" else str(cutoff.year)+"-Q"+str((cutoff.month-1)//3+1)})
            rb,h=get(url);table=list(csv.reader(io.StringIO(rb.decode("utf-8-sig")),delimiter=";"))
            metaurl=url.replace("/csv/en?","/json/en?")
            try:
                js,jh=get(metaurl);meta_rows=json.loads(js)["timeseries"]
            except Exception:meta_rows=[];jh=None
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
                expected_key="EPB@SNB."+cube+"{"+",".join(code)+"}"
                matches=[x["metadata"] for x in meta_rows if x.get("key",x.get("metadata",{}).get("key"))==expected_key]
                if len(matches)==1:
                    m=matches[0];r.update(live_metadata=m,metadata_sha256=jh)
                    if cube=="snbmonagg":
                        need(m.get("frequency")=="P1M" and m.get("scale")=="" and m.get("unit")=="In CHF millions / In percent","SNB monetary metadata")
                        need((code[0],s["unit"]) in (("B","CHF millions"),("VV","% YoY")),"SNB monetary target unit")
                        admit(s,values,f,r)
                    elif m.get("frequency")=="P3M" and m.get("scale")=="" and m.get("unit")=="In CHF millions" and s["unit"]=="miliardi CHF":
                        values={d:v/Decimal(1000) for d,v in values.items()}
                        r["conversion"]="0.001"
                        compare(s,values,f,cutoff,r)
                        # Candidate conversion evidence only until explicitly approved.
                        if r["status"]=="READ_ONLY_EXACT_MATCH":r["status"]="UNIT_CONVERSION_REVIEW"
            except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
            reports.append(r)
    need(len(reports)==33,"central bank cohort conservation")
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(count(data)-count(original)==sum(r["added"] for r in reports),"CB observation conservation")
    need(verify_shared_registry(raw,data)==46,"CB registry")
    if data!=original:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"CB HTML integrity")
    return candidate,reports
