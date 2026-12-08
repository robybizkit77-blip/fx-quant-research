"""Japan: direct BoJ and FRED/BIS checks, and separate e-Stat workbook inventory."""
import copy,json,re,urllib.parse,calendar,math
from datetime import date
from decimal import Decimal
from validation.visual28_guarded_append_v1 import PAT,ENGINE_URL,need,sha,snapshot,day,digest,verify_shared_registry,SHARED_REGISTRY
from validation.visual28_liquidity_batch_v1 import get,compare
from validation.visual28_fred_us_v1 import direct as fred_direct

BOJ=[
 ("JP_BANK_CREDIT_DOMESTIC_BANKS_history_value","Credito bancario","100 million yen","M","MD11","DLCLAEDBLTTO","Outstanding Loans and Bills Discounted/End of Period/Banking Accounts, Trust Accounts and Overseas Office Accounts/Domestically Licensed Banks"),
 ("JP_MONETARY_BASE_history_value","Base monetaria","100 million yen","M","MD01","MABS1AN11","Monetary Base/Average Amounts Outstanding"),
 ("JP_BOJ_CURRENT_ACCOUNT_BALANCES_history_value","BoJ — current account balances","100 million yen","M","MD01","MABS1AN113","Monetary Base/Current Account Balances/Average Amounts Outstanding"),
 ("JP_M2_SA_history_value","M2","100 million yen","M","MD02","MAM1XAM2M2MO","M2/Average Amounts Outstanding/Seasonally Adjusted/Money Stock"),
 ("JP_TANKAN_LENDING_ATTITUDE_history_value","Tankan — lending attitude","% points","Q","CO","TK99F0000612GCQ00000","D.I./Lending Attitude/All Enterprises/All industries/Actual result"),
 ("JP_BOJ_TANKAN_LEAD_INDICATORS_history_Large_Manufacturing_Actual","Tankan grandi manifatturi — attuale","","Q","CO","TK99F1000601GCQ01000","D.I./Business Conditions/Large Enterprises/Manufacturing/Actual result"),
 ("JP_BOJ_TANKAN_LEAD_INDICATORS_history_Large_Nonmanufacturing_Actual","Tankan grandi non-manifatturi — attuale","","Q","CO","TK99F2000601GCQ01000","D.I./Business Conditions/Large Enterprises/Nonmanufacturing/Actual result")]
FRED=[
 ("JP_BOJ_TOTAL_ASSETS_history_value","BoJ — totale attivi","100 million yen","JPNASSETS","FRED_BOJ_CURRENT_REVISED_HISTORY_NOT_PIT"),
 ("JP_YEN_BROAD_NEER_history_value","JPY nominal effective exchange rate","Index 2020=100","NBJPBIS","FRED_BIS_CURRENT_REVISED_HISTORY_NOT_PIT")]
ESTAT=[
 ("JP_IIP_history_value","ESTAT_METI_IIP_1000000000_SA_2020","000040172363","source_workbook_sha256"),
 ("JP_RETAIL_history_value","ESTAT_METI_RETAIL_SA_2020","000031387999","source_workbook_sha256"),
 ("JP_CPI_CORE_YOY_history_value","ESTAT_JP_2025_CORE_0161_YOY","000040482953","source_sha256"),
 ("JP_EMPLOYED_history_value","ESTAT_LFS_1A1_EMPLOYED_BOTH_SEXES_SA","000031831358","source_workbook_sha256")]
def period(d,f):
    need(type(d)==str,"date type")
    if f=="Q":
        m=re.fullmatch(r"(\d{4})-Q([1-4])",d)
        if m:return d
        m=re.fullmatch(r"(\d{4})[-/](03|06|09|12)(?:-01)?",d)
        need(m is not None,"quarter anchor")
        return f"{m[1]}-Q{int(m[2])//3}"
    need(re.fullmatch(r"\d{4}-\d{2}(?:-01)?",d)!=None,"month anchor")
    date.fromisoformat(d[:7]+"-01")
    return d[:7]
def ending(d,f):
    if f=="Q":y,m=int(d[:4]),int(d[-1])*3
    else:y,m=map(int,d.split("-"))
    return date(y,m,calendar.monthrange(y,m)[1])
def format_period(d,f,old):
    if f=="M":return d+"-01" if len(old)==10 else d
    if "-Q" in old:return d
    y,q=int(d[:4]),int(d[-1]);m=q*3
    return f"{y}/{m:02d}" if "/" in old else f"{y}-{m:02d}"+("-01" if len(old)==10 else "")
def history(r,f):
    ds,vs=r["dates"],r["values"];keys=[period(d,f) for d in ds]
    need(keys and len(keys)==len(vs) and keys==sorted(set(keys)),"history order/duplicates")
    need(all(type(v) in (float,int) and math.isfinite(v) for v in vs),"history values")
    need(r["last_date"]==ds[-1] and r["last_value"]==vs[-1],"history summary")
    return dict(zip(keys,vs))
def pair(data,up,ident):
    hits=[(i,r) for i,r in enumerate(data["macro"]["JPY"]) if r.get("engine_series_id")==ident]
    src=[r for r in up["JPY"] if r["id"]==ident]
    need(len(hits)==len(src)==1,"unique JPY identity")
    i,s=hits[0];return i,s,src[0]
def metadata(r,code,title,f,unit):
    expected="MONTHLY" if f=="M" else "QUARTERLY"
    need(r["SERIES_CODE"]==code and r["NAME_OF_TIME_SERIES"]==title and r["FREQUENCY"]==expected,"BoJ live identity/title/frequency")
    u=str(r["UNIT"])
    norm=" ".join(u.casefold().split())
    if f=="M":need(norm in ("100 million yen","hundred million yen","hundreds of millions of yen","100 millions of yen","100 millions yen"),"BoJ live unit "+u)
    else:need(norm in ("% points","percentage points","percent points","% point","percentage point","percent point","d.i. (% points)","d.i., % points"),"BoJ live DI unit "+u)
    return u
def direct_boj(db,code,title,f,unit,b,cutoff):
    start=min(b).replace("-","") if f=="M" else min(b)[:4]+f"{int(min(b)[-1]):02d}"
    stop=cutoff.strftime("%Y%m") if f=="M" else f"{cutoff.year}{(cutoff.month-1)//3+1:02d}"
    url="https://www.stat-search.boj.or.jp/api/v1/getDataCode?"+urllib.parse.urlencode({"format":"json","lang":"en","db":db,"startDate":start,"endDate":stop,"code":code})
    raw,h=get(url);j=json.loads(raw)
    need(str(j.get("STATUS"))=="200" and j.get("NEXTPOSITION") in (None,""),"BoJ response status")
    rs=j["RESULTSET"];need(isinstance(rs,list) and len(rs)==1,"BoJ response unique")
    r=rs[0]
    print("VISUAL28_BOJ_METADATA",json.dumps({k:r.get(k) for k in ("SERIES_CODE","NAME_OF_TIME_SERIES","UNIT","FREQUENCY")},ensure_ascii=False),flush=True)
    u=metadata(r,code,title,f,unit)
    vs=r["VALUES"];ds=vs["SURVEY_DATES"];vals=vs["VALUES"]
    need(len(ds)==len(vals),"BoJ data lengths")
    result={}
    for d,v in zip(ds,vals):
        if v in (None,"","NA","--"):continue
        d=str(d)
        need(re.fullmatch(r"\d{6}",d)!=None,"BoJ period format "+d)
        if f=="M":key=d[:4]+"-"+d[4:];date.fromisoformat(key+"-01")
        else:need(1<=int(d[4:])<=4,"BoJ quarter code");key=d[:4]+"-Q"+str(int(d[4:]))
        x=Decimal(str(v));need(x.is_finite() and key not in result,"BoJ data identity");result[key]=x
    need(set(b)<=set(result),"BoJ direct missing observations")
    need(all(Decimal(str(v))==result[d] for d,v in b.items()),"BoJ direct discrepancy")
    return {"direct_source_checked":True,"official_overlap":len(b),"direct_json_sha256":h,"official_unit":u,"source_url":url}
def append(r,tail,f,receipt=None):
    out=copy.deepcopy(r);a=history(r,f)
    out["dates"] += [format_period(d,f,r["last_date"]) for d,_ in tail]
    out["values"] += [v for _,v in tail]
    out.update(last_date=out["dates"][-1],last_value=out["values"][-1])
    if "observation_count" in out:out["observation_count"]=len(out["dates"])
    if receipt is not None:out["staging_update_receipt"]=receipt
    need(history(out,f)==a|dict(tail),"append scope")
    return out
def one(data,up,raw,cutoff,blob,spec,kind):
    ident=spec[0];i,s,r=pair(data,up,ident);p=r["current_vintage_provenance"]
    print("VISUAL28_JPY_SITE_META",json.dumps({"id":ident,"source_url":s.get("source_url"),"source_series_id":s.get("source_series_id"),"label":s.get("label"),"unit":s.get("unit"),"frequency":s.get("frequency")},ensure_ascii=False),flush=True)
    need(p["source_series_first_release_PIT_certified"] is False and day(p["runner_first_seen_utc"][:10])<=cutoff,"receipt chronology")
    url=p["source_url"];u=urllib.parse.urlparse(url);q=urllib.parse.parse_qs(u.query)
    need(u.scheme=="https" and not u.username and not u.password and not u.port,"source URL")
    if kind=="BOJ":
        ident,label,unit,f,db,code,title=spec
        need(p["status"]=="BOJ_CURRENT_REVISED_HISTORY_NOT_PIT" and p["source_series_id"]==code and p["source_title"]==title and digest(p["source_json_sha256"]),"BoJ provenance")
        need(u.hostname=="www.stat-search.boj.or.jp" and u.path=="/api/v1/getDataCode" and all(q.get(k)==[v] for k,v in {"db":db,"code":code,"format":"json","lang":"en"}.items()),"BoJ upstream route")
        need(r["frequency"]==(f if unit else ""),"BoJ frequency")
        site_id=ident if ident in ("JP_BANK_CREDIT_DOMESTIC_BANKS_history_value","JP_MONETARY_BASE_history_value","JP_M2_SA_history_value") else None
        need(s["source_url"]==ENGINE_URL and s.get("source_series_id")==site_id,"BoJ site source identity")
        receipt={"source_series_id":code,"engine_json_sha256":p["source_json_sha256"]}
    else:
        ident,label,unit,code,status=spec;f="M"
        need(p["status"]==status and p["source_series_id"]==code and url=="https://fred.stlouisfed.org/series/"+code and digest(p["source_csv_sha256"]),"FRED Japan provenance")
        site_url=url if ident=="JP_YEN_BROAD_NEER_history_value" else ENGINE_URL
        need(r["frequency"]=="M" and s["source_url"]==site_url and s.get("source_series_id") is None,"FRED Japan site source identity")
        receipt={"source_series_id":code,"engine_csv_sha256":p["source_csv_sha256"]}
    need(s["label"]==r["label"]==label and s["unit"]==r["unit"]==unit and s["frequency"]=={"M":"monthly","Q":"quarterly"}[f],"Japan label/unit/frequency")
    a,b=history(s,f),history(r,f)
    need(s["observation_count"]==len(a) and ending(max(a),f)<=cutoff and ending(max(b),f)<=cutoff,"date/count")
    overlap=compare(a,b);tail=sorted((d,v) for d,v in b.items() if d>max(a))
    receipt.update(status="UNPUBLISHED_SHADOW" if tail else "DIRECT_SOURCE_MATCH_NO_NEW_DATA",currency="JPY",id=ident,overlap_exact=overlap,added=len(tail),last_date=s["last_date"],upstream_blob=blob,first_release_PIT_certified=False)
    receipt.update(direct_boj(db,code,title,f,unit,b,cutoff) if kind=="BOJ" else fred_direct(code,min(b),b,f))
    receipt["direct_source_checked"]=True
    if not tail:return receipt
    out=append(s,tail,f,receipt)
    registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    for link in registry:
        if link["c"]!="JPY" or link["macro_identity"].get("engine_series_id")!=ident:continue
        view=data[link["section"]]["JPY"][link["k"]]
        need(all(view.get(k)==v for k,v in link["view_identity"].items()),"linked identity")
        va=history(view,f)
        need({d:v for d,v in a.items() if min(va)<=d<=max(va)}==va and max(va)==max(a),"linked history")
        data[link["section"]]["JPY"][link["k"]]=append(view,tail,f)
    data["macro"]["JPY"][i]=out;receipt["last_date"]=out["last_date"]
    return receipt
def diagnostics(data,up):
    rows=[]
    for ident,code,table,hashkey in ESTAT:
        try:
            _,s,r=pair(data,up,ident);p=r["current_vintage_provenance"]
            u=urllib.parse.urlparse(p["source_url"])
            need(u.scheme=="https" and u.hostname=="www.e-stat.go.jp" and urllib.parse.parse_qs(u.query).get("statInfId")==[table] and p["source_series_id"]==code and digest(p[hashkey]),"e-Stat provenance")
            a,b=history(s,"M"),history(r,"M")
            n=compare(a,b)
            rows.append({"id":ident,"status":"REVIEW_ONLY_WORKBOOK_PARSER_PENDING","overlap_exact":n,"site_last":s["last_date"],"upstream_last":r["last_date"],"source_table":table,"added":0})
        except Exception as e:rows.append({"id":ident,"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250],"added":0})
    for ident,reason in [("JP_BOJ_RESERVE_BALANCES_history_value","BOJ_WORKBOOK_COLUMN_CONTRACT_PENDING"),("JP_M3_SA_history_value","NATIVE_HISTORY_RECEIPT_NEEDS_DIRECT_BOJ_SOURCE"),("JP_CPI_HEADLINE_YOY_history_value","SOURCE_RECEIPT_MISSING"),("JP_UNEMP_RATE_history_value","SOURCE_RECEIPT_MISSING")]:
        _,s,r=pair(data,up,ident)
        rows.append({"id":ident,"status":"REVIEW_ONLY","reason":reason,"site_last":s["last_date"],"upstream_last":r["last_date"],"added":0})
    return rows
def extend(raw,candidate,up,cutoff,blob):
    data=snapshot(candidate);original=copy.deepcopy(data);reports=[]
    for kind,specs in (("BOJ",BOJ),("FRED",FRED)):
        for spec in specs:
            stage=copy.deepcopy(data)
            try:
                r=one(stage,up,raw,cutoff,blob,spec,kind)
                need(verify_shared_registry(raw,stage)==46,"JPY shared registry")
                data=stage;reports.append(r)
            except Exception as e:reports.append({"currency":"JPY","id":spec[0],"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250],"added":0})
    review=diagnostics(data,up)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(count(data)-count(original)==sum(r["added"] for r in reports),"JPY conservation")
    if data==original:return candidate,reports,review
    m=PAT.search(candidate)
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
    out=candidate[:m.start(1)]+payload+candidate[m.end(1):]
    need(PAT.sub(b"",out)==PAT.sub(b"",raw) and snapshot(out)==data,"JPY HTML integrity")
    return out,reports,review
