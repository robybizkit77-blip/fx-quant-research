"""Reviewed BoJ M3 revision and atomic registered monetary view."""
import base64,copy,json,re
from datetime import date,datetime
from decimal import Decimal
from urllib.parse import urlencode
from validation.visual28_continuity_v1 import need,sha,same
from validation.visual28_boc_boj_exact_residual_v1 import hist
from validation.visual28_eurostat_direct_bulk_v1 import ending,period,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
from validation.visual28_liquidity_batch_v1 import get
SPEC={"currency":"JPY","i":14,"label":"M3","unit":"100 million yen","frequency":"monthly","id":None,"engine":"JP_M3_SA_history_value","site_url":"https://github.com/robybizkit77-blip/global-macro-fx-quant/blob/main/live_data/sections/MACRO_SERIES.json","provenance":{"status":"CERTIFIED_NATIVE_BOJ_CURRENT_VINTAGE_NOT_PIT"},"old":"6093d80ac1f00ea387937ca07dc20faae372a919af613e1bccb0edd783006a5a","current":"19b7b0b4325de93ae2e09879cfa26f14f4299a086edd289bf1c7639a2d2717de","examples":[["2026-08","16372604","16372613"],["2026-09","16381626","16378953"],["2026-10","16371215","16362884"]],"tail":[["2026-11","16359279"]],"meta":{"SERIES_CODE":"MAM1XAM3M3MO","NAME_OF_TIME_SERIES":"M3/Average Amounts Outstanding/Seasonally Adjusted/Money Stock","UNIT":"100 million yen","FREQUENCY":"MONTHLY","CATEGORY":"Money Stock","LAST_UPDATE":20261209}}
SPECS=[SPEC]
STATUS="BOJ_LINKED_M3_REVIEWED_VERIFIED"
def url(s,cutoff):
    a=hist(s,"M")
    return "https://www.stat-search.boj.or.jp/api/v1/getDataCode?"+urlencode({"format":"json","lang":"en","db":"MD02","startDate":min(a).replace("-",""),"endDate":cutoff.strftime("%Y%m"),"code":"MAM1XAM3M3MO"})
def acquire(d,cutoff):
    try:
        u=url(d["macro"]["JPY"][14],cutoff);raw,h=get(u);need(0<len(raw)<=4000000 and sha(raw)==h,"source digest")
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
    ev=receipt.get("boj_linked_m3_reviewed_v1") or {};p=SPEC;i=14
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
        need(len(refs)==1 and refs[0]["section"]=="liq" and refs[0]["k"]=="money","pinned money registry")
        ref=refs[0];old=current["liq"]["JPY"]["money"]
        need(same(old,ref["view_identity"]) and d["liq"]["JPY"]["money"]==old,"view identity")
        h=hist(old,"M");need(max(h)==max(a) and h=={k:q for k,q in a.items() if min(h)<=k<=max(h)},"view overlap")
        rows=[]
        if delta or tail:
            out=revised(s,v,tail);view=revised(old,v,tail)
            r=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":49316407240,"first_release_PIT_certified":False,"previous_site_history":preserve(s),"previous_linked_view":preserve(old),"prior_staging_update_receipt":s.get("staging_update_receipt")}
            r.setdefault("events",[]).append({"as_of":cutoff.isoformat(),"source_url":ev["url"],"source_sha256":ev["sha"],"publication_date":release.isoformat(),"added":len(tail),"revised":len(delta)})
            out["staging_update_receipt"]=r;d["macro"]["JPY"][i]=out;d["liq"]["JPY"]["money"]=view
            rows.append({"currency":"JPY","site_index":i,"label":p["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
        return rows,{"verified":1,"added":len(tail),"revised":len(delta),"rows":[{"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(v)}]}
    except Exception as e:return [],{"verified":0,"added":0,"revised":0,"rows":[{"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0}]}
