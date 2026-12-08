"""Read-only Canada government yield archive reconciliation with shared view diagnostics."""
import csv,io,zipfile
from collections import Counter,defaultdict
from datetime import date
from decimal import Decimal
from validation.visual28_guarded_append_v1 import need
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_statcan_recovery_v1 import URL
SPECS={17:"v39055",18:"v39051",19:"v39053",20:"v39056",21:"v39057"}

def review(data,cutoff):
    values=defaultdict(dict);defs=defaultdict(set);flags=defaultdict(dict)
    try:
        raw,h=get(URL)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            files=[x for x in z.infolist() if x.filename.split("/")[-1]=="10100139.csv"]
            need(len(files)==1 and files[0].file_size<=500_000_000,"StatCan archive member")
            with z.open(files[0]) as f:
                reader=csv.DictReader(io.TextIOWrapper(f,encoding="utf-8-sig"))
                keys=("GEO","Financial market statistics","UOM","SCALAR_FACTOR","COORDINATE")
                need(set(keys+("VECTOR","VALUE","REF_DATE","STATUS","SYMBOL"))<=set(reader.fieldnames),"StatCan archive headers")
                for x in reader:
                    vid=x["VECTOR"]
                    if vid not in SPECS.values():continue
                    defs[vid].add(tuple(x[k] for k in keys))
                    if not x["VALUE"]:continue
                    d=x["REF_DATE"];q=Decimal(x["VALUE"])
                    need(q.is_finite() and d not in values[vid],"StatCan observation identity")
                    if date.fromisoformat(d)<=cutoff:
                        values[vid][d]=q;flags[vid][d]=[x["STATUS"],x["SYMBOL"]]
        err=None
    except Exception as e:err=str(e)[:250]
    reports=[]
    for i,vid in SPECS.items():
        s=data["macro"]["CAD"][i];r={"currency":"CAD","site_index":i,"label":s["label"],"vector":vid,"added":0}
        try:
            need(err is None,err or "StatCan archive unavailable")
            need(s["source_series_id"]==vid and s["frequency"]=="daily" and "statcan.gc.ca" in s["source_url"],"pinned rate source")
            need(len(defs[vid])==1,"unique archive dimensions")
            a=dict(zip(s["dates"],map(lambda v:Decimal(str(v)),s["values"])))
            need(len(a)==len(s["dates"])==len(s["values"]) and s["dates"]==sorted(set(s["dates"])),"site history")
            b={d:q for d,q in values[vid].items() if min(a)<=d<=max(a)}
            common=set(a)&set(b)
            tail=[d for d in sorted(values[vid]) if d>max(a)]
            shared=[]
            for k,view in data["rates"]["CAD"].items():
                if not isinstance(view,dict) or view.get("source_series_id")!=vid:continue
                v=dict(zip(view["dates"],map(lambda q:Decimal(str(q)),view["values"])))
                shared.append({"view":k,"observations":len(v),"last_date":view["last_date"],"overlap":len(set(a)&set(v)),"different":sum(a[d]!=v[d] for d in set(a)&set(v))})
            r.update(source_sha256=h,source_url=URL,site_unit=s.get("unit"),site_engine=s.get("engine_series_id"),definition=dict(zip(keys,next(iter(defs[vid])))),overlap=len(common),different=sum(a[d]!=b[d] for d in common),missing_source=len(set(a)-set(b)),extra_source=len(set(b)-set(a)),prospective_new=len(tail),new_values=[{"period":d,"value":str(values[vid][d]),"flags":flags[vid][d]} for d in tail],shared_views=shared,status="READ_ONLY_EXACT_MATCH_METADATA_REVIEW" if len(common)>=20 and a==b else "HISTORY_REVIEW")
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    need(len(reports)==5,"CAD rate cohort")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in reports)),"rows":reports}

# Exact contracts reviewed in run 48125763331; retain legacy empty unit metadata
# to preserve existing shared identities. Source unit Percent is in the receipt.
PINS={
 17:("Rendimento 10Y","CAD_RATES_2016_2026_10Y","Government of Canada benchmark bond yields, 10 year","1.17",9484,("history10",)),
 18:("Rendimento 2Y","CAD_RATES_2016_2026_2Y","Government of Canada benchmark bond yields, 2 year","1.13",8794,("history2",)),
 19:("Rendimento 5Y","CAD_RATES_2016_2026_5Y","Government of Canada benchmark bond yields, 5 year","1.15",9229,()),
 20:("Rendimento Long bond","CAD_RATES_2016_2026_Long","Government of Canada benchmark bond yields, long term","1.18",14262,()),
 21:("Rendimento Real long yield","CAD_RATES_2016_2026_RealLong","Real return benchmark bond yield, long term","1.19",8750,("real_long",))
}
def extend(raw,candidate,cutoff):
    import copy,json
    from urllib.parse import urlparse
    from validation.visual28_guarded_append_v1 import PAT,snapshot,verify_shared_registry,digest
    data=snapshot(candidate);original=copy.deepcopy(data)
    rows=review(data,cutoff)["rows"]
    def hist(row):
        a=dict(zip(row["dates"],map(lambda v:Decimal(str(v)),row["values"])))
        need(len(a)==len(row["dates"])==len(row["values"]) and row["dates"]==sorted(set(row["dates"])) and row["last_date"]==row["dates"][-1] and row["last_value"]==row["values"][-1],"rate history")
        return a
    def append(row,tail):
        a=hist(row);out=copy.deepcopy(row)
        need(all(d>max(a) for d in tail),"append only")
        out["dates"]+=list(tail);out["values"] += [float(v) for v in tail.values()]
        out.update(last_date=out["dates"][-1],last_value=out["values"][-1])
        if "observation_count" in out:out["observation_count"]=len(out["dates"])
        need(hist(out)==a|tail,"numeric roundtrip")
        return out
    for r in rows:
        if r["status"]!="READ_ONLY_EXACT_MATCH_METADATA_REVIEW":continue
        i=r["site_index"];s=data["macro"]["CAD"][i];label,eid,title,coordinate,n,views=PINS[i];vid=SPECS[i]
        try:
            need((s["label"],s["engine_series_id"],s["source_series_id"],s["unit"],s["frequency"])==(label,eid,vid,"","daily"),"pinned rate site identity")
            u=urlparse(s["source_url"]);need(u.scheme=="https" and (u.hostname or "").endswith(".statcan.gc.ca") and not u.username and not u.password,"official site route")
            need(r["definition"]=={"GEO":"Canada","Financial market statistics":title,"UOM":"Percent","SCALAR_FACTOR":"units","COORDINATE":coordinate},"pinned archive definition")
            need(digest(r["source_sha256"]) and r["overlap"]>=n and not any(r[k] for k in ("different","missing_source","extra_source")),"full overlap")
            need(not s.get("latest_only"),"latest-only guard")
            need(tuple(sorted(x["view"] for x in r["shared_views"]))==tuple(sorted(views)) and not any(x["different"] for x in r["shared_views"]),"pinned shared views")
            a=hist(s);tail={}
            for x in r["new_values"]:
                d=x["period"];v=Decimal(x["value"])
                need(max(a)<d and date.fromisoformat(d)<=cutoff and x["flags"]==["",""] and v.is_finite() and d not in tail,"official tail")
                tail[d]=v
            need(len(tail)==r["prospective_new"] and list(tail)==sorted(tail),"tail inventory")
            if not tail:r["status"]="DIRECT_CONTRACT_MATCH_NO_TAIL";continue
            trial=copy.deepcopy(data)
            out=append(s,tail)
            for k in views:
                view=trial["rates"]["CAD"][k];b=hist(view)
                need(view["source_series_id"]==vid and max(b)==max(a) and {d:v for d,v in a.items() if min(b)<=d<=max(b)}==b,"shared rate window")
                trial["rates"]["CAD"][k]=append(view,tail)
            r.update(status="DIRECT_APPEND_TESTED",added=len(tail),last_date=out["last_date"],first_release_PIT_certified=False,source_unit="Percent")
            out["staging_update_receipt"]=copy.deepcopy(r);trial["macro"]["CAD"][i]=out
            need(verify_shared_registry(raw,trial)==46,"rate registry")
            data=trial
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250],added=0)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(count(data)-count(original)==sum(r["added"] for r in rows),"CAD rate conservation")
    need(verify_shared_registry(raw,data)==46,"CAD rate registry")
    if data!=original:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"CAD rate HTML")
    return candidate,rows
