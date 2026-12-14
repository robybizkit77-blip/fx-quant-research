"""Japanese assets and household loans, exact source and historical protection."""
import base64,copy,csv,io,json,re
from datetime import date,datetime
from decimal import Decimal
from urllib.parse import urlencode
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
SPECS={12:"JP_BOJ_TOTAL_ASSETS_history_value",70:"JP_BOJ_HOUSEHOLD_BANK_LOANS_YOY"}
STATUS="JP_FINANCIAL_REVIEWED_VERIFIED"
def url(i,a,cutoff):
    if i==12:return "https://fred.stlouisfed.org/graph/fredgraph.csv?"+urlencode({"id":"JPNASSETS","cosd":min(a)+"-01"})
    start=str(int(min(a)[:4])-1)+min(a)[5:]
    return "https://www.stat-search.boj.or.jp/api/v1/getDataCode?"+urlencode({"format":"json","lang":"en","db":"MD11","startDate":start,"endDate":cutoff.strftime("%Y%m"),"code":"DLCLAEDBLTPN"})
def acquire(d,cutoff):
    r={"cutoff":cutoff.isoformat(),"rows":{}}
    for i in SPECS:
        try:
            u=url(i,history(d["macro"]["JPY"][i],"M"),cutoff);b,h=get(u);need(sha(b)==h and 0<len(b)<=8000000,"digest")
            r["rows"][str(i)]={"url":u,"sha":h,"b64":base64.b64encode(b).decode()}
        except Exception as e:r["rows"][str(i)]={"error":str(e)[:250]}
    return r
def parse(i,b,cutoff):
    z={}
    if i==12:
        rr=csv.DictReader(io.StringIO(b.decode("utf-8-sig")));need(len(rr.fieldnames)==2 and rr.fieldnames[1]=="JPNASSETS","series identity")
        for r in rr:
            v=r["JPNASSETS"]
            if v in ("","."):continue
            k=r[rr.fieldnames[0]][:7];q=Decimal(v);need(k not in z and q.is_finite(),"unique source period");z[k]=q
        return z
    j=json.loads(b);need(str(j["STATUS"])=="200" and j.get("NEXTPOSITION") in (None,"") and len(j["RESULTSET"])==1,"BoJ response")
    x=j["RESULTSET"][0];need((x["SERIES_CODE"],x["NAME_OF_TIME_SERIES"],x["UNIT"],x["FREQUENCY"],x["CATEGORY"])==("DLCLAEDBLTPN","Outstanding Loans and Bills Discounted/Households/End of Period/Banking Accounts, Trust Accounts and Overseas Office Accounts/Domestically Licensed Banks","100 million yen","MONTHLY","Deposits, Vault Cash, and Loans and Bills Discounted"),"publisher definition")
    need(datetime.strptime(str(x["LAST_UPDATE"]),"%Y%m%d").date()<=cutoff,"publication chronology")
    v=x["VALUES"];need(len(v["SURVEY_DATES"])==len(v["VALUES"]),"array length")
    for k,q in zip(v["SURVEY_DATES"],v["VALUES"]):
        if q in (None,"","NA","--"):continue
        k=str(k);need(re.fullmatch(r"\d{6}",k),"period");k=k[:4]+"-"+k[4:];q=Decimal(str(q));need(k not in z and q.is_finite() and q>0,"unique positive stock");z[k]=q
    return {k:((v/z[str(int(k[:4])-1)+k[4:]]-1)*100).quantize(Decimal("0.000001")) for k,v in z.items() if str(int(k[:4])-1)+k[4:] in z}
def promote(d,current,receipt,linked):
    ev=receipt.get("jp_financial_final_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for i,identity in SPECS.items():
        try:
            s=current["macro"]["JPY"][i];need(d["macro"]["JPY"][i]==s and ("JPY",i) not in linked,"independent scope")
            need(s["frequency"]=="monthly" and (s.get("engine_series_id")==identity if i==12 else s.get("source_series_id")==identity),"site identity")
            if i==12:need(s["unit"]=="100 million yen","asset unit")
            else:need(s["current_vintage_provenance"]["source_series_id"]=="MD11'DLCLAEDBLTPN" and s["current_vintage_provenance"]["transform"]=="100*(stock_t/stock_t-12-1)","loan transformation")
            a=history(s,"M");r=ev["rows"][str(i)];b=base64.b64decode(r["b64"],validate=True)
            need(r["url"]==url(i,a,cutoff) and sha(b)==r["sha"] and 0<len(b)<=8000000,"source evidence")
            z={k:v for k,v in parse(i,b,cutoff).items() if k>=min(a) and ending(k,"M")<=cutoff}
            old={k:v for k,v in z.items() if k<=max(a)};need(set(old)==set(a),"complete overlap")
            delta=[k for k in a if a[k]!=old[k]];tail=sorted(k for k in z if k>max(a));prior=s.get("staging_update_receipt") or {}
            first=prior.get("status")!=STATUS
            if i==12 and first:need(fingerprint(a)=="abc5b42b8df4d0f0af6fbd83a31c078fcaf656c990e0a15936afe46a6255995b" and fingerprint(z)=="3920e2accb4b2a6e6d69dd37c0ea33e299e90a2f0e7681772aa40e594099babe" and delta==["2026-09"] and tail==["2026-11"],"reviewed edition")
            else:need(not delta,"unreviewed historical revision")
            ordinal=lambda k:int(k[:4])*12+int(k[-2:]);need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"monthly continuity")
            if delta or tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"]=[float(z[k]) for k in sorted(z)]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,"M")==z,"numeric roundtrip")
                rec=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":49315291959,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
                rec.setdefault("events",[]).append({"as_of":ev["cutoff"],"source_url":r["url"],"source_sha256":r["sha"],"added":len(tail),"revised":len(delta),"revisions":[[k,str(a[k]),str(z[k])] for k in delta]})
                out["staging_update_receipt"]=rec;d["macro"]["JPY"][i]=out
                rows.append({"currency":"JPY","site_index":i,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
