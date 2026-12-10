"""Exact official BOJ household expectations and BOC business inflation expectations."""
import copy,json,re,base64,csv,io
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
SPECS=json.loads("[{\"c\":\"JPY\",\"i\":46,\"label\":\"BoJ famiglie · quota attesa rincari 1Y\",\"id\":\"JP_BOJ_OPINION_PRICE_UP_SHARE_1Y\",\"unit\":\"% rispondenti\",\"n\":82,\"source\":\"https://www.boj.or.jp/en/research/o_survey/survey04.csv\",\"p\":{\"source_file\":\"survey04.csv\",\"sha256\":\"3d5c9edfc664751a9bacf7bf0ee620871420605683e1556983f2f07f9cb72213\",\"source_url\":\"https://www.boj.or.jp/en/research/o_survey/survey04.csv\",\"source_series_id\":\"JP_BOJ_OPINION_PRICE_UP_SHARE_1Y\",\"definition\":\"Somma colonne 21 e 22 (indici zero-based), will go up significantly + slightly, % rispondenti; non tasso di inflazione atteso\",\"as_of\":\"2026-12-01\",\"added_count\":27,\"overlap_count\":4,\"revisions\":[],\"first_date\":\"2019-03\",\"last_date\":\"2026-09\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"prior_provenance\":{\"status\":\"OFFICIAL_SURVEY_PARTIAL_HISTORY_NOT_PIT\",\"as_of\":\"2026-11-30\"}},\"route\":{\"checked_as_of\":\"2026-12-01\",\"automatic_sync_approved\":false,\"status\":\"official_archive_manual_import_verified\",\"source_url\":\"https://www.boj.or.jp/en/research/o_survey/survey04.csv\",\"source_series_id\":\"JP_BOJ_OPINION_PRICE_UP_SHARE_1Y\",\"official_release_urls\":[\"https://www.boj.or.jp/en/research/o_survey/ishiki2610.htm\"],\"stored_history_validation\":{\"count\":4,\"first_date\":\"2025-12\",\"last_date\":\"2026-09\",\"method\":\"Trascrizione dei valori pubblicati nelle survey; storico parziale\",\"homogeneous_latest_vintage_verified\":false},\"archive_validation_20261201\":{\"source_file\":\"survey04.csv\",\"sha256\":\"3d5c9edfc664751a9bacf7bf0ee620871420605683e1556983f2f07f9cb72213\",\"source_url\":\"https://www.boj.or.jp/en/research/o_survey/survey04.csv\",\"source_series_id\":\"JP_BOJ_OPINION_PRICE_UP_SHARE_1Y\",\"definition\":\"Somma colonne 21 e 22 (indici zero-based), will go up significantly + slightly, % rispondenti; non tasso di inflazione atteso\",\"as_of\":\"2026-12-01\",\"added_count\":27,\"overlap_count\":4,\"revisions\":[],\"first_date\":\"2019-03\",\"last_date\":\"2026-09\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"prior_provenance\":{\"status\":\"OFFICIAL_SURVEY_PARTIAL_HISTORY_NOT_PIT\",\"as_of\":\"2026-11-30\"}}},\"engine\":null},{\"c\":\"JPY\",\"i\":74,\"label\":\"BoJ famiglie · inflazione attesa mediana 1Y\",\"id\":\"JP_BOJ_OPINION_PRICE_MEDIAN_1Y\",\"unit\":\"%\",\"n\":82,\"source\":\"https://www.boj.or.jp/en/research/o_survey/survey04.csv\",\"p\":{\"status\":\"OFFICIAL_CURRENT_ARCHIVE_NOT_PIT\",\"source_file\":\"survey04.csv\",\"sha256\":\"3d5c9edfc664751a9bacf7bf0ee620871420605683e1556983f2f07f9cb72213\",\"source_url\":\"https://www.boj.or.jp/en/research/o_survey/survey04.csv\",\"definition\":\"Mediana delle variazioni percentuali attese a un anno, colonna 28.\",\"automatic_sync_approved\":false,\"point_in_time\":false},\"route\":{\"status\":\"official_uploaded_archive_verified_not_automated\",\"automatic_sync_approved\":false,\"source_url\":\"https://www.boj.or.jp/en/research/o_survey/survey04.csv\",\"source_series_id\":\"JP_BOJ_OPINION_PRICE_MEDIAN_1Y\"},\"engine\":null},{\"c\":\"JPY\",\"i\":75,\"label\":\"BoJ famiglie · inflazione attesa mediana 5Y\",\"id\":\"JP_BOJ_OPINION_PRICE_MEDIAN_5Y\",\"unit\":\"% annuo\",\"n\":82,\"source\":\"https://www.boj.or.jp/en/research/o_survey/survey04.csv\",\"p\":{\"status\":\"OFFICIAL_CURRENT_ARCHIVE_NOT_PIT\",\"source_file\":\"survey04.csv\",\"sha256\":\"3d5c9edfc664751a9bacf7bf0ee620871420605683e1556983f2f07f9cb72213\",\"source_url\":\"https://www.boj.or.jp/en/research/o_survey/survey04.csv\",\"definition\":\"Mediana del tasso medio annuo atteso nei prossimi cinque anni, colonna 49.\",\"automatic_sync_approved\":false,\"point_in_time\":false},\"route\":{\"status\":\"official_uploaded_archive_verified_not_automated\",\"automatic_sync_approved\":false,\"source_url\":\"https://www.boj.or.jp/en/research/o_survey/survey04.csv\",\"source_series_id\":\"JP_BOJ_OPINION_PRICE_MEDIAN_5Y\"},\"engine\":null},{\"c\":\"JPY\",\"i\":76,\"label\":\"BoJ famiglie · quota attesa rincari 5Y\",\"id\":\"JP_BOJ_OPINION_PRICE_UP_SHARE_5Y\",\"unit\":\"% rispondenti\",\"n\":82,\"source\":\"https://www.boj.or.jp/en/research/o_survey/survey04.csv\",\"p\":{\"status\":\"OFFICIAL_CURRENT_ARCHIVE_NOT_PIT\",\"source_file\":\"survey04.csv\",\"sha256\":\"3d5c9edfc664751a9bacf7bf0ee620871420605683e1556983f2f07f9cb72213\",\"source_url\":\"https://www.boj.or.jp/en/research/o_survey/survey04.csv\",\"definition\":\"Somma quote rincari significativi e lievi nei prossimi cinque anni, colonne 30 e 31; non tasso atteso.\",\"automatic_sync_approved\":false,\"point_in_time\":false},\"route\":{\"status\":\"official_uploaded_archive_verified_not_automated\",\"automatic_sync_approved\":false,\"source_url\":\"https://www.boj.or.jp/en/research/o_survey/survey04.csv\",\"source_series_id\":\"JP_BOJ_OPINION_PRICE_UP_SHARE_5Y\"},\"engine\":null},{\"c\":\"CAD\",\"i\":49,\"label\":\"BoC BOS · imprese: CPI atteso sopra 3% (2Y)\",\"id\":\"CA_BOC_BOS_INFL_ABOVE3\",\"unit\":\"% imprese\",\"n\":5,\"source\":\"https://www.bankofcanada.ca/publications/bos/business-outlook-survey-data/\",\"p\":{\"status\":\"OFFICIAL_SURVEY_PARTIAL_HISTORY_NOT_PIT\",\"as_of\":\"2026-11-30\"},\"route\":{\"checked_as_of\":\"2026-11-30\",\"automatic_sync_approved\":false,\"status\":\"official_source_identified_partial_manual_history\",\"source_url\":\"https://www.bankofcanada.ca/publications/bos/business-outlook-survey-data/\",\"source_series_id\":\"CA_BOC_BOS_INFL_ABOVE3\",\"official_release_urls\":[\"https://www.bankofcanada.ca/publications/bos/business-outlook-survey-data/\"],\"stored_history_validation\":{\"count\":5,\"first_date\":\"2025-07\",\"last_date\":\"2026-07\",\"method\":\"Tabella ufficiale BoC, cinque trimestri\",\"homogeneous_latest_vintage_verified\":false}},\"engine\":null}]")
JP_URL="https://www.boj.or.jp/en/research/o_survey/survey04.csv"
CA_URL="https://www.bankofcanada.ca/valet/observations/group/Business_Outlook_Survey/json"
def acquire(cutoff):
    rows={}
    for url in (JP_URL,CA_URL):
        try:
            raw,h=get(url);need(sha(raw)==h,"source digest");rows[url]={"status":"ACQUIRED","sha":h,"b64":base64.b64encode(raw).decode()}
        except Exception as e:rows[url]={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def raw_bytes(ev):
    need(ev["status"]=="ACQUIRED",ev.get("reason","source unavailable"))
    raw=base64.b64decode(ev["b64"],validate=True);need(sha(raw)==ev["sha"],"receipt digest");return raw
def jp(ev,i):
    raw=raw_bytes(ev)
    try:r=list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    except UnicodeDecodeError:r=list(csv.reader(io.StringIO(raw.decode("cp932"))))
    need(r[1][21]=="Outlook for Price Levels One Year from Now" and r[1][30]=="Outlook for Price Levels over the Next Five Years","survey question identity")
    need(r[1][27]=="Outlook for Price Levels One Year from Now (Specific Figures)" and r[1][48]=="Outlook for Price Levels over the Next Five Years (Specific Figures)","quantitative question identity")
    need([r[5][j] for j in [21,22,28,30,31,49]]==["Will go up significantly","Will go up slightly","Median (Note 2)","Will go up significantly","Will go up slightly","Median (Note 2)"],"answer column identity")
    cols={46:[21,22],74:[28],75:[49],76:[30,31]}[i];b={}
    for row in r[6:]:
        if not row:continue
        m=re.fullmatch(r"(19\d{2}|20\d{2})年(\d{1,2})月",row[0].strip())
        if not m:continue
        month=int(m[2]);need(month in (3,6,9,12),"quarter anchor");d=m[1]+"-Q"+str(month//3)
        need(len(row)>max(cols) and d not in b,"unique survey period")
        q=sum(Decimal(row[j].strip().replace(",","")) for j in cols)
        need(q.is_finite(),"finite survey");b[d]=q
    return b
def ca(ev):
    j=json.loads(raw_bytes(ev));m=j["seriesDetail"]["ABOVE3"]
    need(m["label"]=="Above 3 per cent (% of firms)" and m["description"]=="Inflation Expectations - Over the next two years, what do you expect the annual rate of inflation to be, based on the consumer price index?" and m["dateFormat"]=="quarterly","BoC exact survey definition")
    b={}
    for x in j["observations"]:
        v=x.get("ABOVE3",{}).get("v")
        if v in ("",None):continue
        d=x["d"];need(re.fullmatch(r"\d{4}-\d{2}-\d{2}",d) or re.fullmatch(r"\d{4}-\d{2}",d),"date format")
        k=d[:4]+"-Q"+str((int(d[5:7])-1)//3+1);q=Decimal(v);need(k not in b and q.is_finite() and 0<=q<=100,"unique survey observation");b[k]=q
    return b
def promote(data,current,receipt,linked):
    p=receipt.get("survey_exact_v1") or {}
    if not p:return [],{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(p["cutoff"]);updates=[];reports=[]
    for s in SPECS:
        c,i=s["c"],s["i"]
        try:
            old=current["macro"][c][i];need(data["macro"][c][i]==old and (c,i) not in linked,"independent source")
            need((old["label"],old["source_series_id"],old.get("engine_series_id"),old["unit"],old["frequency"],old["source_url"])==(s["label"],s["id"],s["engine"],s["unit"],"quarterly",s["source"]),"site definition")
            need(old["current_vintage_provenance"]==s["p"] and old["external_sync_route"]==s["route"],"pinned provenance")
            url=JP_URL if c=="JPY" else CA_URL;ev=p["rows"][url];b=jp(ev,i) if c=="JPY" else ca(ev)
            a=history(old,"Q");lo,hi=min(a),max(a);need(len(a)>=s["n"] and a=={d:v for d,v in b.items() if lo<=d<=hi},"exact historical coverage")
            tail=sorted((d,v) for d,v in b.items() if d>hi and ending(d,"Q")<=cutoff);out=copy.deepcopy(old)
            if tail:
                out["dates"] += [format_period(d,"Q",old["last_date"]) for d,v in tail]
                out["values"] += [float(v) for d,v in tail];out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                need(history(out,"Q")==a|dict(tail),"append precision")
                out["staging_update_receipt"]={"status":"SURVEY_EXACT_VERIFIED","source_sha256":ev["sha"],"source_url":url,"first_release_PIT_certified":False,"added":len(tail),"observed_as_of":p["cutoff"]}
                updates.append((c,i,out,{"currency":c,"site_index":i,"label":s["label"],"state":"APPENDED","reason":"SURVEY_EXACT_VERIFIED","added":len(tail)}))
            reports.append({"c":c,"i":i,"status":"APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"source_sha":ev["sha"]})
        except Exception as e:reports.append({"c":c,"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    rows=[]
    for c,i,out,r in updates:data["macro"][c][i]=out;rows.append(r)
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    r=json.loads(a.receipt.read_text());r["survey_exact_v1"]=acquire(date.today());a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2))
if __name__=="__main__":main()
