"""Eight reviewed RBA contracts with exact overlap and publication-date-aware survey periods."""
import copy,json,re,base64,csv,io
from collections import defaultdict
from datetime import date,datetime
from decimal import Decimal,ROUND_HALF_UP
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_rba_direct_review_v1 import period
from validation.visual28_aunz_family_v1 import norm
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
SPECS=json.loads("[{\"i\":3,\"id\":\"GCPIAGYP\",\"n\":414,\"meta\":{\"title\":\"Year-ended inflation\",\"description\":\"Consumer price index; All groups; Year-ended change (in per cent)\",\"frequency\":\"Quarterly\",\"type\":\"Original\",\"units\":\"Per cent\",\"source\":\"ABS / RBA\"},\"label\":\"CPI headline trimestrale\",\"unit\":\"% YoY\",\"f\":\"quarterly\",\"engine\":\"AU_CPI_HEADLINE_Q_YOY_history_value\",\"source\":\"https://www.rba.gov.au/statistics/tables/csv/g1-data.csv\",\"provenance\":{\"source_files\":[{\"file\":\"g1-data.csv\",\"sha256\":\"777ce0f23e8c2d176a39f033b157df5c24553cc6c63498e1adbb78c59bbf6d96\"}],\"source_series_ids\":[\"GCPIAGYP\"],\"definition\":\"Consumer price index; All groups; Year-ended change (in per cent)\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"commercial_redistribution_verified\":false,\"derived\":false,\"publisher\":\"ABS / RBA\",\"publication_date\":\"29-Oct-2026\",\"previous_source_series_id\":\"AU_CPI_HEADLINE_Q_YOY_history_value\",\"previous_source_url\":\"https://www.rateinflation.com/inflation-rate/australia-historical-inflation-rate/\",\"overlap_count\":107,\"reconciliation_differences\":[{\"period\":\"2004-12\",\"old\":2.5,\"official\":2.6},{\"period\":\"2010-06\",\"old\":3,\"official\":3.1},{\"period\":\"2017-12\",\"old\":1.9,\"official\":2},{\"period\":\"2020-09\",\"old\":0.7,\"official\":0.6},{\"period\":\"2022-09\",\"old\":7.2,\"official\":7.3}]}},{\"i\":5,\"id\":\"GCPIOCPMTMYP\",\"n\":175,\"meta\":{\"title\":\"Year-ended trimmed mean inflation – excluding interest charges and tax changes\",\"description\":\"Consumer price index; Trimmed mean excluding interest charges and tax changes of 1999–2000; Year-ended change (in per cent)\",\"frequency\":\"Quarterly\",\"type\":\"Seasonally adjusted\",\"units\":\"Per cent\",\"source\":\"ABS / RBA\"},\"label\":\"CPI trimmed mean trimestrale\",\"unit\":\"percent YoY SA\",\"f\":\"quarterly\",\"engine\":\"AU_CPI_TRIMMED_MEAN_Q_YOY_history_value\",\"source\":\"https://www.rba.gov.au/statistics/tables/csv/g1-data.csv\",\"provenance\":{\"source_files\":[{\"file\":\"g1-data.csv\",\"sha256\":\"777ce0f23e8c2d176a39f033b157df5c24553cc6c63498e1adbb78c59bbf6d96\"}],\"source_series_ids\":[\"GCPIOCPMTMYP\"],\"definition\":\"Consumer price index; Trimmed mean excluding interest charges and tax changes of 1999–2000; Year-ended change (in per cent)\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"commercial_redistribution_verified\":false,\"derived\":false,\"publisher\":\"ABS / RBA\",\"publication_date\":\"29-Oct-2026\",\"previous_source_series_id\":\"AU_CPI_TRIMMED_MEAN_Q_YOY_history_value\",\"previous_source_url\":\"https://github.com/robybizkit77-blip/global-macro-fx-quant/blob/main/live_data/sections/MACRO_SERIES.json\",\"overlap_count\":43,\"reconciliation_differences\":[]}},{\"i\":18,\"id\":\"FXRTWI\",\"n\":203,\"meta\":{\"title\":\"Trade-weighted Index May 1970 = 100\",\"description\":\"Australian Dollar Trade-weighted Index\",\"frequency\":\"Monthly\",\"type\":\"Indicative\",\"units\":\"Index\",\"source\":\"RBA\"},\"label\":\"AUD trade-weighted index\",\"unit\":\"Index\",\"f\":\"monthly\",\"engine\":\"AU_AUD_TWI_history_value\",\"source\":\"https://www.rba.gov.au/statistics/tables/csv/f11-data.csv\",\"provenance\":{\"source_file\":\"f11-data.csv\",\"sha256\":\"0f8e349dbce45ddd30d0a82e9e0da925f30cdf1830286b4e284599e50ea3c860\",\"source_series_ids\":[\"FXRTWI\"],\"publication_date\":\"30-Nov-2026\",\"previous_overlap\":95,\"differences_beyond_tolerance\":0,\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"as_of\":\"2026-12-01\"}},{\"i\":64,\"id\":\"FLRHOFTA\",\"n\":87,\"meta\":{\"title\":\"Lending rates; Housing credit; New loans funded in the month; Owner-occupied; All loans; All institutions\",\"description\":\"Lending rates; Housing credit; New loans funded in the month; Owner-occupied; All loans; All institutions\",\"frequency\":\"Monthly\",\"type\":\"Original\",\"units\":\"Per cent per annum\",\"source\":\"APRA, RBA\"},\"label\":\"Tasso nuovi mutui owner-occupier\",\"unit\":\"% annuo\",\"f\":\"monthly\",\"engine\":null,\"source\":\"https://www.rba.gov.au/statistics/tables/csv/f6-data.csv\",\"provenance\":{\"source_file\":\"f6-data.csv\",\"sha256\":\"8baf6ac5d5fdff983db9db8614530a4d7d7ebe7de91739ca6774a034a6c3a516\",\"source_series_id\":\"FLRHOFTA\",\"source_title\":\"Lending rates; Housing credit; New loans funded in the month; Owner-occupied; All loans; All institutions\",\"source_unit\":\"Per cent per annum\",\"source_series_type\":\"Original\",\"source_url\":\"https://www.rba.gov.au/statistics/tables/csv/f6-data.csv\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false}},{\"i\":65,\"id\":\"FLRHIFTA\",\"n\":87,\"meta\":{\"title\":\"Lending rates; Housing credit; New loans funded in the month; Investment; All loans; All institutions\",\"description\":\"Lending rates; Housing credit; New loans funded in the month; Investment; All loans; All institutions\",\"frequency\":\"Monthly\",\"type\":\"Original\",\"units\":\"Per cent per annum\",\"source\":\"APRA, RBA\"},\"label\":\"Tasso nuovi mutui investitori\",\"unit\":\"% annuo\",\"f\":\"monthly\",\"engine\":null,\"source\":\"https://www.rba.gov.au/statistics/tables/csv/f6-data.csv\",\"provenance\":{\"source_file\":\"f6-data.csv\",\"sha256\":\"8baf6ac5d5fdff983db9db8614530a4d7d7ebe7de91739ca6774a034a6c3a516\",\"source_series_id\":\"FLRHIFTA\",\"source_title\":\"Lending rates; Housing credit; New loans funded in the month; Investment; All loans; All institutions\",\"source_unit\":\"Per cent per annum\",\"source_series_type\":\"Original\",\"source_url\":\"https://www.rba.gov.au/statistics/tables/csv/f6-data.csv\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false}},{\"i\":90,\"id\":\"GCONEXP\",\"n\":19,\"meta\":{\"title\":\"Consumer inflation expectations – 1-year ahead\",\"description\":\"Survey measure of consumer inflation expectations; Trimmed mean for 1-year ahead annual inflation rate; End-quarter observation\",\"frequency\":\"Quarterly\",\"type\":\"Original\",\"units\":\"Per cent\",\"source\":\"MI\"},\"label\":\"Aspettative inflazione famiglie 1Y · fine trimestre\",\"unit\":\"%\",\"f\":\"quarterly\",\"engine\":null,\"source\":\"https://www.rba.gov.au/statistics/tables/csv/g3-data.csv\",\"provenance\":{\"source_file\":\"g3-data.csv\",\"sha256\":\"29cce2cfde9f28d4594e732d7a113a135d19290fcba536e7d68bdb5457f7ce0e\",\"source_series_ids\":[\"GCONEXP\"],\"column\":1,\"definition\":\"Survey measure of consumer inflation expectations; Trimmed mean for 1-year ahead annual inflation rate; End-quarter observation\",\"publisher\":\"MI\",\"publication_date\":\"11-Sep-2026\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"non_numeric_entries_excluded\":[],\"commercial_redistribution_verified\":false}},{\"i\":94,\"id\":\"GMAREXPY\",\"n\":116,\"meta\":{\"title\":\"Market economists' inflation expectations – 1-year ahead\",\"description\":\"Survey measure of market economists' inflation expectations; Median inflation for 1 year ahead; Year-ended\",\"frequency\":\"Quarterly\",\"type\":\"Original\",\"units\":\"Per cent\",\"source\":\"RBA\"},\"label\":\"Aspettative inflazione economisti 1Y\",\"unit\":\"%\",\"f\":\"quarterly\",\"engine\":null,\"source\":\"https://www.rba.gov.au/statistics/tables/csv/g3-data.csv\",\"provenance\":{\"source_file\":\"g3-data.csv\",\"sha256\":\"29cce2cfde9f28d4594e732d7a113a135d19290fcba536e7d68bdb5457f7ce0e\",\"source_series_ids\":[\"GMAREXPY\"],\"column\":5,\"definition\":\"Survey measure of market economists' inflation expectations; Median inflation for 1 year ahead; Year-ended\",\"publisher\":\"RBA\",\"publication_date\":\"06-Nov-2026\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"non_numeric_entries_excluded\":[],\"commercial_redistribution_verified\":false}},{\"i\":95,\"id\":\"GMAREXPYY\",\"n\":109,\"meta\":{\"title\":\"Market economists' inflation expectations – 2-year ahead\",\"description\":\"Survey measure of market economists' inflation expectations; Median inflation for 2 years ahead; Year-ended\",\"frequency\":\"Quarterly\",\"type\":\"Original\",\"units\":\"Per cent\",\"source\":\"RBA\"},\"label\":\"Aspettative inflazione economisti 2Y\",\"unit\":\"%\",\"f\":\"quarterly\",\"engine\":null,\"source\":\"https://www.rba.gov.au/statistics/tables/csv/g3-data.csv\",\"provenance\":{\"source_file\":\"g3-data.csv\",\"sha256\":\"29cce2cfde9f28d4594e732d7a113a135d19290fcba536e7d68bdb5457f7ce0e\",\"source_series_ids\":[\"GMAREXPYY\"],\"column\":6,\"definition\":\"Survey measure of market economists' inflation expectations; Median inflation for 2 years ahead; Year-ended\",\"publisher\":\"RBA\",\"publication_date\":\"06-Nov-2026\",\"as_of\":\"2026-12-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"non_numeric_entries_excluded\":[],\"commercial_redistribution_verified\":false}}]")
def acquire_rba(cutoff):
    rows={}
    for url in sorted({s["source"] for s in SPECS}):
        try:
            raw,h=get(url);need(sha(raw)==h,"source digest")
            rows[url]={"status":"ACQUIRED","sha":h,"b64":base64.b64encode(raw).decode()}
        except Exception as e:rows[url]={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def table(ev):
    need(ev["status"]=="ACQUIRED",ev.get("reason","source unavailable"))
    raw=base64.b64decode(ev["b64"],validate=True);need(sha(raw)==ev["sha"],"receipt digest")
    rows=list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    heads=[i for i,r in enumerate(rows) if r and norm(r[0])=="series id"]
    need(len(heads)==1,"RBA ID row")
    i=heads[0];meta={norm(r[0]):r for r in rows[:i] if r and r[0].strip()}
    return [v.strip() for v in rows[i]],meta,rows[i+1:]
def values(ev,s,cutoff):
    ids,m,rows=table(ev);need(ids.count(s["id"])==1,"unique ID");j=ids.index(s["id"])
    need(all(m[k][j]==v for k,v in s["meta"].items()),"exact publisher metadata")
    released=datetime.strptime(m["publication date"][j],"%d-%b-%Y").date()
    need(released<=cutoff,"publication chronology")
    f="M" if s["f"]=="monthly" else "Q";b={}
    for r in rows:
        if not r or len(r)<=j or not r[0].strip():continue
        q=r[j].strip()
        if q.lower() in ("","-","na","n/a",".","..","not available for publication"):continue
        d=period(r[0].strip(),f);v=Decimal(q.replace(",",""));need(d not in b and v.is_finite(),"unique finite observation");b[d]=v
    # Economists' surveys can be published before the end of their reference quarter.
    # This applies only to the two verified forecast series, not realized macro indicators.
    def eligible(d):
        if s["i"] in (94,95):
            y,q=d.split("-Q");start=date(int(y),(int(q)-1)*3+1,1)
            return start<=released
        # GCONEXP is an end-quarter survey, not a realized quarterly aggregate.
        # Admit a current-quarter figure only after its official release in
        # the quarter's final month. Other series retain the exact prior guard.
        if s["i"]==90 and f=="Q":
            y,q=d.split("-Q")
            if released.year==int(y) and released.month==int(q)*3:
                return released<=cutoff
        return ending(d,f)<=cutoff
    need(all(eligible(d) for d in b),"unreleased or future observation")
    return b,released
def promote_rba(data,current,receipt,linked):
    p=receipt.get("rba_residual_v1") or {}
    if not p:return [],{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(p["cutoff"]);updates=[];reports=[]
    for s in SPECS:
        i=s["i"];f="M" if s["f"]=="monthly" else "Q"
        try:
            old=current["macro"]["AUD"][i];need(data["macro"]["AUD"][i]==old and ("AUD",i) not in linked,"independent source")
            need((old["label"],old["source_series_id"],old.get("engine_series_id"),old["unit"],old["frequency"],old["source_url"])==(s["label"],s["id"],s["engine"],s["unit"],s["f"],s["source"]),"site definition")
            need(old["current_vintage_provenance"]==s["provenance"],"pinned provenance")
            ev=p["rows"][s["source"]];b,released=values(ev,s,cutoff);a=history(old,f);lo,hi=min(a),max(a)
            need(len(a)>=s["n"] and a=={d:v for d,v in b.items() if lo<=d<=hi},"full exact historical overlap")
            tail=sorted((d,v) for d,v in b.items() if d>hi);out=copy.deepcopy(old)
            if tail:
                out["dates"] += [format_period(d,f,old["last_date"]) for d,v in tail]
                out["values"] += [float(v) for d,v in tail]
                out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                need(history(out,f)==a|dict(tail),"append precision")
                out["staging_update_receipt"]={"status":"RBA_RESIDUAL_VERIFIED","source_sha256":ev["sha"],"source_url":s["source"],"publication_date":released.isoformat(),"first_release_PIT_certified":False,"added":len(tail),"forecast_quarter_label":i in (94,95)}
                updates.append((i,out,{"currency":"AUD","site_index":i,"label":s["label"],"state":"APPENDED","reason":"RBA_RESIDUAL_VERIFIED","added":len(tail)}))
            reports.append({"i":i,"status":"APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"publication_date":released.isoformat(),"source_sha":ev["sha"]})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    rows=[]
    for i,out,r in updates:data["macro"]["AUD"][i]=out;rows.append(r)
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}

# Real wage growth: independently verify both official input series.
WPI_SOURCE="https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/wage-price-index-australia/sep-2026/634501.xlsx"
WPI_META={"title":"Percentage Change From Corresponding Quarter of Previous Year ;  Australia ;  Total hourly rates of pay excluding bonuses ;  Private and Public ;  All industries ;","unit":"Percent","type":"Seasonally Adjusted","frequency":"Quarter"}
def acquire(cutoff):
    from validation.visual28_rba_abs_revisions_v1 import discover
    from validation.visual28_abs_inventory_v1 import archive,HOST
    p=acquire_rba(cutoff)
    try:
        root,_=archive(WPI_SOURCE);page="https://"+HOST+root+"/latest-release"
        html,h=get(page);u=discover(html,page,WPI_SOURCE)
        raw,digest=get(u);need(0<len(raw)<=16000000 and sha(raw)==digest,"WPI archive digest")
        p["wpi"]={"url":u,"sha":digest,"b64":base64.b64encode(raw).decode(),"page":page,"page_sha":h,"page_b64":base64.b64encode(html).decode()}
    except Exception as e:p["wpi"]={"error":str(e)[:250]}
    return p
def promote(data,current,receipt,linked):
    rows,rep=promote_rba(data,current,receipt,linked)
    p=receipt.get("rba_residual_v1") or {}
    if "wpi" not in p:return rows,rep
    try:
        from openpyxl import load_workbook
        from validation.visual28_abs_inventory_v1 import scan
        from validation.visual28_rba_abs_revisions_v1 import discover
        cutoff=date.fromisoformat(p["cutoff"]);s=current["macro"]["AUD"][121]
        need(data["macro"]["AUD"][121]==s and ("AUD",121) not in linked and s.get("context_only") is True,"independent derived row")
        need((s["source_series_id"],s["unit"],s["frequency"],s["label"])==("DERIVED_A83895396W_GCPIAGYP","% YoY, calcolo","quarterly","Salari reali · WPI deflazionato YoY"),"derived identity")
        need(s["current_vintage_provenance"]["source_series_ids"]==["A83895396W","GCPIAGYP"],"input provenance")
        e=p["wpi"];raw=base64.b64decode(e["b64"],validate=True);page=base64.b64decode(e["page_b64"],validate=True)
        need(0<len(raw)<=16000000 and sha(raw)==e["sha"] and sha(page)==e["page_sha"] and discover(page,e["page"],WPI_SOURCE)==e["url"],"WPI archive route and digest")
        wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
        try:x=scan(wb,[(8,{"source_series_id":"A83895396W"})])["A83895396W"]
        finally:wb.close()
        need(len(x)==1 and all(x[0][k]==v for k,v in WPI_META.items()),"WPI exact definition")
        w={}
        for dt,q in x[0]["values"]:
            k=f"{dt.year}-Q{(dt.month-1)//3+1}"
            need(k not in w and type(q) in (float,int) and Decimal(str(q)).is_finite(),"WPI unique finite quarter")
            if ending(k,"Q")<=cutoff:w[k]=Decimal(str(q))
        spec=next(x for x in SPECS if x["i"]==3);ce=p["rows"][spec["source"]];c,released=values(ce,spec,cutoff)
        for i,v in [(8,w),(3,c)]:
            old=history(current["macro"]["AUD"][i],"Q")
            need(old=={k:q for k,q in v.items() if min(old)<=k<=max(old)},"official input history changed")
        a=history(s,"Q");z={}
        for k in sorted(set(w)&set(c)):
            if k<min(a):continue
            need(c[k]!=-100,"nonzero deflator")
            z[k]=((1+w[k]/100)/(1+c[k]/100)-1)*100
            z[k]=z[k].quantize(Decimal("0.000001"),rounding=ROUND_HALF_UP)
        need(len(a)>=113 and a=={k:v for k,v in z.items() if min(a)<=k<=max(a)},"full exact derived history")
        tail=sorted(k for k in z if k>max(a));ordinal=lambda k:int(k[:4])*4+int(k[-1])
        need(all(ordinal(n)==ordinal(o)+1 for o,n in zip([max(a)]+tail,tail)),"quarter continuity")
        if tail:
            out=copy.deepcopy(s);out["dates"] += [format_period(k,"Q",s["last_date"]) for k in tail];out["values"] += [float(z[k]) for k in tail]
            out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
            need(history(out,"Q")==a|{k:z[k] for k in tail},"derived precision")
            out["staging_update_receipt"]={"status":"AU_REAL_WPI_EXACT_VERIFIED","source_sha256":e["sha"],"source_url":e["url"],"cpi_sha256":ce["sha"],"added":len(tail),"first_release_PIT_certified":False}
            data["macro"]["AUD"][121]=out;rows.append({"currency":"AUD","site_index":121,"label":s["label"],"state":"APPENDED","reason":"AU_REAL_WPI_EXACT_VERIFIED","added":len(tail)})
        rep["rows"].append({"i":121,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(z)})
        rep["verified"]+=1;rep["added"]+=len(tail)
    except Exception as e:rep["rows"].append({"i":121,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,rep
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    r=json.loads(a.receipt.read_text());r["rba_residual_v1"]=acquire(date.today());a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2))
if __name__=="__main__":main()
