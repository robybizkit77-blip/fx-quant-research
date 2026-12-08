"""Grouped Swiss derived series, explicit dimensions and decimal reconciliation. Read-only."""
import csv,io,json,re
from collections import Counter,defaultdict
from decimal import Decimal
from urllib.parse import urlencode
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_guarded_append_v1 import need,digest
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending
def snb(data,cutoff,cube,indices,f,dimcount):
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
            if cube=="devwkieffim":factor=Decimal(1);tol=Decimal(0)
            else:
                need(s["unit"]=="miliardi CHF" and all(m.get("scale")=="" and m.get("unit")=="In CHF millions" for m in metadata),"SNB millions unit")
                factor=Decimal("0.001");tol=Decimal("1e-10")
            common=set.intersection(*(set(vals[k]) for k in keys))
            v={d:sum(vals[k][d] for k in keys)*factor for d in common}
            a=history(s,f);b={d:z for d,z in v.items() if min(a)<=d<=max(a)};shared=set(a)&set(b)
            diff=[d for d in shared if abs(a[d]-b[d])>tol]
            r.update(conversion=str(factor),tolerance=str(tol),overlap=len(shared),different=len(diff),missing_source=len(set(a)-set(b)),extra_source=len(set(b)-set(a)),max_abs_difference=str(max((abs(a[d]-b[d]) for d in shared),default=Decimal(0))),prospective_new=sum(d>max(a) and ending(d,f)<=cutoff for d in v),status="READ_ONLY_EXACT_MATCH" if len(shared)>=20 and a==b else ("READ_ONLY_ROUNDING_MATCH" if len(shared)>=20 and set(a)==set(b) and not diff else "HISTORY_REVIEW"))
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    return reports
def fso(data,cutoff):
    url="https://dam-api.bfs.admin.ch/hub/api/dam/assets/36813567/master"
    entries=[(i,data["macro"]["CHF"][i]) for i in range(161,172)]
    try:
        raw,h=get(url);txt=raw.decode("utf-8-sig");dialect=csv.Sniffer().sniff(txt[:4096],delimiters=",;\t");reader=csv.DictReader(io.StringIO(txt),dialect=dialect);fields=reader.fieldnames
        # The exact archived file is known. Report its actual schema before assigning field semantics.
        print("VISUAL28_FSO_SCHEMA",json.dumps({"fields":fields,"sha256":h,"sample":next(reader,None)},ensure_ascii=False),flush=True)
        need(h=="fac06832c34daa6726c571bdc53d941aa7a42ab0470dd739bcf91b4901f5cc0b","FSO original archive hash changed")
        err=None
    except Exception as e:err=str(e)[:250]
    return [{"currency":"CHF","site_index":i,"label":s["label"],"source_series_id":s["source_series_id"],"added":0,"status":"SCHEMA_REVIEW" if err is None else "BLOCKED_SOURCE_REVIEW","reason":err or "Original archive authenticated; parse exact dimension and unit columns before admission"} for i,s in entries]
def review(data,cutoff):
    jobs=[lambda:snb(data,cutoff,"bopoverq",range(147,155),"Q",1),lambda:snb(data,cutoff,"bakredbetgrbm",range(155,161),"M",4),lambda:snb(data,cutoff,"devwkieffim",[47],"M",3),lambda:fso(data,cutoff)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        groups=list(pool.map(lambda f:f(),jobs))
    rows=[r for group in groups for r in group];need(len(rows)==26,"Swiss source review inventory")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows}
