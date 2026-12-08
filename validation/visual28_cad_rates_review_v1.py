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
