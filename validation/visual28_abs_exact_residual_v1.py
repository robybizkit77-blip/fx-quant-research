"""Five exact official ABS core series. Full historical overlap required."""
import copy,json,base64,io
from datetime import date
from decimal import Decimal
from urllib.parse import urljoin
from openpyxl import load_workbook
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_reviewed_dec18_vintages_v1 import approved,preserve
from validation.visual28_abs_inventory_v1 import archive,Links,scan,HOST
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
SPECS=json.loads("[{\"i\":0,\"label\":\"PIL reale QoQ\",\"id\":\"A2304370T\",\"engine\":\"AU_REAL_GDP_QOQ_ABS_history_value\",\"source\":\"https://www.abs.gov.au/statistics/economy/national-accounts/australian-national-accounts-national-income-expenditure-and-product/sep-2026/5206002_Expenditure_Volume_Measures.xlsx\",\"frequency\":\"quarterly\",\"unit\":\"% QoQ, seasonally adjusted chain volume\",\"n\":268,\"last\":\"2026-09\",\"last_value\":0.3,\"p\":{\"source_file\":\"5206002_Expenditure_Volume_Measures.xlsx\",\"sha256\":\"5f7808a2363b9b1743abc6d557933c79c2474302cef0defdc4c9cf25f5daf47c\",\"sheet\":\"Data1\",\"columns\":[163],\"source_series_ids\":[\"A2304370T\"],\"source_url\":\"https://www.abs.gov.au/statistics/economy/national-accounts/australian-national-accounts-national-income-expenditure-and-product/jun-2026/5206002_Expenditure_Volume_Measures.xlsx\",\"definition\":[\"GROSS DOMESTIC PRODUCT: Percentage changes ;\"],\"source_unit\":[\"Percent\"],\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"previous_overlap\":86,\"archive_differences\":[],\"comparison_tolerance\":0.05,\"differences_beyond_tolerance\":0,\"transformation\":\"none\",\"previous_source_series_id\":\"NAEXKP01AUQ657S\"},\"route\":{\"checked_as_of\":\"2026-12-01\",\"automatic_sync_approved\":false,\"status\":\"official_direct_acquisition_reviewed_manual\",\"source_url\":\"https://www.abs.gov.au/statistics/economy/national-accounts/australian-national-accounts-national-income-expenditure-and-product/jun-2026/5206002_Expenditure_Volume_Measures.xlsx\",\"source_checked_as_of\":\"2026-12-05\",\"source_sha256\":\"dcb09dee6670745def73299a8782e1e560fdc844615a7418dc46e79de6eda043\"},\"linked\":false,\"meta\":{\"sheet\":\"Data1\",\"column\":162,\"title\":\"GROSS DOMESTIC PRODUCT: Percentage changes ;\",\"unit\":\"Percent\",\"type\":\"Seasonally Adjusted\",\"frequency\":\"Quarter\"}},{\"i\":1,\"label\":\"Spesa famiglie\",\"id\":\"A130200584T\",\"engine\":\"AU_HOUSEHOLD_SPENDING_history_value\",\"source\":\"https://www.abs.gov.au/statistics/economy/finance/monthly-household-spending-indicator/oct-2026/5682001.xlsx\",\"frequency\":\"monthly\",\"unit\":\"AUD million SA current price\",\"n\":172,\"last\":\"2026-10\",\"last_value\":84324.6,\"p\":{\"source_file\":\"5682001.xlsx\",\"sha256\":\"1f77fbb4c55c54882ce271eaf84c9f8200c64577444c3090bc11eb8ab4ca4f49\",\"source_series_id\":\"A130200584T\",\"source_title\":\"Household spending ;  Total (Household Spending Categories) ;  Australia ;  Current Price ;\",\"source_unit\":\"$ Millions\",\"source_series_type\":\"Seasonally Adjusted\",\"source_url\":\"https://www.abs.gov.au/statistics/economy/finance/monthly-household-spending-indicator/oct-2026/5682001.xlsx\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false},\"route\":{\"checked_as_of\":\"2026-12-01\",\"automatic_sync_approved\":false,\"status\":\"official_archive_manual_import_verified\",\"source_url\":\"https://www.abs.gov.au/statistics/economy/finance/monthly-household-spending-indicator/oct-2026/5682001.xlsx\"},\"linked\":false,\"meta\":{\"sheet\":\"Data1\",\"column\":16,\"title\":\"Household spending ;  Total (Household Spending Categories) ;  Australia ;  Current Price ;\",\"unit\":\"$ Millions\",\"type\":\"Seasonally Adjusted\",\"frequency\":\"Month\"}},{\"i\":6,\"label\":\"Disoccupazione\",\"id\":\"A84423050A\",\"engine\":\"AU_UNEMP_RATE_history_value\",\"source\":\"https://www.abs.gov.au/statistics/labour/employment-and-unemployment/labour-force-australia/oct-2026/62020001.xlsx\",\"frequency\":\"monthly\",\"unit\":\"%\",\"n\":585,\"last\":\"2026-10\",\"last_value\":4.8648326,\"p\":{\"source_file\":\"62020001(1).xlsx\",\"sha256\":\"452189c344f08466c58c8d61280dffb5375f5a3f469471794580dd4a4112402f\",\"source_series_id\":\"A84423050A\",\"source_title\":\"Unemployment rate ;  Persons ;\",\"source_unit\":\"Percent\",\"source_series_type\":\"Seasonally Adjusted\",\"source_url\":\"https://www.abs.gov.au/statistics/labour/employment-and-unemployment/labour-force-australia/oct-2026/62020001.xlsx\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false},\"route\":{\"checked_as_of\":\"2026-12-01\",\"automatic_sync_approved\":false,\"status\":\"official_archive_manual_import_verified\",\"source_url\":\"https://www.abs.gov.au/statistics/labour/employment-and-unemployment/labour-force-australia/oct-2026/62020001.xlsx\"},\"linked\":false,\"meta\":{\"sheet\":\"Data1\",\"column\":65,\"title\":\"Unemployment rate ;  Persons ;\",\"unit\":\"Percent\",\"type\":\"Seasonally Adjusted\",\"frequency\":\"Month\"}},{\"i\":7,\"label\":\"Occupazione\",\"id\":\"A84423043C\",\"engine\":\"AU_EMPLOYMENT_history_value\",\"source\":\"https://www.abs.gov.au/statistics/labour/employment-and-unemployment/labour-force-australia/oct-2026/62020001.xlsx\",\"frequency\":\"monthly\",\"unit\":\"thousand persons SA\",\"n\":585,\"last\":\"2026-10\",\"last_value\":14738.6373622,\"p\":{\"source_file\":\"62020001(1).xlsx\",\"sha256\":\"452189c344f08466c58c8d61280dffb5375f5a3f469471794580dd4a4112402f\",\"source_series_id\":\"A84423043C\",\"source_title\":\"Employed total ;  Persons ;\",\"source_unit\":\"000\",\"source_series_type\":\"Seasonally Adjusted\",\"source_url\":\"https://www.abs.gov.au/statistics/labour/employment-and-unemployment/labour-force-australia/oct-2026/62020001.xlsx\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false},\"route\":{\"checked_as_of\":\"2026-12-01\",\"automatic_sync_approved\":false,\"status\":\"official_archive_manual_import_verified\",\"source_url\":\"https://www.abs.gov.au/statistics/labour/employment-and-unemployment/labour-force-australia/oct-2026/62020001.xlsx\"},\"linked\":false,\"meta\":{\"sheet\":\"Data1\",\"column\":2,\"title\":\"Employed total ;  Persons ;\",\"unit\":\"000\",\"type\":\"Seasonally Adjusted\",\"frequency\":\"Month\"}},{\"i\":8,\"label\":\"Wage Price Index YoY\",\"id\":\"A83895396W\",\"engine\":\"AU_WPI_YOY_history_value\",\"source\":\"https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/wage-price-index-australia/sep-2026/634501.xlsx\",\"frequency\":\"quarterly\",\"unit\":\"Percent\",\"n\":113,\"last\":\"2026-09\",\"last_value\":3.5,\"p\":{\"source_file\":\"634501.xlsx\",\"sha256\":\"4b52b3686838ddfdaeeb0c78becd63d0ddd385579f50cd298282772755afd6f2\",\"sheet\":\"Data1\",\"columns\":[25],\"source_series_ids\":[\"A83895396W\"],\"source_url\":\"https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/wage-price-index-australia/sep-2026/634501.xlsx\",\"definition\":[\"Percentage Change From Corresponding Quarter of Previous Year ;  Australia ;  Total hourly rates of pay excluding bonuses ;  Private and Public ;  All industries ;\"],\"source_unit\":[\"Percent\"],\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"previous_overlap\":43,\"archive_differences\":[],\"comparison_tolerance\":0.05,\"differences_beyond_tolerance\":0,\"transformation\":\"none\",\"previous_source_series_id\":\"AU_WPI_YOY_history_value\"},\"route\":{\"checked_as_of\":\"2026-12-01\",\"automatic_sync_approved\":false,\"status\":\"official_archive_manual_import_verified\",\"source_url\":\"https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/wage-price-index-australia/sep-2026/634501.xlsx\"},\"linked\":false,\"meta\":{\"sheet\":\"Data1\",\"column\":24,\"title\":\"Percentage Change From Corresponding Quarter of Previous Year ;  Australia ;  Total hourly rates of pay excluding bonuses ;  Private and Public ;  All industries ;\",\"unit\":\"Percent\",\"type\":\"Seasonally Adjusted\",\"frequency\":\"Quarter\"}}]")
def acquire(cutoff):
    rows={}
    for source in sorted({s["source"] for s in SPECS}):
        try:
            root,name=archive(source);page="https://"+HOST+root+"/latest-release"
            raw,ph=get(page);parser=Links();parser.feed(raw.decode("utf-8-sig"))
            matches=set()
            for href in parser.links:
                u=urljoin(page,href)
                try:
                    if archive(u)==(root,name):matches.add(u)
                except Exception:continue
            need(len(matches)==1,"unique latest workbook")
            u=next(iter(matches));b,h=get(u);need(sha(b)==h and sha(raw)==ph,"acquisition digest")
            rows[source]={"status":"ACQUIRED","url":u,"sha":h,"page_url":page,"page_sha":ph,"page_b64":base64.b64encode(raw).decode(),"b64":base64.b64encode(b).decode()}
        except Exception as e:rows[source]={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def workbook(ev,source):
    need(ev["status"]=="ACQUIRED",ev.get("reason","source unavailable"))
    root,name=archive(source);need(ev["page_url"]=="https://"+HOST+root+"/latest-release" and archive(ev["url"])==(root,name),"source identity")
    page=base64.b64decode(ev["page_b64"],validate=True);need(sha(page)==ev["page_sha"],"release page digest")
    parser=Links();parser.feed(page.decode("utf-8-sig"));matches=set()
    for href in parser.links:
        u=urljoin(ev["page_url"],href)
        try:
            if archive(u)==(root,name):matches.add(u)
        except Exception:continue
    need(matches=={ev["url"]},"release link replay")
    raw=base64.b64decode(ev["b64"],validate=True);need(sha(raw)==ev["sha"],"workbook digest")
    return load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
def promote(data,current,receipt,linked):
    p=receipt.get("abs_exact_residual_v1") or {}
    if not p:return [],{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(p["cutoff"]);updates=[];reports=[]
    for s in SPECS:
        i=s["i"];f={"monthly":"M","quarterly":"Q"}[s["frequency"]]
        try:
            old=current["macro"]["AUD"][i];need(data["macro"]["AUD"][i]==old and ("AUD",i) not in linked,"independent source")
            need((old["label"],old["source_series_id"],old.get("engine_series_id"),old["unit"],old["frequency"],old["source_url"])==(s["label"],s["id"],s["engine"],s["unit"],s["frequency"],s["source"]),"site definition")
            need(old["current_vintage_provenance"]==s["p"] and old["external_sync_route"]==s["route"],"pinned provenance")
            ev=p["rows"][s["source"]];wb=workbook(ev,s["source"])
            try:found=scan(wb,[(i,old)])
            finally:wb.close()
            hits=found[s["id"]];need(len(hits)==1,"unique workbook series");x=hits[0]
            need(all(x[k]==v for k,v in s["meta"].items() if k not in ("sheet","column")),"publisher definition")
            b={}
            for dt,v in x["values"]:
                d=dt.strftime("%Y-%m") if f=="M" else str(dt.year)+"-Q"+str((dt.month-1)//3+1)
                q=Decimal(str(v));need(q.is_finite() and d not in b,"unique finite period");b[d]=q
            a=history(old,f);lo,hi=min(a),max(a);overlap={d:v for d,v in b.items() if lo<=d<=hi}
            need(len(a)>=s["n"] and set(a)==set(overlap),"complete historical overlap");delta=[d for d in a if a[d]!=overlap[d]]
            if delta:
                need(i in (6,7),"full exact historical overlap")
                approved("abs_exact_residual:"+str(i),a,{d:v for d,v in b.items() if ending(d,f)<=cutoff},{"sha":ev["sha"],"page_sha":ev["page_sha"]})
            tail=sorted((d,v) for d,v in b.items() if d>hi and ending(d,f)<=cutoff);out=copy.deepcopy(old)
            if tail or delta:
                out["dates"] += [format_period(d,f,old["last_date"]) for d,v in tail]
                out["values"]=[float(overlap[d]) for d in sorted(a)]+[float(v) for d,v in tail];out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                need(history(out,f)==overlap|dict(tail),"append precision")
                out["staging_update_receipt"]={"status":"ABS_EXACT_RESIDUAL_VERIFIED","source_sha256":ev["sha"],"source_url":ev["url"],"release_page_sha256":ev["page_sha"],"first_release_PIT_certified":False,"added":len(tail),"observed_as_of":p["cutoff"]}
                if delta:out["staging_update_receipt"].update(preserve(old),revised=len(delta))
                elif i in (6,7) and old.get("staging_update_receipt",{}).get("previous_site_history"):
                    out["staging_update_receipt"].update({k:copy.deepcopy(v) for k,v in old["staging_update_receipt"].items() if k in ("previous_site_history","prior_staging_update_receipt","reviewed_run")})
                updates.append((i,out,{"currency":"AUD","site_index":i,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":"ABS_EXACT_RESIDUAL_VERIFIED","added":len(tail),"revised":len(delta)}))
            reports.append({"i":i,"status":"REVISION_VERIFIED" if delta else "APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"source_sha":ev["sha"]})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    rows=[]
    for i,out,r in updates:data["macro"]["AUD"][i]=out;rows.append(r)
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    r=json.loads(a.receipt.read_text());r["abs_exact_residual_v1"]=acquire(date.today());a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2))
if __name__=="__main__":main()
