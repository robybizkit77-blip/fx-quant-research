"""Eurostat archive connector. Group exact archived keys by dataset, preserve all old values."""
import copy,csv,io,json,re,calendar,time
from datetime import date
from decimal import Decimal
from collections import defaultdict,Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse,urlencode
from validation.visual28_guarded_append_v1 import PAT,need,sha,snapshot,verify_shared_registry,SHARED_REGISTRY,digest
from validation.visual28_liquidity_batch_v1 import get
DATASETS={"sts_inppd_m":8,"ext_st_easitc":11,"jvs_q_r21":9,"namq_10_gdp":24,"lc_lci_r2_q":3,"nasq_10_ki":9,"namq_10_a10_e":5,"lfsi_emp_q":14,"lfsi_sla_q":9,"namq_10_lp_ulc":6,"prc_hpi_q":6,"sts_cobp_q":4,"sts_copr_m":4,"sts_inpr_m":21,"namq_10_a10":11,"prc_hicp_minr":35,"bop_eu6_m":5}
def period(s,f):
    if f=="Q":
        m=re.fullmatch(r"(\d{4})-?Q([1-4])",s)
        if m:return f"{m[1]}-Q{m[2]}"
    need(re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?",s)!=None,"period format")
    y,m=map(int,s[:7].split("-"));end=calendar.monthrange(y,m)[1]
    if len(s)==10:need(date.fromisoformat(s).day in (1,end),"period anchor")
    if f=="Q":
        need(m in (1,3,4,6,7,9,10,12),"quarter anchor")
        return f"{y}-Q{(m-1)//3+1}"
    return s[:7]
def ending(d,f):
    if f=="Q":y,m=int(d[:4]),int(d[-1])*3
    else:y,m=map(int,d.split("-"))
    return date(y,m,calendar.monthrange(y,m)[1])
def format_period(d,f,old):
    if f=="Q":
        if "Q" in old:return d if "-Q" in old else d.replace("-","")
        y,q=int(d[:4]),int(d[-1]);om=int(old[5:7]);m=(q-1)*3+(1 if om in (1,4,7,10) else 3)
        d=f"{y}-{m:02d}"
    if len(old)==7:return d
    if old.endswith("-01"):return d+"-01"
    y,m=map(int,d.split("-"));return d+f"-{calendar.monthrange(y,m)[1]:02d}"
def history(s,f):
    keys=[period(d,f) for d in s["dates"]];vs=s["values"]
    need(keys and keys==sorted(set(keys)) and len(keys)==len(vs)==s["observation_count"],"archive inventory")
    need(s["last_date"]==s["dates"][-1] and s["last_value"]==vs[-1],"archive summary")
    need(all(type(v) in (float,int) and Decimal(str(v)).is_finite() for v in vs),"archive finite values")
    return dict(zip(keys,map(lambda v:Decimal(str(v)),vs)))
def identity(s,c,dataset):
    r=s["external_sync_route"];p=s["current_vintage_provenance"]
    need(r["status"]=="official_archive_imported_manual" and p["status"]=="OFFICIAL_ARCHIVE_IMPORTED" and digest(p["file_sha256"]),"archive provenance")
    need(r["dimension_key"]==p["dimension_key"],"archive dimension conflict")
    key=r["dimension_key"].removeprefix(dataset+" ")
    need(s["source_series_id"]==dataset+" "+key and r.get("dataset",dataset)==p.get("dataset",dataset)==dataset,"archive source identity")
    vals=tuple(key.split(","));f=vals[0]
    need(all(re.fullmatch(r"[A-Za-z0-9_\-]+",v) for v in vals) and f in ("M","Q") and s["frequency"]=={"M":"monthly","Q":"quarterly"}[f],"archive key/frequency")
    need(vals[-1]==p["geography"]=={"EUR":"EA21","CHF":"CH"}[c],"archive geography")
    # Explicit archive conversions only: external trade and BOP millions to billions.
    factor=Decimal(1)
    if dataset=="ext_st_easitc":
        need(vals[2]=="TRD_VAL_SCA" and s["unit"]=="Miliardi EUR, SA" and "milioni" in s["history_note"].lower(),"trade unit")
        factor=Decimal("0.001")
    elif dataset=="bop_eu6_m":
        need(vals[1]=="MIO_EUR" and s["unit"]=="Miliardi EUR, SCA","BOP unit")
        factor=Decimal("0.001")
    else:need(bool(s["unit"]),"archive unit absent")
    return vals,f,factor
def fetch(group):
    dataset,keys,start=group
    try:
        cols=list(zip(*keys))
        need(len(cols)==len(keys[0]) and all(len(k)==len(cols) for k in keys),"dataset key width")
        selector=".".join("+".join(sorted(set(x))) for x in cols)
        url="https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/"+dataset.upper()+"/"+selector+"?"+urlencode({"format":"TSV","startPeriod":str(start)})
        raw,h=get(url)
        table=list(csv.reader(io.StringIO(raw.decode("utf-8-sig")),delimiter="\t"))
        need(table and "\\TIME_PERIOD" in table[0][0].upper(),"TSV header")
        dims=table[0][0].split("\\")[0].split(",")
        need(len(dims)==len(cols) and dims[0].lower()=="freq" and dims[-1].lower()=="geo","TSV dimension order")
        times=[x.strip() for x in table[0][1:]]
        need(len(times)==len(set(times)) and times,"TSV unique time")
        rows={};wanted=set(keys)
        for row in table[1:]:
            if not row or not row[0].strip():continue
            k=tuple(row[0].split(","))
            if k not in wanted:continue
            need(k not in rows and len(row)==len(times)+1,"TSV duplicate/width")
            vals={};flags={}
            for t,cell in zip(times,row[1:]):
                d=period(t,k[0]);x=cell.strip().split()
                if not x or x[0]==":":continue
                v=Decimal(x[0]);need(v.is_finite() and d not in vals,"TSV finite/unique")
                vals[d]=v
                if len(x)>1:flags[d]=" ".join(x[1:])
            rows[k]=(vals,flags)
        return dataset,(rows,h,url,dims),None
    except Exception as e:return dataset,None,str(e)[:250]
def extend(raw,candidate,cutoff,revision_evidence=None):
    data=snapshot(candidate);original=copy.deepcopy(data);groups=defaultdict(list);reports=[]
    for c,rows in data["macro"].items():
        for i,s in enumerate(rows):
            if s.get("engine_series_id"):continue
            u=urlparse(s.get("source_url",""))
            m=re.fullmatch(r"/eurostat/databrowser/view/([a-z0-9_]+)/default/table",u.path)
            if not m or u.scheme!="https" or u.hostname!="ec.europa.eu" or m[1] not in DATASETS:continue
            if not (s.get("external_sync_route") or {}).get("dimension_key"):continue
            try:
                key,f,factor=identity(s,c,m[1]);a=history(s,f)
                groups[m[1]].append((c,i,key,f,factor,a))
            except Exception as e:reports.append({"currency":c,"site_index":i,"dataset":m[1],"status":"BLOCKED_IDENTITY","reason":str(e)[:200],"added":0})
    counts=Counter({k:len(v) for k,v in groups.items()})
    counts.update(r["dataset"] for r in reports)
    need(dict(counts)==DATASETS,"reviewed Eurostat cohort")
    tasks=[(k,[x[2] for x in rows],min(int(min(x[5])[:4]) for x in rows)) for k,rows in groups.items()]
    # Partition only the failing trade query up front: smaller exact selectors avoid
    # a large Cartesian request. Retain the actual response hash for every series.
    tasks=[(dataset,keys[i:i+2],start) for dataset,keys,start in tasks if dataset=="ext_st_easitc" for i in range(0,len(keys),2)]+[t for t in tasks if t[0]!="ext_st_easitc"]
    def fetch_batch(task):
        k,r,e=fetch(task)
        if e and any("HTTP Error "+str(code) in e for code in (500,502,503,504)):
            time.sleep(3)
            k,r,e=fetch(task)
        return task,k,r,e
    results={}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for task,k,r,e in pool.map(fetch_batch,tasks):
            for key in task[1]:results[(k,key)]=(r,e)
    registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    for dataset,entries in groups.items():
        for c,i,key,f,factor,a in entries:
            result,error=results[(dataset,key)]
            s=data["macro"][c][i]
            receipt={"currency":c,"site_index":i,"dataset":dataset,"dimension_key":",".join(key),"label":s["label"],"unit":s["unit"],"added":0}
            try:
                need(result is not None,error or "Eurostat retrieval failed")
                rows,h,url,dims=result;need(key in rows,"exact key not returned")
                values,flags=rows[key];official={d:v*factor for d,v in values.items()}
                lo,hi=min(a),max(a);b={d:v for d,v in official.items() if lo<=d<=hi}
                common=a.keys()&b.keys();different=[d for d in common if a[d]!=b[d]]
                tail=sorted((d,v) for d,v in official.items() if d>hi and ending(d,f)<=cutoff)
                receipt.update(source_url=url,source_sha256=h,source_dimensions=dims,conversion=str(factor),overlap=len(common),different=len(different),missing_site=len(b.keys()-a.keys()),missing_official=len(a.keys()-b.keys()),prospective_new=len(tail),first_release_PIT_certified=False,last_date=s["last_date"])
                if len(common)<20 or a!=b:
                    receipt.update(status="HISTORY_REVIEW",reason="full exact overlap not confirmed")
                    if revision_evidence is not None:
                        p=s["current_vintage_provenance"]
                        changed=sorted(different)
                        flagged={d:flags[d] for d in changed+[d for d,v in tail] if d in flags}
                        evidence={"currency":c,"site_index":i,"dataset":dataset,"dimension_key":",".join(key),"source_series_id":s["source_series_id"],"label":s["label"],"unit":s["unit"],"frequency":s["frequency"],"archived_source_sha256":p["file_sha256"],"archive_as_of":p.get("as_of"),"original_archive_bytes_verified":False,"current_source_sha256":h,"current_source_url":url,"current_source_dimensions":dims,"observed_as_of":cutoff.isoformat(),"original_dates":list(s["dates"]),"original_values":list(s["values"]),"current_periods":sorted(b),"current_values":[str(b[d]) for d in sorted(b)],"revisions":[{"period":d,"old":str(a[d]),"current":str(b[d])} for d in changed],"new_values":[{"period":d,"value":str(v)} for d,v in tail],"current_flags":flagged,"archived_flags":p.get("flags_by_period",{}),"missing_current":sorted(set(a)-set(b)),"extra_current":sorted(set(b)-set(a)),"first_release_PIT_certified":False,"admission":False}
                        if len(common)<20 or set(a)!=set(b):evidence["review_class"]="INCOMPLETE_OVERLAP"
                        elif len(changed)==len(a):evidence["review_class"]="ALL_VALUES_CHANGED"
                        elif any(set(v.split())&{"b","d","u"} for v in flagged.values()):evidence["review_class"]="FLAGGED_DEFINITION_OR_QUALITY"
                        else:evidence["review_class"]="PARTIAL_REVISION_ORIGINAL_ARCHIVE_REQUIRED"
                        receipt["review_class"]=evidence["review_class"]
                        revision_evidence.append(evidence)
                    reports.append(receipt);continue
                need(ending(hi,f)<=cutoff,"future local period")
                if not tail:receipt.update(status="DIRECT_CONTRACT_MATCH_NO_TAIL");reports.append(receipt);continue
                links=[x for x in registry if x["c"]==c and x["label"]==s["label"] and all(s.get(k)==v for k,v in x["macro_identity"].items())]
                need(not links,"linked row requires specific dependency contract")
                newflags={d:flags[d] for d,v in tail if d in flags}
                need(not any(set(v.split())&{"b","d","u"} for v in newflags.values()),"new observation has break/definition/low reliability flag")
                out=copy.deepcopy(s)
                out["dates"] += [format_period(d,f,s["last_date"]) for d,v in tail]
                out["values"] += [float(v) for d,v in tail]
                out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                need(history(out,f)==a|dict(tail),"Eurostat exact numeric roundtrip")
                receipt.update(status="DIRECT_APPEND_TESTED",added=len(tail),last_date=out["last_date"],new_observation_flags=newflags)
                out["staging_update_receipt"]=copy.deepcopy(receipt);data["macro"][c][i]=out;reports.append(receipt)
            except Exception as e:
                receipt.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250],added=0);reports.append(receipt)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(len(reports)==184 and count(data)-count(original)==sum(r["added"] for r in reports),"Eurostat conservation")
    need(verify_shared_registry(raw,data)==46,"Eurostat shared registry")
    if data==original:return candidate,reports
    m=PAT.search(candidate)
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
    out=candidate[:m.start(1)]+payload+candidate[m.end(1):]
    need(PAT.sub(b"",out)==PAT.sub(b"",raw) and snapshot(out)==data,"Eurostat HTML integrity")
    return out,reports
