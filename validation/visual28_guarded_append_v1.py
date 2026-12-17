"""Visual 28: guarded, append-only Macro shadow assembly; never publishes."""
import argparse
import copy
import hashlib
import json
import math
import re
from datetime import date
from pathlib import Path

PAT = re.compile(rb'<script id="snapshot" type="application/json">(.*?)</script>', re.S)
CANONICAL = "8bdddc35489f00d00e0d7e91bef7595acb866ee5ba610eb501973db249e9059c"
REVIEWED_SHADOW = "1dfa7062d5cbc50fc43e1ff0b00e0292de67c7237ea99b8c90a44dc61d57b3b6"
REVIEWED_CROSS_SECTION = "d401ca453300c94696f48d023cd726db33d6fa25c5dab7cebce53d07d24df13a"
REVIEWED_FRED_EXTENSION = "aa209c7e9913451395098e5b737140e42b6fed7b279dbc7703b4bff1cbaef3d9"
REVIEWED_EUROZONE = "431c3b1e2c1261058b665016b91d48049938334ce62a0af6c7095c376f5f554e"
REVIEWED_UK = "a7fb20fae0c5dde1f34c8e7ceac96d97a404ad643cc6dda8b147e98455f02c21"
REVIEWED_CHF_MACRO = "8cbadd523c45c0415a09fa75ee1042bf0983c86f3b9ee00edf101e9643a897de"
CONTRACTS = {
    ("JPY", "JP_NEW_LOANS_RATE_history_value"): ("DLLR2CIDBNL1", "BOJ_IR04"),
    ("GBP", "UK_SECURED_LENDING_YOY_history_value"): ("LPMVTYI","BOE_IADB"),
    ("GBP", "UK_MORTGAGE_RATE_2Y_75LTV_history_value"): ("IUMBV34","BOE_IADB"),
    ("GBP", "UK_BOE_APF_LOAN_history_value"): ("RPWZ4TM","BOE_IADB"),
    ("GBP", "UK_BOE_RESERVE_BALANCES_history_value"): ("RPWB56A","BOE_IADB"),
    ("EUR", "EA_HICP_CORE_YOY_history_value"): ("TOT_X_NRG_FOOD", "EUROSTAT"),
    ("EUR", "EA_HICP_HEADLINE_YOY_history_value"): ("TOTAL", "EUROSTAT"),
    ("EUR", "EA_HICP_SERVICES_YOY_history_value"): ("SERV", "EUROSTAT"),
    ("EUR", "EA_EUROSYSTEM_TOTAL_ASSETS_history_value"): ("ILM.W.U2.C.T000000.Z5.Z01", "ECB"),
    ("EUR", "EA_EXCESS_LIQUIDITY_history_value"): ("ILM.D.U2.C.EXLIQ.U2.EUR", "ECB"),
    ("USD", "US_MORTGAGE30US_history_MORTGAGE30US"): ("MORTGAGE30US", "FRED"),
    ("USD", "US_DTWEXBGS_history_value"): ("DTWEXBGS", "FRED"),
    ("USD", "US_T10YIE_history_T10YIE"): ("T10YIE", "FRED"),
    ("USD", "US_DFII10_history_DFII10"): ("DFII10", "FRED"),
    ("USD", "US_THREEFYTP10_history_THREEFYTP10"): ("THREEFYTP10", "FRED"),
    ("AUD", "AU_FCMYGBAG5D_history_FCMYGBAG5D"): ("FCMYGBAG5D", "RBA"),
    ("AUD", "AU_FCMYGBAGID_history_FCMYGBAGID"): ("FCMYGBAGID", "RBA"),
}
FRED_CONTRACTS = {
    "THREEFYTP10": ("Percent", "D", "daily", "Term premium 10Y", "legacy"),
    "MORTGAGE30US": ("Percent", "W", "weekly", "Mutuo 30Y", "legacy"),
    "DTWEXBGS": ("Index Jan 2006=100", "D", "daily", "Dollaro trade-weighted", "legacy"),
    "T10YIE": ("Percent", "D", "daily", "Breakeven 10Y", "direct"),
    "DFII10": ("Percent", "D", "daily", "Real yield 10Y", "direct"),
}
CURRENCIES = set("USD EUR GBP JPY CHF CAD AUD NZD".split())
ALLOWED = {"dates", "values", "last_date", "last_value", "observation_count", "staging_update_receipt"}

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()

def digest(v):
    return isinstance(v, str) and re.fullmatch(r"[a-f0-9]{64}", v) is not None

def day(s):
    need(isinstance(s, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", s), "invalid daily date")
    return date.fromisoformat(s)

def snapshot(raw):
    matches = list(PAT.finditer(raw))
    need(len(matches)==1, "snapshot marker count")
    return json.loads(matches[0].group(1))

def series(row):
    ds, vs = row["dates"], row["values"]
    need(bool(ds) and len(ds)==len(vs) and ds==sorted(set(ds)), "date inventory or order")
    need(all(type(v) in (float,int) and math.isfinite(v) for v in vs), "invalid observation")
    need(row["last_date"]==ds[-1] and row["last_value"]==vs[-1], "summary mismatch")
    for d in ds:
        day(d)
    return dict(zip(ds,vs))

EURO_CONTRACTS = {
    "TOT_X_NRG_FOOD": ("Percent YoY","M","monthly","HICP core"),
    "TOTAL": ("% YoY","M","monthly","HICP headline"),
    "SERV": ("Percent YoY","M","monthly","HICP servizi"),
    "ILM.W.U2.C.T000000.Z5.Z01": ("EUR millions","W","weekly","Eurosistema — totale attivi"),
    "ILM.D.U2.C.EXLIQ.U2.EUR": ("EUR millions","D","daily","Liquidità in eccesso"),
}
ENGINE_URL="https://github.com/robybizkit77-blip/global-macro-fx-quant/blob/main/live_data/sections/MACRO_SERIES.json"

def euro_period(s, freq):
    if freq=="M":
        need(re.fullmatch(r"\d{4}-\d{2}(?:-01)?",s) is not None,"monthly date")
        date.fromisoformat(s[:7]+"-01")
        return s[:7]
    if freq=="W":
        need(re.fullmatch(r"\d{4}-W\d{2}",s) is not None,"ISO week")
        date.fromisocalendar(int(s[:4]),int(s[-2:]),7)
        return s
    if s.endswith("T00:00:00Z"):
        s=s[:-10]
    day(s)
    return s

def euro_end(s,freq):
    from calendar import monthrange
    if freq=="M":
        y,m=map(int,s.split("-"))
        return date(y,m,monthrange(y,m)[1])
    if freq=="W":
        return date.fromisocalendar(int(s[:4]),int(s[-2:]),7)
    return day(s)

def euro_series(row,freq):
    ds,vs=row["dates"],row["values"]
    keys=[euro_period(d,freq) for d in ds]
    need(bool(ds) and len(ds)==len(vs) and keys==sorted(set(keys)),"Euro period inventory")
    need(all(type(v) in (float,int) and math.isfinite(v) for v in vs),"Euro values")
    need(row["last_date"]==ds[-1] and row["last_value"]==vs[-1],"Euro summary")
    return dict(zip(keys,vs))

def euro_receipt(row,source,kind,cutoff,upstream_blob):
    from urllib.parse import urlparse,parse_qs
    unit,freq,_,_=EURO_CONTRACTS[source]
    need(row["unit"]==unit and row["frequency"]==freq,"Euro unit/frequency")
    p=row["current_vintage_provenance"]
    need(p["source_series_first_release_PIT_certified"] is False and day(p["runner_first_seen_utc"][:10])<=cutoff,"Euro receipt chronology")
    need(euro_end(euro_period(row["last_date"],freq),freq)<=day(p["runner_first_seen_utc"][:10]),"unreleased period")
    u=urlparse(p["source_url"])
    need(u.scheme=="https" and not u.username and not u.password and not u.port,"source URL")
    q=parse_qs(u.query)
    result={"status":"UNPUBLISHED_SHADOW","upstream_blob":upstream_blob,"first_release_PIT_certified":False}
    if kind=="EUROSTAT":
        filters={"freq":"M","unit":"RCH_A","coicop18":source,"geo":"EA"}
        need(p["status"]=="OFFICIAL_CURRENT_REVISED_HISTORY_NOT_PIT" and p["definition"]=={"dataset":"prc_hicp_minr","filters":filters,"geography":"EA changing composition"},"Eurostat definition")
        need(u.hostname=="ec.europa.eu" and u.path=="/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_minr" and all(q.get(k)==[v] for k,v in filters.items()),"Eurostat route")
        need(digest(p["source_json_sha256"]),"Eurostat hash")
        result.update(source_json_sha256=p["source_json_sha256"],release_finality="NOT_CERTIFIED")
        if source=="TOTAL":
            result["method"]="official Eurostat annual rate; retained earlier index-derived history; exact overlap"
    else:
        path="/service/data/"+source.replace("ILM.","ILM/",1)
        need(p["status"]=="ECB_CURRENT_REVISED_HISTORY_NOT_PIT" and p["source_series_id"]==source and p["no_synthetic_dates"] is True,"ECB identity")
        need(u.hostname=="data-api.ecb.europa.eu" and u.path==path and q.get("format")==["csvdata"] and digest(p["source_csv_sha256"]),"ECB route/hash")
        result["source_csv_sha256"]=p["source_csv_sha256"]
        result["source_series_id"]=source
    return result

def update_euro_row(site,upstream,key,cutoff,upstream_blob):
    source,kind=CONTRACTS[key]
    unit,freq,sitefreq,label=EURO_CONTRACTS[source]
    need(site["engine_series_id"]==upstream["id"]==key[1] and site["unit"]==unit and site["frequency"]==sitefreq and site["label"]==label,"Euro site identity")
    if source=="TOTAL":
        r=site["engine_reconciliation"]
        need(site["source_series_id"]=="CP0000EZCCM086NEST" and site["source_url"]=="https://fred.stlouisfed.org/data/CP0000EZCCM086NEST" and r["engine_candidate_id"]==key[1] and r["automatic_sync_approved"] is True and r["status"]=="full_overlap_verified_append_only","headline historical bridge")
    else:
        need(site["source_url"]==ENGINE_URL,"Euro site route")
        if kind=="EUROSTAT":
            need(site["source_series_id"]==key[1],"Eurostat site identity")
    a,b=euro_series(site,freq),euro_series(upstream,freq)
    need(site["observation_count"]==len(a),"Euro count")
    need(euro_end(max(a),freq)<=cutoff and euro_end(max(b),freq)<=cutoff,"Euro future period")
    receipt=euro_receipt(upstream,source,kind,cutoff,upstream_blob)
    lo,hi=max(min(a),min(b)),min(max(a),max(b))
    aa={d:v for d,v in a.items() if lo<=d<=hi}
    bb={d:v for d,v in b.items() if lo<=d<=hi}
    need(len(aa)>=20 and aa==bb,"Euro overlap mismatch")
    tail=[(d,v) for d,v in b.items() if d>max(a)]
    if not tail:return copy.deepcopy(site),len(aa),0
    hk="source_json_sha256" if kind=="EUROSTAT" else "source_csv_sha256"
    need(site.get("staging_update_receipt",{}).get(hk)!=receipt[hk],"Euro append without new receipt")
    out=copy.deepcopy(site)
    ds=[d+"-01" if freq=="M" and len(site["last_date"])==10 else d for d,_ in tail]
    out["dates"]+=ds
    out["values"]+=[v for _,v in tail]
    out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
    receipt["overlap_exact"]=len(aa)
    out["staging_update_receipt"]=receipt
    need(euro_series(out,freq)==a|dict(tail),"Euro append scope")
    return out,len(aa),len(tail)

def align_euro_liquidity(data):
    src=[s for s in data["macro"]["EUR"] if s.get("engine_series_id")=="EA_EXCESS_LIQUIDITY_history_value"]
    need(len(src)==1,"ECB liquidity macro identity")
    src=src[0]; view=data["liq"]["EUR"]["liquidity"]
    need(all(view.get(k)==src.get(k) for k in ("unit","source_url","source_series_id","label")),"ECB shared identity")
    a,b=euro_series(view,"D"),euro_series(src,"D")
    need(a=={d:v for d,v in b.items() if min(a)<=d<=max(a)},"ECB shared history mismatch")
    tail=[(d,v) for d,v in b.items() if d>max(a)]
    if "observation_count" in view:need(view["observation_count"]==len(a),"ECB shared count")
    if tail:
        view["dates"] += [d for d,_ in tail]
        view["values"] += [v for _,v in tail]
        view.update(last_date=view["dates"][-1],last_value=view["values"][-1])
        if "observation_count" in view:view["observation_count"]=len(view["dates"])
    return {"currency":"EUR","view":"liquidity","added":len(tail),"last_date":view["last_date"]}

UK_CONTRACTS = {
    "LPMVTYI": ("Percent","M","monthly","Credito garantito / secured lending YoY",None),
    "IUMBV34": ("Percent","M","monthly","Tasso mutuo 2Y 75% LTV","UK_MORTGAGE_RATE_2Y_75LTV_history_value"),
    "RPWZ4TM": ("GBP millions","W","weekly","BoE — APF loan",None),
    "RPWB56A": ("GBP millions","W","weekly","BoE — reserve balances",None),
}
def uk_period(s,freq):
    from datetime import datetime
    from calendar import monthrange
    if freq=="W":
        return day(s).isoformat()
    need(freq=="M","UK frequency")
    if re.fullmatch(r"\d{4}-\d{2}",s):
        return day(s+"-01").isoformat()[:7]
    if re.fullmatch(r"\d{2} [A-Z][a-z]{2} \d{4}",s):
        d=datetime.strptime(s,"%d %b %Y").date()
        need(d.day==monthrange(d.year,d.month)[1],"UK source month-end")
    else:
        d=day(s)
        need(d.day in (1,monthrange(d.year,d.month)[1]),"UK month anchor")
    return d.isoformat()[:7]

def uk_series(row,freq):
    ds,vs=row["dates"],row["values"]
    keys=[uk_period(d,freq) for d in ds]
    need(bool(ds) and len(ds)==len(vs) and keys==sorted(set(keys)),"UK period inventory")
    need(all(type(v) in (float,int) and math.isfinite(v) for v in vs),"UK observations")
    need(row["last_date"]==ds[-1] and row["last_value"]==vs[-1],"UK summary")
    return dict(zip(keys,vs))

def uk_end(s,freq):
    return euro_end(s,"M") if freq=="M" else day(s)

def uk_receipt(row,source,cutoff,upstream_blob):
    from urllib.parse import urlparse,parse_qs
    unit,freq,_,_,_=UK_CONTRACTS[source]
    p=row["current_vintage_provenance"]
    need(row["unit"]==unit and row["frequency"]==freq,"UK unit/frequency")
    need(p["status"]=="BOE_IADB_CURRENT_REVISED_HISTORY_NOT_PIT" and p["source_series_id"]==source and p["source_series_first_release_PIT_certified"] is False,"BoE series identity")
    need(uk_end(uk_period(row["last_date"],freq),freq)<=day(p["runner_first_seen_utc"][:10])<=cutoff,"BoE receipt chronology")
    u=urlparse(p["source_url"]); q=parse_qs(u.query)
    need(u.scheme=="https" and u.hostname=="www.bankofengland.co.uk" and not u.username and not u.password and not u.port and u.path=="/boeapps/database/_iadb-fromshowcolumns.asp" and q.get("SeriesCodes")==[source] and q.get("csv.x")==["yes"],"BoE route")
    need(digest(p["source_csv_sha256"]),"BoE source hash")
    return {"status":"UNPUBLISHED_SHADOW","upstream_blob":upstream_blob,"source_series_id":source,"source_csv_sha256":p["source_csv_sha256"],"first_release_PIT_certified":False}

def uk_format(period,previous,freq):
    from calendar import monthrange
    if freq=="W":return period
    y,m=map(int,period.split("-"))
    end=date(y,m,monthrange(y,m)[1])
    if len(previous)==7:return period
    if previous.endswith("-01"):return period+"-01"
    if re.fullmatch(r"\d{2} [A-Z][a-z]{2} \d{4}",previous):return end.strftime("%d %b %Y")
    return end.isoformat()

def update_uk_row(site,upstream,key,cutoff,upstream_blob):
    source,_=CONTRACTS[key]
    unit,freq,sitefreq,label,site_id=UK_CONTRACTS[source]
    need(site["engine_series_id"]==upstream["id"]==key[1] and site["label"]==label and site["unit"]==unit and site["frequency"]==sitefreq and site["source_url"]==ENGINE_URL and site.get("source_series_id")==site_id,"UK site contract")
    a,b=uk_series(site,freq),uk_series(upstream,freq)
    need(site["observation_count"]==len(a),"UK count")
    need(uk_end(max(a),freq)<=cutoff and uk_end(max(b),freq)<=cutoff,"UK future period")
    receipt=uk_receipt(upstream,source,cutoff,upstream_blob)
    lo,hi=max(min(a),min(b)),min(max(a),max(b))
    aa={d:v for d,v in a.items() if lo<=d<=hi};bb={d:v for d,v in b.items() if lo<=d<=hi}
    need(len(aa)>=20 and aa==bb,"UK overlap mismatch")
    tail=[(d,v) for d,v in b.items() if d>max(a)]
    if not tail:return copy.deepcopy(site),len(aa),0
    need(site.get("staging_update_receipt",{}).get("source_csv_sha256")!=receipt["source_csv_sha256"],"UK append without new receipt")
    out=copy.deepcopy(site)
    out["dates"] += [uk_format(d,site["last_date"],freq) for d,_ in tail]
    out["values"] += [v for _,v in tail]
    out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
    receipt["overlap_exact"]=len(aa);out["staging_update_receipt"]=receipt
    need(uk_series(out,freq)==a|dict(tail),"UK append scope")
    return out,len(aa),len(tail)

def align_uk_liquidity(data):
    rows=[]
    for k,i,freq in (("credit","UK_SECURED_LENDING_YOY_history_value","M"),("liquidity","UK_BOE_RESERVE_BALANCES_history_value","W")):
        hits=[s for s in data["macro"]["GBP"] if s.get("engine_series_id")==i]
        need(len(hits)==1,"UK shared identity")
        src=hits[0];view=data["liq"]["GBP"][k]
        need(all(src.get(x)==view.get(x) for x in ("unit","source_url","source_series_id","label")),"UK shared contract")
        a,b=uk_series(view,freq),uk_series(src,freq)
        need(a=={d:v for d,v in b.items() if min(a)<=d<=max(a)},"UK shared history")
        if "observation_count" in view:need(view["observation_count"]==len(a),"UK shared count")
        tail=[(d,v) for d,v in b.items() if d>max(a)]
        if tail:
            view["dates"] += [uk_format(d,view["last_date"],freq) for d,_ in tail]
            view["values"] += [v for _,v in tail]
            view.update(last_date=view["dates"][-1],last_value=view["values"][-1])
            if "observation_count" in view:view["observation_count"]=len(view["dates"])
        need(uk_series(view,freq)==a|dict(tail),"UK shared scope")
        rows.append({"currency":"GBP","view":k,"added":len(tail),"last_date":view["last_date"]})
    return rows

def jp_loan_receipt(row,source,cutoff,upstream_blob):
    from urllib.parse import urlparse,parse_qs
    p=row["current_vintage_provenance"]
    need(source=="DLLR2CIDBNL1" and row["unit"]=="Percent per annum" and row["frequency"]=="M","BOJ loan identity/unit/frequency")
    need(p["status"]=="BOJ_CURRENT_REVISED_HISTORY_NOT_PIT" and p["source_series_id"]==source and p["source_database"]=="IR04" and p["source_series_first_release_PIT_certified"] is False,"BOJ loan provenance")
    need(p["source_metadata"]=={"SERIES_CODE":source,"UNIT":"Percent per annum","FREQUENCY":"MONTHLY","NAME_OF_TIME_SERIES":"New Loans and Discounts/Total/Domestically Licensed Banks"},"BOJ loan metadata")
    u=urlparse(p["source_url"]); q=parse_qs(u.query)
    need(u.scheme=="https" and u.hostname=="www.stat-search.boj.or.jp" and not u.username and not u.password and not u.port and u.path=="/api/v1/getDataCode" and all(q.get(k)==[v] for k,v in {"format":"json","lang":"en","db":"IR04","code":source}.items()),"BOJ loan route")
    need(euro_end(uk_period(row["last_date"],"M"),"M")<=day(p["runner_first_seen_utc"][:10])<=cutoff,"BOJ loan chronology")
    need(digest(p["source_json_sha256"]),"BOJ loan source hash")
    return {"status":"UNPUBLISHED_SHADOW","upstream_blob":upstream_blob,"source_series_id":source,"source_json_sha256":p["source_json_sha256"],"first_release_PIT_certified":False}

def update_jp_loan_row(site,upstream,key,cutoff,upstream_blob):
    source,_=CONTRACTS[key]
    need(site["engine_series_id"]==upstream["id"]==key[1] and site["source_series_id"]==key[1] and site["label"]=="Tasso nuovi prestiti" and site["frequency"]=="monthly" and site["unit"]=="Percent per annum" and site["source_url"]==ENGINE_URL,"BOJ loan site contract")
    a,b=uk_series(site,"M"),uk_series(upstream,"M")
    need(site["observation_count"]==len(a),"BOJ loan count")
    need(euro_end(max(a),"M")<=cutoff and euro_end(max(b),"M")<=cutoff,"BOJ loan future period")
    receipt=jp_loan_receipt(upstream,source,cutoff,upstream_blob)
    lo,hi=max(min(a),min(b)),min(max(a),max(b))
    aa={d:v for d,v in a.items() if lo<=d<=hi};bb={d:v for d,v in b.items() if lo<=d<=hi}
    need(len(aa)>=20 and aa==bb,"BOJ loan overlap mismatch")
    tail=[(d,v) for d,v in b.items() if d>max(a)]
    if not tail:return copy.deepcopy(site),len(aa),0
    need(site.get("staging_update_receipt",{}).get("source_json_sha256")!=receipt["source_json_sha256"],"BOJ loan append without new receipt")
    out=copy.deepcopy(site)
    out["dates"] += [uk_format(d,site["last_date"],"M") for d,_ in tail]
    out["values"] += [v for _,v in tail]
    out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
    receipt["overlap_exact"]=len(aa);out["staging_update_receipt"]=receipt
    need(uk_series(out,"M")==a|dict(tail),"BOJ loan append scope")
    return out,len(aa),len(tail)

def source_receipt(row, source, kind, cutoff, upstream_blob):
    if kind=="BOJ_IR04":return jp_loan_receipt(row,source,cutoff,upstream_blob)
    if kind=="BOE_IADB":return uk_receipt(row,source,cutoff,upstream_blob)
    if kind in ("ECB","EUROSTAT"):
        return euro_receipt(row,source,kind,cutoff,upstream_blob)
    result = {"status":"UNPUBLISHED_SHADOW", "upstream_blob":upstream_blob}
    if kind=="FRED":
        p=row["current_vintage_provenance"]
        unit, freq, site_freq, label, route=FRED_CONTRACTS[source]
        need(row["unit"]==unit and row["frequency"]==freq, "FRED unit/frequency")
        need(p["status"]=="FRED_PUBLISHED_CURRENT_REVISED_HISTORY_NOT_PIT" and p["source_series_id"]==source, "FRED source identity")
        need(p["source_url"]=="https://fred.stlouisfed.org/series/"+source and p["source_series_first_release_PIT_certified"] is False, "FRED provenance")
        need(day(p["runner_first_seen_utc"][:10])<=cutoff and p["source_units_verified"].split(",")[0].strip().lower()==unit.lower(), "FRED receipt time/unit")
        keys=("source_csv_sha256","source_metadata_sha256")
        need(all(digest(p[k]) for k in keys),"FRED source hashes")
        result.update(source_series_id=source, **{k:p[k] for k in keys},
                      source_units_verified=unit,source_frequency=site_freq.capitalize(),
                      first_release_PIT_certified=False,model_estimate_not_market_quote=(source=="THREEFYTP10"))
    else:
        p=row["rba_f2_official_history_bridge"]
        need(p["series_id"]==source and p["csv_url"]=="https://www.rba.gov.au/statistics/tables/csv/f2-data.csv" and p["xlsx_url"]=="https://www.rba.gov.au/statistics/tables/xls/f02d.xlsx", "RBA identity")
        need(p["observation_date"]==row["last_date"] and day(p["observation_date"])<=day(p["publication_date"])<=cutoff,"RBA receipt chronology")
        need(p["no_interpolation"] is True and p["first_release_PIT_certified"] is False and p["current_market_quote"] is False,"RBA flags")
        need(digest(p["csv_sha256"]) and digest(p["xlsx_sha256"]),"RBA hashes")
        result.update(source_csv_sha256=p["csv_sha256"], source_xlsx_sha256=p["xlsx_sha256"],
                      source_series_id=source,publication_date=p["publication_date"],first_release_PIT_certified=False)
    return result

def update_row(site, upstream, key, cutoff, upstream_blob):
    source, kind=CONTRACTS[key]
    if kind=="BOJ_IR04":return update_jp_loan_row(site,upstream,key,cutoff,upstream_blob)
    if kind=="BOE_IADB":return update_uk_row(site,upstream,key,cutoff,upstream_blob)
    if kind in ("ECB","EUROSTAT"):
        return update_euro_row(site,upstream,key,cutoff,upstream_blob)
    need(site["engine_series_id"]==upstream["id"]==key[1] and site["frequency"]==(FRED_CONTRACTS[source][2] if kind=="FRED" else "daily"), "row identity/frequency")
    if kind=="RBA":
        need(site["unit"]=="% p.a." and site["source_series_id"]==source and site["source_url"]=="https://www.rba.gov.au/statistics/tables/csv/f2-data.csv", "site RBA contract")
    else:
        unit, freq, site_freq, label, route=FRED_CONTRACTS[source]
        url=("https://fred.stlouisfed.org/series/"+source if route=="direct" else "https://github.com/robybizkit77-blip/global-macro-fx-quant/blob/main/live_data/sections/MACRO_SERIES.json")
        need(site["unit"] in ((unit,"") if source=="THREEFYTP10" else (unit,)) and site["label"]==label and site["source_url"]==url,"site FRED identity/unit")
        if route=="direct":
            need(site.get("fred_series_id")==source,"site FRED series id")
    a,b=series(site),series(upstream)
    need(site["observation_count"]==len(a),"site count")
    need(max(a)<=cutoff.isoformat() and max(b)<=cutoff.isoformat(),"future observation")
    receipt=source_receipt(upstream,source,kind,cutoff,upstream_blob)
    lo,hi=max(min(a),min(b)),min(max(a),max(b))
    aa={d:v for d,v in a.items() if lo<=d<=hi}
    bb={d:v for d,v in b.items() if lo<=d<=hi}
    need(len(aa)>=20 and aa==bb,"overlap mismatch, gaps, or insufficient overlap")
    tail=[(d,v) for d,v in b.items() if d>max(a)]
    if not tail:
        return copy.deepcopy(site),len(aa),0
    previous=site.get("staging_update_receipt",{})
    need(not previous or previous.get("source_csv_sha256")!=receipt["source_csv_sha256"],"append without new source receipt")
    out=copy.deepcopy(site)
    out["dates"] += [d for d,_ in tail]
    out["values"] += [v for _,v in tail]
    out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
    receipt["overlap_exact"]=len(aa)
    out["staging_update_receipt"]=receipt
    need(series(out)==a|dict(tail),"append scope")
    return out,len(aa),len(tail)

SHARED_RATES = {
    ("USD", "breakeven"): "US_T10YIE_history_T10YIE",
    ("USD", "real"): "US_DFII10_history_DFII10",
    ("USD", "term_premium"): "US_THREEFYTP10_history_THREEFYTP10",
    ("AUD", "real"): "AU_FCMYGBAGID_history_FCMYGBAGID",
}
SHARED_REGISTRY = re.compile(rb"const verifiedSharedSeries=(\[.*?\]);",re.S)

def align_shared_rates(data):
    """Update reviewed dependent histories, retaining each view window and metadata."""
    rows=[]
    for (c,k),ident in SHARED_RATES.items():
        matches=[s for s in data["macro"][c] if s.get("engine_series_id")==ident]
        need(len(matches)==1,"shared macro identity")
        src=matches[0]
        view=data["rates"][c][k]
        a,b=series(view),series(src)
        need(all(view.get(x)==src.get(x) for x in ("unit","source_url","source_series_id")),"shared source contract")
        n=len(a)
        need({d:v for d,v in b.items() if min(a)<=d<=max(a)}==a,"shared history not exact window")
        tail=[(d,v) for d,v in b.items() if d>max(a)]
        if "observation_count" in view:
            need(view["observation_count"]==n,"shared count mismatch")
        if tail:
            view.update(dates=view["dates"]+[d for d,_ in tail],values=view["values"]+[v for _,v in tail],last_date=tail[-1][0],last_value=tail[-1][1])
            if "observation_count" in view:
                view["observation_count"]=len(view["dates"])
        rows.append({"currency":c,"view":k,"added":len(tail),"last_date":view["last_date"]})
    return rows

def verify_shared_registry(raw,data):
    matches=list(SHARED_REGISTRY.finditer(raw))
    need(len(matches)==1,"shared registry marker")
    registry=json.loads(matches[0].group(1))
    need(len(registry)==46,"shared registry count")
    for r in registry:
        c,k,sec=r["c"],r["k"],r["section"]
        hits=[x for x in data["macro"][c] if x["label"]==r["label"] and all(x.get(key)==v for key,v in r["macro_identity"].items())]
        other=data[sec][c][k]
        need(len(hits)==1 and other and all(other.get(key)==v for key,v in r["view_identity"].items()),"shared registry identity "+c+" "+k)
        src=hits[0]
        month=src["frequency"]=="monthly"
        def keys(row):
            return [x[:7] if month else x for x in row["dates"]]
        a,b=keys(src),keys(other)
        av,bv=dict(zip(a,src["values"])),dict(zip(b,other["values"]))
        common=av.keys() & bv.keys()
        need(len(a)==len(av)==len(src["values"]) and len(b)==len(bv)==len(other["values"]) and common and all(av[x]==bv[x] for x in common) and a[-1]==b[-1],"shared registry data "+c+" "+k)
    return len(registry)

def assemble(raw, upstream_raw, expected_blob, cutoff, approved_sha=CANONICAL):
    need(approved_sha in {CANONICAL,REVIEWED_SHADOW,REVIEWED_CROSS_SECTION,REVIEWED_FRED_EXTENSION,REVIEWED_EUROZONE,REVIEWED_UK,REVIEWED_CHF_MACRO} and sha(raw)==approved_sha,"unreviewed frontend")
    need(blob(upstream_raw)==expected_blob,"upstream Git blob mismatch")
    old=snapshot(raw)
    up=json.loads(upstream_raw)
    need(set(old["macro"])==set(up)==CURRENCIES,"G8 inventory")
    need(sum(map(len,old["macro"].values()))==1240,"site series inventory")
    out=copy.deepcopy(old)
    rows=[]
    for key in CONTRACTS:
        c,i=key
        positions=[j for j,s in enumerate(old["macro"][c]) if s.get("engine_series_id")==i]
        candidates=[s for s in up[c] if s["id"]==i]
        need(len(positions)==len(candidates)==1,"ambiguous source identity")
        j=positions[0]
        before=old["macro"][c][j]
        after,overlap,added=update_row(before,candidates[0],key,cutoff,expected_blob)
        out["macro"][c][j]=after
        need({k:v for k,v in before.items() if k not in ALLOWED}=={k:v for k,v in after.items() if k not in ALLOWED},"unapproved metadata change")
        rows.append({"currency":c,"id":i,"overlap":overlap,"added":added,"last_date":after["last_date"]})
    before_count=sum(len(s["dates"]) for a in old["macro"].values() for s in a)
    after_count=sum(len(s["dates"]) for a in out["macro"].values() for s in a)
    need(after_count-before_count==sum(r["added"] for r in rows),"observation conservation")
    shared_rows=align_shared_rates(out)
    shared_liquidity=align_euro_liquidity(out)
    shared_uk=align_uk_liquidity(out)
    shared_count=verify_shared_registry(raw,out)
    if out==old:
        candidate=raw
    else:
        m=PAT.search(raw)
        payload=json.dumps(out,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=raw[:m.start(1)]+payload+raw[m.end(1):]
        need(PAT.sub(b"",raw)==PAT.sub(b"",candidate) and snapshot(candidate)==out,"HTML roundtrip")
    return candidate,{"status":"UNPUBLISHED_SHADOW","publication":False,"baseline_sha256":sha(raw),"candidate_sha256":sha(candidate),"upstream_blob":expected_blob,"observations_before":before_count,"observations_after":after_count,"rows":rows,"shared_rates":shared_rows,"shared_liquidity":shared_liquidity,"shared_uk":shared_uk,"shared_registry_passed":shared_count}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site",type=Path,required=True)
    p.add_argument("--upstream",type=Path,required=True)
    p.add_argument("--upstream-blob",required=True)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--approved-sha",default=CANONICAL)
    p.add_argument("--as-of",type=day,required=True)
    a=p.parse_args()
    need(a.as_of<=date.today(),"future cutoff")
    need(a.candidate.resolve() not in {a.site.resolve(),a.upstream.resolve()} and not a.candidate.exists(),"candidate must be new")
    need(not any((x/".git").exists() for x in a.candidate.resolve().parents),"candidate must stay outside Git working trees")
    raw,receipt=assemble(a.site.read_bytes(),a.upstream.read_bytes(),a.upstream_blob,a.as_of,a.approved_sha)
    with a.candidate.open("xb") as f:
        f.write(raw)
    print(json.dumps(receipt,sort_keys=True))
if __name__=="__main__":
    main()
