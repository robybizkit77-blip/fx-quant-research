"""Three revised RBA non-farm earnings and productivity series; retain previous site vintage."""
import copy,json
from datetime import date
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_rba_residual_v1 import values
from validation.visual28_eurostat_direct_bulk_v1 import history,period,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
from validation.visual28_liquidity_batch_v1 import get
import base64
SPECS=json.loads("[{\"i\":123,\"label\":\"Retribuzione oraria non agricola YoY\",\"id\":\"GNFAEYP\",\"engine\":null,\"unit\":\"% YoY SA\",\"frequency\":\"quarterly\",\"source\":\"https://www.rba.gov.au/statistics/tables/csv/h4-data.csv\",\"source_sha\":\"4e74c30cc4456d4f20a9244a03ab294cdbcf726ef2fbbd5c98ddee14eb676fae\",\"meta\":{\"title\":\"Year-ended non-farm average earnings per hour growth\",\"description\":\"Non-farm average earnings per hour; Year-ended change (in per cent)\",\"frequency\":\"Quarterly\",\"type\":\"Seasonally adjusted\",\"units\":\"Per cent\",\"source\":\"ABS\"},\"released\":\"2026-12-03\",\"linked\":false,\"provenance\":{\"source_files\":[{\"file\":\"h4-data.csv\",\"sha256\":\"99ce1279394dd0475f5255effc5898f53c149ccf62cd2ab8432c42cceb153d1e\"}],\"source_series_ids\":[\"GNFAEYP\"],\"definition\":\"Non-farm average earnings per hour; Year-ended change (in per cent)\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"commercial_redistribution_verified\":false,\"derived\":false,\"publisher\":\"ABS\",\"publication_date\":\"03-Sep-2026\"},\"n\":146,\"overlap\":146,\"missing\":0,\"extra\":0,\"different\":54,\"max_abs_difference\":\"0.4\",\"examples\":[[\"2025-Q3\",\"6.1\",\"5.8\"],[\"2025-Q4\",\"4.1\",\"3.8\"],[\"2026-Q1\",\"3.4\",\"3.3\"]],\"tail\":[[\"2026-Q3\",\"3.6\"]],\"old\":\"5b290bc5429de212e3dfdaffec6d375737c169d891b637c6d3fe18a598459000\",\"current\":\"13eddef83b5448cde88ce12abd8a2344855fe5cb7126ae6b67143a45eae021ac\",\"f\":\"quarterly\"},{\"i\":124,\"label\":\"Produttività oraria non agricola YoY\",\"id\":\"GNFPROSQP\",\"engine\":null,\"unit\":\"% YoY SA\",\"frequency\":\"quarterly\",\"source\":\"https://www.rba.gov.au/statistics/tables/csv/h4-data.csv\",\"source_sha\":\"4e74c30cc4456d4f20a9244a03ab294cdbcf726ef2fbbd5c98ddee14eb676fae\",\"meta\":{\"title\":\"Year-ended non-farm labour productivity per hour growth\",\"description\":\"Non-farm labour productivity per hour; Year-ended change (in per cent)\",\"frequency\":\"Quarterly\",\"type\":\"Seasonally adjusted\",\"units\":\"Per cent\",\"source\":\"ABS\"},\"released\":\"2026-12-03\",\"linked\":false,\"provenance\":{\"source_files\":[{\"file\":\"h4-data.csv\",\"sha256\":\"99ce1279394dd0475f5255effc5898f53c149ccf62cd2ab8432c42cceb153d1e\"}],\"source_series_ids\":[\"GNFPROSQP\"],\"definition\":\"Non-farm labour productivity per hour; Year-ended change (in per cent)\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"commercial_redistribution_verified\":false,\"derived\":false,\"publisher\":\"ABS\",\"publication_date\":\"03-Sep-2026\"},\"n\":160,\"overlap\":160,\"missing\":0,\"extra\":0,\"different\":95,\"max_abs_difference\":\"0.4\",\"examples\":[[\"2025-Q4\",\"0.9\",\"0.7\"],[\"2026-Q1\",\"0.0\",\"-0.2\"],[\"2026-Q2\",\"-0.3\",\"-0.5\"]],\"tail\":[[\"2026-Q3\",\"0.7\"]],\"old\":\"e666df6667396995d979c928953b9dd58e6be66ee33cf3912291fccdbe448d7c\",\"current\":\"25aadb86c01a6641046b51b5b199a8aaf7b3694d75a7ded27b2a29ee1d5c734c\",\"f\":\"quarterly\"},{\"i\":125,\"label\":\"Produttività oraria non agricola · indice\",\"id\":\"GNFPROSQI\",\"engine\":null,\"unit\":\"Indice, SA\",\"frequency\":\"quarterly\",\"source\":\"https://www.rba.gov.au/statistics/tables/csv/h4-data.csv\",\"source_sha\":\"4e74c30cc4456d4f20a9244a03ab294cdbcf726ef2fbbd5c98ddee14eb676fae\",\"meta\":{\"title\":\"Non-farm labour productivity per hour\",\"description\":\"Non-farm labour productivity per hour; Index\",\"frequency\":\"Quarterly\",\"type\":\"Seasonally adjusted\",\"units\":\"Index\",\"source\":\"ABS\"},\"released\":\"2026-12-03\",\"linked\":false,\"provenance\":{\"source_files\":[{\"file\":\"h4-data.csv\",\"sha256\":\"99ce1279394dd0475f5255effc5898f53c149ccf62cd2ab8432c42cceb153d1e\"}],\"source_series_ids\":[\"GNFPROSQI\"],\"definition\":\"Non-farm labour productivity per hour; Index\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"commercial_redistribution_verified\":false,\"derived\":false,\"publisher\":\"ABS\",\"publication_date\":\"03-Sep-2026\"},\"n\":164,\"overlap\":164,\"missing\":0,\"extra\":0,\"different\":164,\"max_abs_difference\":\"1.0\",\"examples\":[[\"2025-Q4\",\"100.0\",\"100.5\"],[\"2026-Q1\",\"99.4\",\"99.9\"],[\"2026-Q2\",\"99.4\",\"100.1\"]],\"tail\":[[\"2026-Q3\",\"101.0\"]],\"old\":\"c000f4eca8c462ac9ffd0186a73c71ef8efc59d7f468b6b64984e8a8717bf636\",\"current\":\"1e0fb8922e7ed72347da85ff6a5625f8394323bb1704547fcf81b170684abdae\",\"f\":\"quarterly\"}]")
STATUS="RBA_PRODUCTIVITY_REVIEWED_VERIFIED"
URL="https://www.rba.gov.au/statistics/tables/csv/h4-data.csv"
def acquire(d,cutoff):
    try:
        raw,h=get(URL);need(0<len(raw)<=4000000 and sha(raw)==h,"source digest")
        return {"cutoff":cutoff.isoformat(),"status":"ACQUIRED","url":URL,"sha":h,"b64":base64.b64encode(raw).decode()}
    except Exception as e:return {"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
def promote(d,current,receipt,linked):
    ev=receipt.get("rba_productivity_reviewed_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    for p in SPECS:
        i=p["i"]
        try:
            need(ev["status"]=="ACQUIRED" and ev["url"]==URL,"source route")
            cutoff=date.fromisoformat(ev["cutoff"])
            s=current["macro"]["AUD"][i];need(d["macro"]["AUD"][i]==s and ("AUD",i) not in linked,"independent scope")
            need((s["label"],s["unit"],s["frequency"],s.get("source_series_id"),s.get("engine_series_id"),s["source_url"])==(p["label"],p["unit"],p["frequency"],p["id"],p["engine"],p["source"]),"site identity")
            need(s["current_vintage_provenance"]==p["provenance"],"pinned provenance")
            a=history(s,"Q");v,released=values(ev,p,cutoff);v={k:q for k,q in v.items() if k>=min(a)}
            b={k:q for k,q in v.items() if k<=max(a)};need(set(a)==set(b),"complete overlap")
            delta=[k for k in a if a[k]!=b[k]];tail=sorted(k for k in v if k>max(a));prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
            if first:
                need(ev["sha"]==p["source_sha"] and released.isoformat()==p["released"] and fingerprint(a)==p["old"] and fingerprint(v)==p["current"] and len(delta)==p["different"] and [[k,str(v[k])] for k in tail]==p["tail"],"reviewed edition")
            else:
                need(fingerprint(history(prior["previous_site_history"],"Q"))==p["old"] and not delta,"active revision requires review")
            if delta or tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"Q",s["last_date"]) for k in tail]
                out["values"]=[float(v[period(k,"Q")]) for k in out["dates"]]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,"Q")==v,"numeric roundtrip")
                r=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":49009522451,"original_archive_bytes_verified":False,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
                r.setdefault("events",[]).append({"as_of":cutoff.isoformat(),"source_url":URL,"source_sha256":ev["sha"],"publication_date":released.isoformat(),"added":len(tail),"revised":len(delta)})
                out["staging_update_receipt"]=r;d["macro"]["AUD"][i]=out
                rows.append({"currency":"AUD","site_index":i,"label":p["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(v)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
