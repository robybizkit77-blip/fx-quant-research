"""Canada: pinned BoC Valet series and StatCan diagnostic review."""
import copy,json,urllib.parse
from decimal import Decimal
from validation.visual28_guarded_append_v1 import PAT,ENGINE_URL,need,sha,snapshot,day,digest,verify_shared_registry,SHARED_REGISTRY
from validation.visual28_liquidity_batch_v1 import get,compare
from validation.visual28_eurostat_ecb_v1 import history,ending,append
SPECS=[
 ("CA_MORTGAGE_OUTSTANDING_UNINSURED_history_value","Mutui uninsured outstanding","CAD millions","M","V122667742","Residential mortgages, uninsured, Total","Mortgages - Outstanding balances"),
 ("CA_BUSINESS_LOANS_OUTSTANDING_history_value","Prestiti alle imprese","CAD millions","M","V122667770","Business loans, Total","Credit extended to corporate sector - Outstanding balances"),
 ("CA_SLOS_MORTGAGE_LENDING_history_value","SLOS — condizioni mutui","Balance of opinion","Q","SLOS_ML_LEND","Mortgage lending conditions","Mortgage lending: overall lending conditions (average of price and non-price lending conditions for insured mortgages, uninsured mortgages and HELOCs combined)"),
 ("CA_SLOS_BUSINESS_LENDING_history_value","SLOS — condizioni credito imprese","Balance of opinion","Q","SLOS_BUS_LEND","Overall business lending conditions","Business lending: overall lending conditions (average of price and non-price lending conditions for small business, commercial and corporate combined)"),
 ("CA_BOC_TOTAL_ASSETS_history_value","BoC — totale attivi","CAD millions","M","V36651","Total assets","Assets"),
 ("CA_M2PP_SA_history_value","M2++","CAD millions","M","V41552801","M2++ (gross) (Seasonally adjusted)","M2++ (gross)"),
 ("CA_SETTLEMENT_BALANCES_history_value","Settlement balances","CAD millions","M","V41886561","Members of Payments Canada","Liabilities and equity - Canadian dollar deposits")]
STATCAN=[
 ("CA_REAL_GDP_M_history_value","36100434","v65201210"),
 ("CA_CPI_MEDIAN_YOY_history_value","18100256","v108785714"),
 ("CA_CPI_TRIM_YOY_history_value","18100256","v108785715"),
 ("CA_EMPLOYMENT_history_value","14100287","v2062811")]
def pair(data,up,ident):
    hits=[(i,r) for i,r in enumerate(data["macro"]["CAD"]) if r.get("engine_series_id")==ident]
    src=[r for r in up["CAD"] if r["id"]==ident]
    need(len(hits)==len(src)==1,"CAD unique identity")
    i,s=hits[0];return i,s,src[0]
def qperiod(d,f):
    if f=="M":
        need(len(d)==10 and d.endswith("-01"),"Valet month anchor");return day(d).isoformat()[:7]
    need(len(d)==10 and d[5:] in ("01-01","04-01","07-01","10-01"),"Valet quarter anchor")
    return d[:4]+"-Q"+str((int(d[5:7])-1)//3+1)
def hist(r,f):
    if f=="M":return history(r,f)
    q=copy.deepcopy(r)
    q["dates"]=[qperiod(d,f) if len(d)==10 else d for d in r["dates"]];q["last_date"]=q["dates"][-1]
    return history(q,f)
def add(r,tail,f,receipt=None):
    if f=="M" or "-Q" in r["last_date"]:return append(r,tail,f,receipt)
    old=hist(r,f);out=copy.deepcopy(r)
    out["dates"] += [d[:4]+f"-{(int(d[-1])-1)*3+1:02d}-01" for d,_ in tail]
    out["values"] += [v for _,v in tail]
    out.update(last_date=out["dates"][-1],last_value=out["values"][-1])
    if "observation_count" in out:out["observation_count"]=len(out["dates"])
    if receipt is not None:out["staging_update_receipt"]=receipt
    need(hist(out,f)==old|dict(tail),"CAD append scope")
    return out
def one(data,up,raw,cutoff,blob,spec):
    ident,label,unit,f,code,title,desc=spec
    i,s,r=pair(data,up,ident);p=r["current_vintage_provenance"]
    need(s["label"]==r["label"]==label and s["unit"]==r["unit"]==unit and s["frequency"]=={"M":"monthly","Q":"quarterly"}[f] and r["frequency"]==f,"CAD label/unit/frequency")
    url="https://www.bankofcanada.ca/valet/observations/"+code+"/json"
    u=urllib.parse.urlparse(p["source_url"])
    need(u.scheme=="https" and u.hostname=="www.bankofcanada.ca" and not u.username and not u.password and not u.port and u.path=="/valet/observations/"+code+"/json","Valet route")
    need(s["source_url"] in (ENGINE_URL,url,p["source_url"],"https://www.bankofcanada.ca/valet/series/"+code) and s.get("source_series_id") in (ident,None,code),"CAD site source identity")
    meta=p["source_metadata"]
    need(p["status"]=="BOC_CURRENT_REVISED_HISTORY_NOT_PIT" and p["source_series_id"]==code and p["source_series_first_release_PIT_certified"] is False and digest(p["source_json_sha256"]) and day(p["runner_first_seen_utc"][:10])<=cutoff,"Valet receipt")
    need(meta["label"]==title and meta["description"]==desc and meta["dateFormat"]=={"M":"monthly","Q":"quarterly"}[f],"Valet source definition")
    a,b=hist(s,f),hist(r,f)
    need(s["observation_count"]==len(a) and ending(max(a),f)<=cutoff and ending(max(b),f)<=cutoff,"CAD date/count")
    overlap=compare(a,b);tail=sorted((d,v) for d,v in b.items() if d>max(a))
    start=min(b)+"-01" if f=="M" else min(b)[:4]+f"-{(int(min(b)[-1])-1)*3+1:02d}-01"
    src=url+"?"+urllib.parse.urlencode({"start_date":start})
    rb,h=get(src);j=json.loads(rb)
    live=j["seriesDetail"][code]
    need(live==meta,"Valet live definition changed")
    values={}
    for z in j["observations"]:
        if code not in z:continue
        v=z[code].get("v")
        if v in ("",None):continue
        d=qperiod(z["d"],f);x=Decimal(v)
        need(d not in values and x.is_finite(),"Valet unique finite value");values[d]=x
    need(set(b)<=set(values) and all(Decimal(str(v))==values[d] for d,v in b.items()),"Valet direct values differ")
    receipt={"status":"UNPUBLISHED_SHADOW" if tail else "DIRECT_SOURCE_MATCH_NO_NEW_DATA","currency":"CAD","id":ident,"source_series_id":code,"source_url":src,"direct_json_sha256":h,"official_overlap":len(b),"overlap_exact":overlap,"added":len(tail),"last_date":s["last_date"],"upstream_blob":blob,"first_release_PIT_certified":False}
    if not tail:return receipt
    # Metadata from Valet lacks numeric unit declarations for these series.
    # Preserve the tested baseline; require independent unit verification before admitting a tail.
    receipt.update(status="BLOCKED_UNIT_CERTIFICATION",prospective_new=len(tail),added=0)
    return receipt
def diagnostics(data,up):
    rows=[]
    for ident,table,vector in STATCAN:
        _,s,r=pair(data,up,ident);p=r["current_vintage_provenance"]
        need(p["source_table"]==table and p["source_vector"]==vector and digest(p["source_csv_sha256"]),"StatCan receipt")
        z={"id":ident,"status":"REVIEW_ONLY_STATCAN_VECTOR_PARSER_PENDING","table":table,"vector":vector,"added":0}
        try:z["overlap_exact"]=compare(hist(s,"M"),hist(r,"M"))
        except Exception as e:z["reason"]=str(e)[:160]
        rows.append(z)
    for ident,reason in [("CA_RETAIL_VOLUME_history_value","ENGINE_UNIT_MILLION_CAD_CONFLICTS_WITH_FISHER_VOLUME_INDEX"),("CA_BUSINESS_LOAN_RATE_NEW_history_value","RATE_LABEL_CONFLICTS_WITH_FUNDS_ADVANCED_DESCRIPTION"),("CA_CEER_BROAD_NOMINAL_history_value","BASE_YEAR_CONFLICT"),("CA_CPI_HEADLINE_YOY_history_value","SOURCE_RECEIPT_MISSING"),("CA_UNEMP_RATE_history_value","SOURCE_RECEIPT_MISSING"),("CA_BOC_BOS_LEAD_INDICATORS_history_BOS_Indicator","REESTIMATED_QUARTERLY"),("CA_BOC_BOS_LEAD_INDICATORS_history_BOS_Price_Indicator","REVISED_SURVEY_HISTORY"),("CA_BOC_BOS_LEAD_INDICATORS_history_BOS_Activity_Indicator","REVISED_SURVEY_HISTORY")]:
        _,s,r=pair(data,up,ident);rows.append({"id":ident,"status":"REVIEW_ONLY","reason":reason,"site_last":s["last_date"],"engine_last":r["last_date"],"added":0})
    return rows
def extend(raw,candidate,up,cutoff,blob):
    data=snapshot(candidate);reports=[]
    for spec in SPECS:
        try:reports.append(one(data,up,raw,cutoff,blob,spec))
        except Exception as e:reports.append({"currency":"CAD","id":spec[0],"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250],"added":0})
    review=diagnostics(data,up)
    need(verify_shared_registry(raw,data)==46 and all(r["added"]==0 for r in reports),"CAD review conservation")
    return candidate,reports,review
