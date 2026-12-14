"""Read-only second-format comparison of Eurostat partial revision evidence.
No admission, original raw archive certification, or point-in-time claim.
One filtered JSON-stat request per dataset; exact dimensional identity.
"""
import json, math, re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from urllib.parse import urlencode
from validation.visual28_guarded_append_v1 import need,digest
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import period,ending
DATASETS={"sts_inppd_m","namq_10_gdp","namq_10_lp_ulc","sts_cobp_q","namq_10_a10","bop_eu6_m","namq_10_a10_e"}
def categories(j,k,n):
    x=j["dimension"][k]["category"]["index"]
    out={v:i for i,v in enumerate(x)} if isinstance(x,list) else x
    need(len(out)==n and set(out.values())==set(range(n)),"JSON-stat category index")
    return out
def extract(j,filters):
    ids=j["id"];sizes=j["size"]
    need(len(ids)==len(sizes) and len(ids)==len(set(ids)) and set(ids)==set(filters)|{"time"} and all(type(n)==int and n>0 for n in sizes),"JSON-stat dimensions")
    ix={k:categories(j,k,n) for k,n in zip(ids,sizes)}
    need(all(v in ix[k] for k,v in filters.items()),"JSON-stat exact key absent")
    strides={k:math.prod(sizes[i+1:]) for i,k in enumerate(ids)}
    base=sum(ix[k][v]*strides[k] for k,v in filters.items())
    vals=j["value"];result={}
    for t,i in ix["time"].items():
        offset=base+i*strides["time"]
        v=vals.get(str(offset)) if isinstance(vals,dict) else vals[offset]
        if v is None:continue
        d=period(t,filters["freq"]);q=Decimal(str(v))
        need(d not in result and q.is_finite(),"JSON-stat finite unique value")
        result[d]=q
    return result
def compare(e,j,cutoff):
    dims=e["current_source_dimensions"];key=e["dimension_key"].split(",")
    need(len(dims)==len(key) and len(dims)==len(set(dims)),"source key dimensions")
    filters=dict(zip(dims,key))
    need(filters["geo"]=="EA21" and filters["freq"] in {"M","Q"},"source geography and frequency")
    values=extract(j,filters)
    factor=Decimal("0.001") if e["dataset"]=="bop_eu6_m" else Decimal(1)
    if factor!=1:need(filters["currency"]=="MIO_EUR" and e["unit"]=="Miliardi EUR, SCA","conversion identity")
    need(len(e["current_periods"])==len(e["current_values"]) and len(e["current_periods"])==len(set(e["current_periods"])),"TSV evidence periods")
    expected={d:Decimal(v) for d,v in zip(e["current_periods"],e["current_values"])}
    need(len(expected)>=20,"minimum historical comparison")
    tail={x["period"]:Decimal(x["value"]) for x in e["new_values"]}
    need(not(set(expected)&set(tail)),"tail overlaps")
    expected.update(tail)
    lo=min(expected)
    actual={d:v*factor for d,v in values.items() if d>=lo and ending(d,filters["freq"])<=cutoff}
    common=set(expected)&set(actual)
    diff=[d for d in common if expected[d]!=actual[d]]
    return {"status":"CURRENT_FORMATS_MATCH" if actual==expected else "CURRENT_FORMATS_DIFFER","overlap":len(common),"different":len(diff),"missing_json":len(set(expected)-set(actual)),"extra_json":len(set(actual)-set(expected)),"new_values":len(tail),"first_release_PIT_certified":False,"original_archive_bytes_verified":False}
def review(evidence,cutoff):
    groups=defaultdict(list);blocked=[]
    for e in evidence:
        if e["review_class"] not in {"PARTIAL_REVISION_ORIGINAL_ARCHIVE_REQUIRED","ACTIVE_EDITION_REPLAY"}:continue
        if not (e["dataset"] in DATASETS and e["currency"]=="EUR" and digest(e["current_source_sha256"])):
            blocked.append({"currency":e["currency"],"site_index":e["site_index"],"dataset":e["dataset"],"dimension_key":e["dimension_key"],"tsv_sha256":e["current_source_sha256"],"status":"BLOCKED_UNREVIEWED_SCOPE","reason":"No approved second-format review contract; retain current history","first_release_PIT_certified":False,"original_archive_bytes_verified":False})
            continue
        groups[e["dataset"]].append(e)
    def one(item):
        dataset,rows=item
        params={"lang":["EN"],"sinceTimePeriod":[min(min(e["current_periods"]) for e in rows)]}
        for e in rows:
            for k,v in zip(e["current_source_dimensions"],e["dimension_key"].split(",")):
                params.setdefault(k,[]).append(v)
        query=urlencode([(k,v) for k,vs in params.items() for v in sorted(set(vs))])
        url="https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"+dataset+"?"+query
        try:
            raw,h=get(url);j=json.loads(raw);error=None
        except Exception as ex:j=None;h=None;error=str(ex)[:220]
        out=[]
        for e in rows:
            r={"currency":e["currency"],"site_index":e["site_index"],"dataset":dataset,"dimension_key":e["dimension_key"],"tsv_sha256":e["current_source_sha256"],"json_sha256":h,"json_url":url}
            try:
                need(j is not None,error or "JSON unavailable")
                r.update(compare(e,j,cutoff))
            except Exception as ex:r.update(status="BLOCKED_SECOND_FORMAT",reason=str(ex)[:220])
            out.append(r)
        return out
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=[r for group in pool.map(one,sorted(groups.items())) for r in group]
    rows.extend(blocked)
    need(len(rows)==sum(map(len,groups.values()))+len(blocked),"review row conservation")
    return {"publication":False,"new_admissions":0,"original_archive_bytes_verified":False,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows}
