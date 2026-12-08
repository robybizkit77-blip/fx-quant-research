"""Grouped Swiss derived series, explicit dimensions and decimal reconciliation. Read-only."""
import copy,csv,io,json,re
from collections import Counter,defaultdict
from decimal import Decimal
from datetime import date
from urllib.parse import urlencode
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_guarded_append_v1 import need,digest,PAT,snapshot,SHARED_REGISTRY,verify_shared_registry
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
def snb(data,cutoff,cube,indices,f,dimcount,admit=None):
    entries=[(i,data["macro"]["CHF"][i]) for i in indices]
    specs={}
    for i,s in entries:
        p=s["current_vintage_provenance"];sid=s["source_series_id"];k=sid.split(":")[1:]
        if cube=="bakredbetgrbm":parts=k[0].split("/");keys=[(parts[0],x,parts[2],parts[3]) for x in parts[1].split("+")]
        else:keys=[tuple(k)]
        need(all(len(x)==dimcount for x in keys) and digest(p.get("sha256") or p.get("file_sha256")) and (p.get("source_series_id")==sid or p.get("dimension_key")==sid.split(":",1)[1]),"SNB archived exact identity")
        specs[i]=keys
    allkeys=set(k for keys in specs.values() for k in keys)
    dims=["D"+str(i) for i in range(dimcount)]
    q=urlencode({"dimSel":",".join(d+"("+",".join(sorted({k[n] for k in allkeys}))+")" for n,d in enumerate(dims)),"fromDate":min(min(history(s,f)) for i,s in entries),"toDate":cutoff.strftime("%Y-%m") if f=="M" else str(cutoff.year)+"-Q"+str((cutoff.month-1)//3+1)})
    root="https://data.snb.ch/api/cube/"+cube+"/data/"
    try:
        raw,h=get(root+"csv/en?"+q);js,mh=get(root+"json/en?"+q)
        ts=json.loads(js)["timeseries"];meta={x.get("key",x["metadata"].get("key")):x["metadata"] for x in ts}
        table=list(csv.reader(io.StringIO(raw.decode("utf-8-sig")),delimiter=";"));n=[n for n,x in enumerate(table) if set(["Date","Value"]+dims)<=set(x)]
        need(len(n)==1,"SNB CSV schema");n=n[0];vals=defaultdict(dict)
        for row in table[n+1:]:
            if not row or not any(row):continue
            x=dict(zip(table[n],row));key=tuple(x[d] for d in dims)
            if key not in allkeys or x["Value"] in ("","-","NA"):continue
            d=x["Date"];v=Decimal(x["Value"]);need(v.is_finite() and d not in vals[key],"SNB finite unique observation");vals[key][d]=v
        err=None
    except Exception as e:err=str(e)[:250]
    reports=[]
    for i,s in entries:
        r={"currency":"CHF","site_index":i,"label":s["label"],"source_series_id":s["source_series_id"],"added":0}
        try:
            need(err is None,err or "SNB unavailable")
            keys=specs[i];metadata=[meta["EPB@SNB."+cube+"{"+",".join(k)+"}"] for k in keys]
            need(all(m.get("frequency")==("P1M" if f=="M" else "P3M") for m in metadata),"SNB frequency")
            r.update(source_sha256=h,metadata_sha256=mh,source_url=root+"csv/en?"+q,metadata=metadata)
            if cube=="devwkieffim":
                need(s["unit"]=="Index, Dec 2000=100" and all(m.get("unit")=="December 2000 = 100" and m.get("scale")=="" for m in metadata),"SNB index unit")
                factor=Decimal(1);tol=Decimal(0)
            else:
                need(s["unit"]=="miliardi CHF" and all(m.get("scale")=="" and m.get("unit")=="In CHF millions" for m in metadata),"SNB millions unit")
                factor=Decimal("0.001");tol=Decimal("1e-10")
            common=set.intersection(*(set(vals[k]) for k in keys))
            v={d:sum(vals[k][d] for k in keys)*factor for d in common}
            a=history(s,f);b={d:z for d,z in v.items() if min(a)<=d<=max(a)};shared=set(a)&set(b)
            diff=[d for d in shared if abs(a[d]-b[d])>tol]
            r.update(conversion=str(factor),tolerance=str(tol),overlap=len(shared),different=len(diff),missing_source=len(set(a)-set(b)),extra_source=len(set(b)-set(a)),max_abs_difference=str(max((abs(a[d]-b[d]) for d in shared),default=Decimal(0))),prospective_new=sum(d>max(a) and ending(d,f)<=cutoff for d in v),status="READ_ONLY_EXACT_MATCH" if len(shared)>=20 and a==b else ("READ_ONLY_ROUNDING_MATCH" if len(shared)>=20 and set(a)==set(b) and not diff else "HISTORY_REVIEW"))
            if admit is not None:admit(s,v,f,r)
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    return reports
def fso(data,cutoff):
    url="https://dam-api.bfs.admin.ch/hub/api/dam/assets/36813567/master"
    entries=[(i,data["macro"]["CHF"][i]) for i in range(161,172)]
    vals=defaultdict(dict);flags=defaultdict(dict)
    try:
        raw,h=get(url);txt=raw.decode("utf-8-sig");dialect=csv.Sniffer().sniff(txt[:4096],delimiters=",;\t");reader=csv.DictReader(io.StringIO(txt),dialect=dialect)
        need(set(reader.fieldnames)=={"PERIOD","CLASSIFICATION","VALUE","STATUS","UNIT_MEAS"},"FSO exact schema")
        need(h=="fac06832c34daa6726c571bdc53d941aa7a42ab0470dd739bcf91b4901f5cc0b","FSO original archive hash changed")
        for x in reader:
            if not x["VALUE"]:continue
            k=x["CLASSIFICATION"]+"/"+x["UNIT_MEAS"];d=x["PERIOD"]+"-12";q=Decimal(x["VALUE"])
            need(re.fullmatch(r"\d{4}-12",d) and q.is_finite() and d not in vals[k],"FSO observation identity")
            vals[k][d]=q;flags[k][d]=x["STATUS"]
        err=None
    except Exception as e:err=str(e)[:250]
    reports=[]
    for i,s in entries:
        r={"currency":"CHF","site_index":i,"label":s["label"],"source_series_id":s["source_series_id"],"added":0}
        try:
            need(err is None,err or "FSO unavailable")
            p=s["current_vintage_provenance"];k=s["source_series_id"].split(":",1)[1]
            need(p["dimension_key"]==k and p["file_sha256"]==h and p["source_file"]=="ts-x-04.02.01.07.csv" and s["frequency"]=="annual","FSO pinned source")
            unit=k.split("/")[-1];need((unit,s["unit"]) in (("MCHF","miliardi CHF"),("AC","% YoY"),("SHARE","%")),"FSO unit")
            a=dict(zip(s["dates"],map(lambda v:Decimal(str(v)),s["values"])))
            need(len(a)==s["observation_count"] and s["dates"]==sorted(set(s["dates"])),"FSO history")
            v={d:q*(Decimal("0.001") if unit=="MCHF" else Decimal(1)) for d,q in vals[k].items()}
            b={d:q for d,q in v.items() if min(a)<=d<=max(a)};common=set(a)&set(b)
            need(all(flags[k][d]==p["flags_by_period"][d] for d in common),"FSO vintage flags")
            diff=[d for d in common if abs(a[d]-b[d])>Decimal("1e-10")]
            r.update(source_sha256=h,source_url=url,overlap=len(common),different=len(diff),missing_source=len(set(a)-set(b)),extra_source=len(set(b)-set(a)),max_abs_difference=str(max((abs(a[d]-b[d]) for d in common),default=Decimal(0))),prospective_new=sum(d>max(a) and date.fromisoformat(d+"-31")<=cutoff for d in v),status="ARCHIVE_EXACT_MATCH" if len(common)>=20 and a==b else ("ARCHIVE_ROUNDING_MATCH" if len(common)>=20 and set(a)==set(b) and not diff else "HISTORY_REVIEW"),future_release_discovery_required=True)
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    return reports
def review(data,cutoff):
    jobs=[lambda:snb(data,cutoff,"bopoverq",range(147,155),"Q",1),lambda:snb(data,cutoff,"bakredbetgrbm",range(155,161),"M",4),lambda:snb(data,cutoff,"devwkieffim",[47],"M",3),lambda:fso(data,cutoff)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        groups=list(pool.map(lambda f:f(),jobs))
    rows=[r for group in groups for r in group];need(len(rows)==26,"Swiss source review inventory")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows}

def extend(raw,candidate,cutoff):
    data=snapshot(candidate);original=copy.deepcopy(data);registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    def admit(s,values,f,r):
        if r["status"] not in ("READ_ONLY_EXACT_MATCH","READ_ONLY_ROUNDING_MATCH"):return
        i=r["site_index"];a=history(s,f);hi=max(a)
        need(s.get("context_only") is True and not s.get("latest_only") and not s.get("engine_series_id"),"SNB context")
        if r["status"]=="READ_ONLY_ROUNDING_MATCH":need(i in range(147,155) and Decimal(r["max_abs_difference"])<=Decimal("1e-10"),"SNB rounding guard")
        need(ending(hi,f)<=cutoff,"SNB future stored period")
        tail=sorted((d,v) for d,v in values.items() if d>hi and ending(d,f)<=cutoff)
        if not tail:r["status"]="DIRECT_CONTRACT_MATCH_NO_TAIL";return
        need(not any(link["c"]=="CHF" and link["label"]==s["label"] and all(s.get(k)==v for k,v in link["macro_identity"].items()) for link in registry),"SNB linked series requires dependency contract")
        out=copy.deepcopy(s)
        out["dates"] += [format_period(d,f,s["last_date"]) for d,v in tail]
        out["values"] += [float(v) for d,v in tail]
        out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
        need(history(out,f)==a|dict(tail),"SNB roundtrip")
        r.update(status="DIRECT_APPEND_TESTED",added=len(tail),last_date=out["last_date"],observed_as_of=cutoff.isoformat(),first_release_PIT_certified=False)
        out["staging_update_receipt"]=copy.deepcopy(r);data["macro"]["CHF"][i]=out
    rows=snb(data,cutoff,"bopoverq",range(147,155),"Q",1,admit)+snb(data,cutoff,"bakredbetgrbm",range(155,161),"M",4,admit)+snb(data,cutoff,"devwkieffim",[47],"M",3,admit)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(len(rows)==15 and count(data)-count(original)==sum(r["added"] for r in rows),"SNB conservation")
    need(verify_shared_registry(raw,data)==46,"SNB registry")
    if data!=original:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"SNB HTML integrity")
    return candidate,rows
