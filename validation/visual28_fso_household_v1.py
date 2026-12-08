"""Inspect official annual household-account publication lineage without admitting static archives."""
import re
from collections import Counter
from urllib.parse import urljoin
from validation.visual28_guarded_append_v1 import need,digest
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_fso_source_review_v1 import AssetPage,official
from validation.visual28_swiss_derived_v1 import fso
def review(data,cutoff):
    rows=fso(data,cutoff);url="https://statistik.admin.ch/en/asset/36813567"
    try:
        raw,h=get(url);parser=AssetPage();parser.feed(raw.decode("utf-8-sig"))
        body=" ".join(" ".join(parser.words).split())
        links=[{"url":urljoin(url,u),"label":label} for u,label in parser.links if u and official(urljoin(url,u))]
        # Record publication title, time metadata, dataset identifiers and possible
        # successor/release collection links. Do not equate archive presence with freshness.
        evidence={"page":url,"sha256":h,"body":body[:9000],"links":links[:120],"machine_readable_metadata":[x[:2500] for x in re.findall(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',raw.decode("utf-8-sig"),re.S)[:4]],"asset_links":[x for x in links if re.search(r"/asset/\d+|/assets/\d+/master",x["url"])]}
    except Exception as e:evidence={"status":"BLOCKED_SOURCE_ACCESS","reason":str(e)[:250]}
    need(len(rows)==11,"household account inventory")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows,"release_discovery":evidence}

TITLE="Disposable income and savings of households"
NUMBER="ts-x-04.02.01.07"
PINS=["B6G/AC","B6G/MCHF","B8G/AC","B8G/MCHF","B8GXD8_R_B6G_D8/SHARE","B8G_R_B6G_D8/SHARE","D8/AC","D8/MCHF","D8_R_B6G_D8/SHARE","P3/AC","P3/MCHF"]
def discover():
    page="https://statistik.admin.ch/en/asset/36182098";seen=set();chain=[]
    for step in range(24):
        need(re.fullmatch(r"https://statistik\.admin\.ch/en/asset/\d+",page) and page not in seen,"FSO household successor identity")
        seen.add(page);raw,h=get(page);parser=AssetPage();parser.feed(raw.decode("utf-8-sig"))
        body=" ".join(" ".join(parser.words).split())
        need(TITLE in body and NUMBER in body and "Annual" in body and "Federal Statistical Office" in body and digest(h),"household dataset identity")
        chain.append({"page":page,"sha256":h})
        nexts={urljoin(page,u) for u,label in parser.links if label==TITLE and re.fullmatch(r"https://statistik\.admin\.ch/en/asset/\d+",urljoin(page,u)) and urljoin(page,u)!=page}
        if nexts:
            need(len(nexts)==1,"household ambiguous successor");page=next(iter(nexts));continue
        need("newer version" not in body.lower(),"household successor unresolved")
        asset=page.rsplit("/",1)[1];url="https://dam-api.bfs.admin.ch/hub/api/dam/assets/"+asset+"/master"
        need(any(urljoin(page,u)==url and label.startswith("CSV") for u,label in parser.links),"household exact CSV link")
        need(len(chain)>=2 and any(x["page"].endswith("/36813567") for x in chain),"household lineage not reproduced")
        return url,chain
    raise ValueError("household successor limit")
def extend(raw,candidate,cutoff):
    import copy,csv,io,json
    from datetime import date
    from decimal import Decimal
    from collections import defaultdict
    from validation.visual28_guarded_append_v1 import PAT,snapshot,SHARED_REGISTRY,verify_shared_registry
    data=snapshot(candidate);original=copy.deepcopy(data);registry=json.loads(SHARED_REGISTRY.search(raw).group(1));rows=[]
    try:
        url,chain=discover();rb,h=get(url);txt=rb.decode("utf-8-sig")
        reader=csv.DictReader(io.StringIO(txt),dialect=csv.Sniffer().sniff(txt[:4096],delimiters=",;\t"))
        need(set(reader.fieldnames)=={"PERIOD","CLASSIFICATION","VALUE","STATUS","UNIT_MEAS"},"household CSV schema")
        vals=defaultdict(dict);flags=defaultdict(dict)
        for x in reader:
            if not x["VALUE"]:continue
            k=x["CLASSIFICATION"]+"/"+x["UNIT_MEAS"]
            if k not in PINS:continue
            d=x["PERIOD"]+"-12";q=Decimal(x["VALUE"])
            need(re.fullmatch(r"\d{4}-12",d) and q.is_finite() and d not in vals[k],"household finite unique year")
            need(date.fromisoformat(d+"-31")<=cutoff,"household future year")
            vals[k][d]=q;flags[k][d]=x["STATUS"]
        err=None
    except Exception as e:err=str(e)[:250]
    seedrows={r["site_index"]:r for r in fso(data,cutoff)}
    for i,k in enumerate(PINS,161):
        s=data["macro"]["CHF"][i];r={"currency":"CHF","site_index":i,"label":s["label"],"source_series_id":s["source_series_id"],"added":0}
        try:
            need(err is None,err or "household source")
            prior=seedrows[i];need(prior["status"] in ("ARCHIVE_EXACT_MATCH","ARCHIVE_ROUNDING_MATCH") and prior["missing_source"]==prior["extra_source"]==0 and prior["different"]==0,"original archive reproduction")
            p=s["current_vintage_provenance"];u=k.split("/")[-1]
            need(s["source_series_id"]=="ust:"+k and s["frequency"]=="annual" and p["dimension_key"]==k and p["status"]=="OFFICIAL_ARCHIVE_IMPORTED" and p["automatic_sync_approved"] is False,"household row identity")
            need((u,s["unit"]) in (("MCHF","miliardi CHF"),("AC","% YoY"),("SHARE","%")),"household units")
            a=dict(zip(s["dates"],map(lambda v:Decimal(str(v)),s["values"])))
            need(len(a)==s["observation_count"] and s["dates"]==sorted(set(s["dates"])) and len(a)>=30,"household stored history")
            v={d:q*(Decimal("0.001") if u=="MCHF" else Decimal(1)) for d,q in vals[k].items()};hi=max(a)
            b={d:q for d,q in v.items() if min(a)<=d<=hi};tol=Decimal("1e-10") if u=="MCHF" else Decimal(0)
            need(set(a)==set(b) and all(abs(a[d]-b[d])<=tol for d in a),"household current overlap or revisions")
            need(all(flags[k][d]==p["flags_by_period"][d] for d in a),"household historical status flags")
            r.update(source_sha256=h,source_url=url,release_chain=chain,overlap=len(a),different=0,first_release_PIT_certified=False,observed_as_of=cutoff.isoformat(),tolerance=str(tol))
            tail=sorted((d,q) for d,q in v.items() if d>hi)
            if not tail:r["status"]="DIRECT_CONTRACT_MATCH_NO_TAIL";rows.append(r);continue
            need(s.get("context_only") is True and not s.get("latest_only") and not s.get("engine_series_id"),"household context")
            need(not any(link["c"]=="CHF" and all(s.get(k)==v for k,v in link["macro_identity"].items()) for link in registry),"household linked row")
            need(all(flags[k][d] in set(p["flags_by_period"].values()) for d,q in tail),"household new status review")
            out=copy.deepcopy(s);out["dates"] += [d for d,q in tail];out["values"] += [float(q) for d,q in tail]
            out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
            need(all(abs(Decimal(str(z))-q)<=tol for z,(_,q) in zip(out["values"][-len(tail):],tail)),"household roundtrip")
            r.update(status="DIRECT_APPEND_TESTED",added=len(tail),new_flags={d:flags[k][d] for d,q in tail})
            out["staging_update_receipt"]=copy.deepcopy(r);data["macro"]["CHF"][i]=out
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        rows.append(r)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(len(rows)==11 and count(data)-count(original)==sum(r["added"] for r in rows),"household conservation")
    need(verify_shared_registry(raw,data)==46,"household registry")
    if data!=original:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"household HTML")
    return candidate,rows
