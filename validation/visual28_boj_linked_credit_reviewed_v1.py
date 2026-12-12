"""Reviewed BoJ domestic bank credit revision and atomic registered credit view."""
import base64,copy,json,re
from datetime import date,datetime
from decimal import Decimal
from urllib.parse import urlencode
from validation.visual28_continuity_v1 import need,sha,same
from validation.visual28_boc_boj_exact_residual_v1 import hist
from validation.visual28_eurostat_direct_bulk_v1 import ending,period,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
from validation.visual28_liquidity_batch_v1 import get
SPEC=json.loads("{\"currency\":\"JPY\",\"i\":6,\"label\":\"Credito bancario\",\"unit\":\"100 million yen\",\"frequency\":\"monthly\",\"id\":\"JP_BANK_CREDIT_DOMESTIC_BANKS_history_value\",\"engine\":\"JP_BANK_CREDIT_DOMESTIC_BANKS_history_value\",\"site_url\":\"https://github.com/robybizkit77-blip/global-macro-fx-quant/blob/main/live_data/sections/MACRO_SERIES.json\",\"source\":\"https://www.stat-search.boj.or.jp/api/v1/getDataCode?format=json&lang=en&db=MD11&startDate=200010&endDate=202612&code=DLCLAEDBLTTO\",\"source_sha\":\"a131f710d9e20b040d4f3a65c9c0fa0235f8f3512fd6ddd63c315e8a2a6a2056\",\"linked\":true,\"provenance\":{\"status\":\"BOJ_CURRENT_REVISED_HISTORY_NOT_PIT\"},\"n\":312,\"overlap\":312,\"missing\":0,\"extra\":0,\"different\":1,\"max_abs_difference\":\"840\",\"examples\":[[\"2026-09\",\"6790944\",\"6790104\"]],\"tail\":[[\"2026-10\",\"6812001\"]],\"added\":1,\"old\":\"16b1def644d6fc46d4127d93959cd437758f5caba0f8e4cd58eae0005baefc48\",\"current\":\"29fc1ae7fb08770b1c5c67ac03ec8ec152b8feb861be79b1264b20ac9f2d4975\",\"meta\":{\"SERIES_CODE\":\"DLCLAEDBLTTO\",\"NAME_OF_TIME_SERIES\":\"Outstanding Loans and Bills Discounted/End of Period/Banking Accounts, Trust Accounts and Overseas Office Accounts/Domestically Licensed Banks\",\"UNIT\":\"100 million yen\",\"FREQUENCY\":\"MONTHLY\",\"CATEGORY\":\"Deposits, Vault Cash, and Loans and Bills Discounted\",\"LAST_UPDATE\":20261203},\"linked_data\":\"True\"}")
SPECS=[SPEC]
STATUS="BOJ_LINKED_CREDIT_REVIEWED_VERIFIED"
def url(s,cutoff):
    a=hist(s,"M")
    return "https://www.stat-search.boj.or.jp/api/v1/getDataCode?"+urlencode({"format":"json","lang":"en","db":"MD11","startDate":min(a).replace("-",""),"endDate":cutoff.strftime("%Y%m"),"code":"DLCLAEDBLTTO"})
def acquire(d,cutoff):
    try:
        u=url(d["macro"]["JPY"][6],cutoff);raw,h=get(u);need(0<len(raw)<=4000000 and sha(raw)==h,"source digest")
        return {"cutoff":cutoff.isoformat(),"status":"ACQUIRED","url":u,"sha":h,"b64":base64.b64encode(raw).decode()}
    except Exception as e:return {"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
def revised(s,v,tail):
    out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail]
    out["values"]=[float(v[period(k,"M")]) for k in out["dates"]]
    out.update(last_date=out["dates"][-1],last_value=out["values"][-1])
    if "observation_count" in s:out["observation_count"]=len(out["dates"])
    need(hist(out,"M")=={k:q for k,q in v.items() if k>=min(hist(s,"M"))},"roundtrip")
    return out
def preserve(s):return {k:copy.deepcopy(s[k]) for k in ("dates","values","last_date","last_value") + (("observation_count",) if "observation_count" in s else ())}
def promote(d,current,receipt,linked,regs):
    ev=receipt.get("boj_linked_credit_reviewed_v1") or {};p=SPEC;i=6
    if not ev:return [],{"verified":0,"added":0,"revised":0,"rows":[]}
    try:
        need(ev["status"]=="ACQUIRED","source unavailable");cutoff=date.fromisoformat(ev["cutoff"])
        s=current["macro"]["JPY"][i];need(d["macro"]["JPY"][i]==s and ("JPY",i) in linked,"linked scope")
        need((s["label"],s["unit"],s["frequency"],s.get("source_series_id"),s.get("engine_series_id"),s["source_url"])==(p["label"],p["unit"],p["frequency"],p["id"],p["engine"],p["site_url"]),"site identity")
        need(s["current_vintage_provenance"]==p["provenance"] and ev["url"]==url(s,cutoff),"source route")
        raw=base64.b64decode(ev["b64"],validate=True);need(0<len(raw)<=4000000 and sha(raw)==ev["sha"],"source digest")
        j=json.loads(raw);need(str(j["STATUS"])=="200" and j.get("NEXTPOSITION") in (None,"") and len(j["RESULTSET"])==1,"BoJ response")
        x=j["RESULTSET"][0];need(all(x[k]==q for k,q in p["meta"].items() if k!="LAST_UPDATE"),"publisher identity")
        release=datetime.strptime(str(x["LAST_UPDATE"]),"%Y%m%d").date();need(release<=cutoff,"publication chronology")
        a=hist(s,"M");v={};ds,vs=x["VALUES"]["SURVEY_DATES"],x["VALUES"]["VALUES"];need(len(ds)==len(vs),"array lengths")
        for k,q in zip(ds,vs):
            if q in (None,"","NA","--"):continue
            k=str(k);need(re.fullmatch(r"\d{6}",k),"period")
            k=k[:4]+"-"+k[4:];q=Decimal(str(q));need(k not in v and q.is_finite(),"unique finite")
            if min(a)<=k and ending(k,"M")<=cutoff:v[k]=q
        b={k:q for k,q in v.items() if k<=max(a)};need(set(a)==set(b),"complete overlap")
        delta=[k for k in a if a[k]!=b[k]];tail=sorted(k for k in v if k>max(a));prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
        if first:
            # API envelope may vary; all economic values and exact metadata pinned.
            need(str(x["LAST_UPDATE"])==str(p["meta"]["LAST_UPDATE"]) and fingerprint(a)==p["old"] and fingerprint(v)==p["current"] and [[k,str(a[k]),str(b[k])] for k in delta]==p["examples"] and [[k,str(v[k])] for k in tail]==p["tail"],"reviewed edition")
        else:need(fingerprint(hist(prior["previous_site_history"],"M"))==p["old"] and not delta,"active revision requires review")
        refs=[r for r in regs if r["c"]=="JPY" and r["label"]==p["label"] and same(s,r["macro_identity"])]
        need(len(refs)==1 and refs[0]["section"]=="liq" and refs[0]["k"]=="credit","pinned credit registry")
        ref=refs[0];old=current["liq"]["JPY"]["credit"]
        need(same(old,ref["view_identity"]) and d["liq"]["JPY"]["credit"]==old,"view identity")
        h=hist(old,"M");need(max(h)==max(a) and h=={k:q for k,q in a.items() if min(h)<=k<=max(h)},"view overlap")
        rows=[]
        if delta or tail:
            out=revised(s,v,tail);view=revised(old,v,tail)
            r=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":49017183193,"first_release_PIT_certified":False,"previous_site_history":preserve(s),"previous_linked_view":preserve(old),"prior_staging_update_receipt":s.get("staging_update_receipt")}
            r.setdefault("events",[]).append({"as_of":cutoff.isoformat(),"source_url":ev["url"],"source_sha256":ev["sha"],"publication_date":release.isoformat(),"added":len(tail),"revised":len(delta)})
            out["staging_update_receipt"]=r;d["macro"]["JPY"][i]=out;d["liq"]["JPY"]["credit"]=view
            rows.append({"currency":"JPY","site_index":i,"label":p["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
        return rows,{"verified":1,"added":len(tail),"revised":len(delta),"rows":[{"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(v)}]}
    except Exception as e:return [],{"verified":0,"added":0,"revised":0,"rows":[{"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0}]}
