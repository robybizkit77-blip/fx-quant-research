"""Two RBA series reconciled with independently reconstructed ABS historical editions."""
import base64,copy,io,json
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from urllib.parse import urljoin
from openpyxl import load_workbook
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_abs_inventory_v1 import archive,Links,scan,HOST
from validation.visual28_rba_residual_v1 import values
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
SPECS=json.loads("[{\"i\":127,\"label\":\"Permessi edilizi privati non residenziali · valore\",\"id\":\"GISPSNBA\",\"unit\":\"Milioni AUD, NSA\",\"f\":\"monthly\",\"source\":\"https://www.rba.gov.au/statistics/tables/csv/h3-data.csv\",\"meta\":{\"title\":\"Private non-residential building approvals\",\"description\":\"Private non-residential building approvals; Current price\",\"frequency\":\"Monthly\",\"type\":\"Original\",\"units\":\"$ million\",\"source\":\"ABS\"},\"provenance\":{\"source_files\":[{\"file\":\"h3-data.csv\",\"sha256\":\"b0273e097e17a77831d6d6f34d478a957a5853aedc65fd26c3841aea7be8616f\"}],\"source_series_ids\":[\"GISPSNBA\"],\"definition\":\"Private non-residential building approvals; Current price\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"commercial_redistribution_verified\":false,\"derived\":false,\"publisher\":\"ABS\",\"publication_date\":\"11-Nov-2026\"},\"route\":{\"checked_as_of\":\"2026-12-01\",\"automatic_sync_approved\":false,\"status\":\"official_archive_manual_import_verified\",\"source_url\":\"https://www.rba.gov.au/statistics/tables/csv/h3-data.csv\"},\"n\":315,\"old_hash\":\"204105d670c13875b571c1dcf94d7ee6f734b0eefcfcfde95a83a8bd73e99dd6\",\"current_hash\":\"092f6fda0bbde55d48458dc37ab301d377e0b21dd8298837ae90f7cd39c88ce1\",\"revised\":14,\"tail\":[\"2026-10\"],\"old\":{\"url\":\"https://www.abs.gov.au/statistics/industry/building-and-construction/building-approvals-australia/sep-2026/87310042.xlsx\",\"sha\":\"3055d055223a452eebc74fa796d2ad92e46d2dcb2a438e8330c0dfe97bfd26e7\",\"id\":\"A420545R\",\"title\":\"Total value of building jobs ;  Private Sector ;  Total Non-residential ;  Total Work ;\",\"unit\":\"$'000\",\"type\":\"Original\",\"frequency\":\"Month\",\"transform\":\"thousands_to_millions\",\"overlap\":315,\"missing\":0,\"different\":0,\"latest\":\"6364\"},\"cur\":{\"url\":\"https://www.abs.gov.au/statistics/industry/building-and-construction/building-approvals-australia/oct-2026/87310042.xlsx\",\"sha\":\"07c6e1ce495f323c2d702d414e881844946a7a1b51eaa8edfefce2994a783af9\",\"id\":\"A420545R\",\"title\":\"Total value of building jobs ;  Private Sector ;  Total Non-residential ;  Total Work ;\",\"unit\":\"$'000\",\"type\":\"Original\",\"frequency\":\"Month\",\"transform\":\"thousands_to_millions\",\"overlap\":316,\"missing\":0,\"different\":0,\"latest\":\"5639\"}},{\"i\":122,\"label\":\"Costo unitario lavoro non agricolo YoY\",\"id\":\"GNFULCYP\",\"unit\":\"% YoY SA\",\"f\":\"quarterly\",\"source\":\"https://www.rba.gov.au/statistics/tables/csv/h4-data.csv\",\"meta\":{\"title\":\"Year-ended non-farm unit labour costs growth\",\"description\":\"Non-farm nominal unit labour costs; Year-ended change (in per cent)\",\"frequency\":\"Quarterly\",\"type\":\"Seasonally adjusted\",\"units\":\"Per cent\",\"source\":\"ABS\"},\"provenance\":{\"source_files\":[{\"file\":\"h4-data.csv\",\"sha256\":\"99ce1279394dd0475f5255effc5898f53c149ccf62cd2ab8432c42cceb153d1e\"}],\"source_series_ids\":[\"GNFULCYP\"],\"definition\":\"Non-farm nominal unit labour costs; Year-ended change (in per cent)\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"commercial_redistribution_verified\":false,\"derived\":false,\"publisher\":\"ABS\",\"publication_date\":\"03-Sep-2026\"},\"route\":{\"checked_as_of\":\"2026-12-01\",\"automatic_sync_approved\":false,\"status\":\"official_archive_manual_import_verified\",\"source_url\":\"https://www.rba.gov.au/statistics/tables/csv/h4-data.csv\"},\"n\":146,\"old_hash\":\"7d915b3ccd83daf91e4b9c036e2333c0e062a2d0babf067c8a5bb836abde1d67\",\"current_hash\":\"2c19d6e1bfe00963fa9aa2e96897ea7cb981c33fa92637f7a7394c563720f78d\",\"revised\":101,\"tail\":[\"2026-Q3\"],\"old\":{\"url\":\"https://www.abs.gov.au/statistics/economy/national-accounts/australian-national-accounts-national-income-expenditure-and-product/jun-2026/5206042_Unit_Labour_Costs.xlsx\",\"sha\":\"db9a0986d8c460713c0765d1b9dd8cc9b8a0ff12d2f56f066a3fc2e7002a8607\",\"id\":\"A2433074L\",\"title\":\"Unit labour cost - Nominal - Non-farm ;\",\"unit\":\"Index Numbers\",\"type\":\"Seasonally Adjusted\",\"frequency\":\"Quarter\",\"transform\":\"yoy_level\",\"overlap\":146,\"missing\":0,\"different\":0,\"latest\":\"3.5\"},\"cur\":{\"url\":\"https://www.abs.gov.au/statistics/economy/national-accounts/australian-national-accounts-national-income-expenditure-and-product/sep-2026/5206042_Unit_Labour_Costs.xlsx\",\"sha\":\"54e8973d33266e1dca06a6338308003277d80e295f6ca947055fd65856a31478\",\"id\":\"A2433074L\",\"title\":\"Unit labour cost - Nominal - Non-farm ;\",\"unit\":\"Index Numbers\",\"type\":\"Seasonally Adjusted\",\"frequency\":\"Quarter\",\"transform\":\"yoy_level\",\"overlap\":147,\"missing\":0,\"different\":0,\"latest\":\"2.9\"}}]")
STATUS="RBA_ABS_RECONCILED"
LIMIT=12_000_000
def fingerprint(v):
    return sha(json.dumps([[k,str(v[k].normalize())] for k in sorted(v)],separators=(",",":")).encode())
def pack(u):
    b,h=get(u);need(0<len(b)<=LIMIT and sha(b)==h,"source bytes")
    return {"status":"ACQUIRED","sha":h,"b64":base64.b64encode(b).decode()}
def unpack(e):
    b=base64.b64decode(e["b64"],validate=True)
    need(0<len(b)<=LIMIT and sha(b)==e["sha"],"source digest")
    return b
def discover(raw,u,source):
    root,name=archive(source);need(u=="https://"+HOST+root+"/latest-release","release route")
    p=Links();p.feed(raw.decode("utf-8-sig"));matches=set()
    for href in p.links:
        v=urljoin(u,href)
        try:
            if archive(v)==(root,name):matches.add(v)
        except Exception:continue
    need(len(matches)==1,"latest release identity")
    return next(iter(matches))
def acquire(data,cutoff):
    rows={};cache={}
    for s in SPECS:
        try:
            root,_=archive(s["cur"]["url"]);page="https://"+HOST+root+"/latest-release"
            for u in (s["source"],page,s["old"]["url"]):
                if u not in cache:cache[u]=pack(u)
            cur=discover(unpack(cache[page]),page,s["cur"]["url"])
            if cur not in cache:cache[cur]=pack(cur)
            rows[str(s["i"])]={"status":"ACQUIRED","page":page,"current":cur}
        except Exception as e:rows[str(s["i"])]={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows,"sources":cache}
def abs_values(e,p,f):
    wb=load_workbook(io.BytesIO(unpack(e)),read_only=True,data_only=True)
    try:found=scan(wb,[(0,{"source_series_id":p["id"]})])
    finally:wb.close()
    hits=found[p["id"]];need(len(hits)==1,"ABS unique series")
    x=hits[0];need(all(x[k]==p[k] for k in ("title","unit","type","frequency")),"ABS exact definition")
    v={}
    for dt,q in x["values"]:
        need(type(q) in (float,int),"ABS numeric")
        k=dt.strftime("%Y-%m") if f=="M" else f"{dt.year}-Q{(dt.month-1)//3+1}"
        need(k not in v and Decimal(str(q)).is_finite(),"ABS unique period");v[k]=Decimal(str(q))
    out={}
    for k,q in v.items():
        if p["transform"]=="thousands_to_millions":out[k]=(q/1000).quantize(Decimal("1"),rounding=ROUND_HALF_UP)
        else:
            need(p["transform"]=="yoy_level","known transform")
            prev=str(int(k[:4])-1)+k[4:]
            if prev in v and v[prev]!=0:out[k]=(100*(q/v[prev]-1)).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP)
    return out
def promote(data,current,receipt,linked):
    ev=receipt.get("rba_abs_revisions_v1") or {}
    if not ev:return [],{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"]);rows=[];reports=[]
    for p in SPECS:
        i=p["i"];f="Q" if p["f"]=="quarterly" else "M"
        try:
            s=current["macro"]["AUD"][i]
            need(data["macro"]["AUD"][i]==s and ("AUD",i) not in linked and not s.get("engine_series_id"),"independent row")
            need((s["label"],s["source_series_id"],s["unit"],s["frequency"],s["source_url"])==(p["label"],p["id"],p["unit"],p["f"],p["source"]),"site definition")
            need(s["current_vintage_provenance"]==p["provenance"] and s["external_sync_route"]==p["route"],"pinned provenance")
            r=ev["rows"][str(i)];src=ev["sources"];need(r["status"]=="ACQUIRED","source unavailable")
            a=history(s,f);b,released=values(src[p["source"]],p,cutoff)
            u=discover(unpack(src[r["page"]]),r["page"],p["cur"]["url"]);need(u==r["current"],"latest release replay")
            v=abs_values(src[u],p["cur"],f)
            b={k:q for k,q in b.items() if k>=min(a) and ending(k,f)<=cutoff}
            v={k:q for k,q in v.items() if k>=min(a) and ending(k,f)<=cutoff}
            need(b==v and set(a)<=set(b),"ABS and RBA full exact coverage")
            delta=[k for k in a if a[k]!=b[k]];tail=sorted(k for k in b if k>max(a))
            prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
            if first:
                need(src[p["old"]["url"]]["sha"]==p["old"]["sha"] and u==p["cur"]["url"] and src[u]["sha"]==p["cur"]["sha"],"reviewed edition hashes")
                old=abs_values(src[p["old"]["url"]],p["old"],f)
                need(a=={k:q for k,q in old.items() if min(a)<=k<=max(a)},"original ABS history")
                need(fingerprint(a)==p["old_hash"] and fingerprint(b)==p["current_hash"] and len(a)==p["n"] and len(delta)==p["revised"] and tail==p["tail"],"reviewed revision scope")
            else:
                need(fingerprint(history(prior["previous_site_history"],f))==p["old_hash"] and not delta,"new revision requires review")
            if first or tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,f,s["last_date"]) for k in tail]
                out["values"]=[float(b[k]) for k in sorted(b)]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,f)==b,"numeric roundtrip")
                r0=copy.deepcopy(prior) if not first else {"status":STATUS,"first_release_PIT_certified":False,"original_rba_bytes_verified":False,"original_abs_edition_verified":True,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
                r0.setdefault("events",[]).append({"as_of":cutoff.isoformat(),"publication_date":released.isoformat(),"source_url":p["source"],"source_sha256":src[p["source"]]["sha"],"abs_url":u,"abs_sha256":src[u]["sha"],"abs_id":p["cur"]["id"],"old_abs_sha256":p["old"]["sha"],"added":len(tail),"revised":len(delta)})
                out["staging_update_receipt"]=r0;data["macro"]["AUD"][i]=out
                rows.append({"currency":"AUD","site_index":i,"label":p["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
