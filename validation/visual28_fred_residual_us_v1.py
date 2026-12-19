"""Guarded US residual FRED series; full overlap and exact publisher metadata."""
import copy,json,re,base64,csv,io
from datetime import date,datetime
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_reviewed_dec18_vintages_v1 import approved,preserve,PINS,ARCHIVE_RUN,archived_row
from validation.visual28_eurostat_full_revision_v1 import fingerprint
from validation.visual28_fred_direct_bulk_v1 import fetch,site_history,period,ending
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[[0,\"PCEC96\",\"Consumi reali\",\"Billions of Chained 2017 Dollars SAAR\",\"monthly\",\"US_PCEC96_history_value\",\"US_PCEC96_history_value\",238,\"Real Personal Consumption Expenditures\",\"U.S. Bureau of Economic Analysis\",\"Billions of Chained 2017 Dollars\",\"Seasonally Adjusted Annual Rate\",\"Monthly\"],[3,\"DSPIC96\",\"Reddito disponibile reale\",\"Billions of Chained 2017 Dollars SAAR\",\"monthly\",\"US_DSPIC96_history_DSPIC96\",null,814,\"Real Disposable Personal Income\",\"U.S. Bureau of Economic Analysis\",\"Billions of Chained 2017 Dollars\",\"Seasonally Adjusted Annual Rate\",\"Monthly\"],[19,\"ICSA\",\"Sussidi disoccupazione iniziali\",\"Persons\",\"weekly\",\"US_ICSA_history_value\",null,3126,\"Initial Claims\",\"U.S. Employment and Training Administration\",\"Number\",\"Seasonally Adjusted\",\"Weekly, Ending Saturday\"],[25,\"DRTSCILM\",\"SLOOS — standard credito imprese\",\"Percent, not seasonally adjusted\",\"quarterly\",\"US_SLOOS_CI_LARGE_MIDDLE_history_value\",null,147,\"Net Percentage of Domestic Banks Tightening Standards for Commercial and Industrial Loans to Large and Middle-Market Firms\",\"Board of Governors of the Federal Reserve System (US)\",\"Percent\",\"Not Seasonally Adjusted\",\"Quarterly\"],[39,\"UNRATE\",\"Disoccupazione\",\"%\",\"monthly\",\"US_UNRATE_history_value\",\"UNRATE\",946,\"Unemployment Rate\",\"U.S. Bureau of Labor Statistics\",\"Percent\",\"Seasonally Adjusted\",\"Monthly\"]]")
SPECS += json.loads("[[66,\"RRPONTSYD\",\"Fed · Overnight Reverse Repo\",\"Billions of U.S. Dollars\",\"daily\",null,\"RRPONTSYD\",3387,\"Overnight Reverse Repurchase Agreements: Treasury Securities Sold by the Federal Reserve in the Temporary Open Market Operations\",\"Federal Reserve Bank of New York\",\"Billions of US Dollars\",\"Not Seasonally Adjusted\",\"Daily\"],[74,\"DRTSCIS\",\"SLOOS — standard credito piccole imprese\",\"Net percent, NSA\",\"quarterly\",null,\"DRTSCIS\",147,\"Net Percentage of Domestic Banks Tightening Standards for Commercial and Industrial Loans to Small Firms\",\"Board of Governors of the Federal Reserve System (US)\",\"Percent\",\"Not Seasonally Adjusted\",\"Quarterly\"],[75,\"DRTSCLCC\",\"SLOOS — standard carte di credito\",\"Net percent, NSA\",\"quarterly\",null,\"DRTSCLCC\",124,\"Net Percentage of Domestic Banks Tightening Standards for Credit Card Loans\",\"Board of Governors of the Federal Reserve System (US)\",\"Percent\",\"Not Seasonally Adjusted\",\"Quarterly\"],[76,\"DRSDCILM\",\"SLOOS — domanda credito grandi e medie imprese\",\"Net percent, NSA\",\"quarterly\",null,\"DRSDCILM\",141,\"Net Percentage of Domestic Banks Reporting Stronger Demand for Commercial and Industrial Loans From Large and Middle-Market Firms\",\"Board of Governors of the Federal Reserve System (US)\",\"Percent\",\"Not Seasonally Adjusted\",\"Quarterly\"],[77,\"DRSDCIS\",\"SLOOS — domanda credito piccole imprese\",\"Net percent, NSA\",\"quarterly\",null,\"DRSDCIS\",141,\"Net Percentage of Domestic Banks Reporting Stronger Demand for Commercial and Industrial Loans From Small Firms\",\"Board of Governors of the Federal Reserve System (US)\",\"Percent\",\"Not Seasonally Adjusted\",\"Quarterly\"]]")
SPECS += json.loads("[[38,\"CFNAI\",\"CFNAI — indicatore anticipatore\",\"\",\"monthly\",\"US_CFNAI_LEAD_INDICATOR_history_CFNAI\",\"US_CFNAI_LEAD_INDICATOR_history_CFNAI\",84,\"Chicago Fed National Activity Index\",\"Federal Reserve Bank of Chicago\",\"Index\",\"Not Seasonally Adjusted\",\"Monthly\"]]")
def cf_history(r):
    z=copy.deepcopy(r)
    need(all(re.fullmatch(r'\d{4}-\d{2}-01T00:00:00Z',k) for k in z['dates']),"CFNAI timestamp convention")
    z['dates']=[k[:10] for k in z['dates']];z['last_date']=z['dates'][-1]
    return site_history(z)
def acquire_one(s):
    i,code,*_=s
    try:
        m,t,h,u=fetch(code)
        url="https://fred.stlouisfed.org/graph/fredgraph.csv?id="+code+"&cosd=1900-01-01"
        raw,digest=get(url)
        v=csv_values(raw,code)
        need(all(v.get(k)==x for k,x in t.items()),"CSV/table mismatch")
        return {"i":i,"status":"ACQUIRED","code":code,"meta":m,"table_sha256":h,"source_url":url,"source_sha256":digest,"csv_b64":base64.b64encode(raw).decode()}
    except Exception as e:return {"i":i,"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
def csv_values(raw,code):
    need(0<len(raw)<2_000_000,"CSV bounds")
    rd=csv.reader(io.StringIO(raw.decode("utf-8-sig")));header=next(rd)
    need(len(header)==2 and header[0].lower() in ("date","observation_date") and header[1]==code,"CSV identity")
    vals={}
    for d,v in rd:
        date.fromisoformat(d)
        if v in ("",".","NA","N/A"):continue
        n=Decimal(v);need(n.is_finite() and d not in vals,"CSV observation")
        vals[d]=n
    return vals
def survey_date(meta,cutoff):
    x=meta["Last Updated"]
    m=re.fullmatch(r"(\d{4}-\d{2}-\d{2}) \d{1,2}:\d{2} [AP]M (?:CST|CDT)",x)
    if m:d=date.fromisoformat(m[1])
    else:
        m=re.fullmatch(r"([A-Z][a-z]{2} \d{1,2}, \d{4}) \d{1,2}:\d{2} [AP]M (?:CST|CDT)",x)
        need(m is not None,"release date")
        d=datetime.strptime(m[1],"%b %d, %Y").date()
    need(d<=cutoff,"future source release");return d
def promote(data,current,receipt,linked,regs):
    p=receipt.get("fred_residual_us_v1") or {}
    if p.get("status")!="ACQUIRED":return [],{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(p["cutoff"]);rows=[];reports=[]
    for spec in SPECS:
        i,code,label,unit,f,engine,source_id,n,title,publisher,live_unit,sa,live_f=spec
        try:
            r=current["macro"]["USD"][i];need(data["macro"]["USD"][i]==r,"competing row")
            need((r["label"],r["unit"],r["frequency"],r.get("engine_series_id"),r.get("source_series_id"),r["source_url"])==(label,unit,f,engine,source_id,("https://github.com/robybizkit77-blip/global-macro-fx-quant/blob/main/live_data/sections/MACRO_SERIES.json" if i==38 else "https://fred.stlouisfed.org/series/"+code)),"canonical identity")
            ev=p["rows"][str(i)];need(ev["status"]=="ACQUIRED" and ev["code"]==code,"source unavailable")
            if "archived_checkpoint_run" in ev:
                pin=PINS["fred_residual_us:19"]
                need(i==19 and ev["archived_checkpoint_run"]==ARCHIVE_RUN and ev["archived_cutoff"]=="2026-12-18" and ev["source_sha256"]==pin["digests"]["source_sha256"] and ev["table_sha256"]==pin["digests"]["table_sha256"],"claims archive provenance")
                need(fingerprint(site_history(r))==pin["old"],"claims archived predecessor")
            m=ev["meta"];need(tuple(m[k] for k in ("Series ID","Title","Source","Units","Seasonal Adjustment","Frequency"))==(code,title,publisher,live_unit,sa,live_f),"metadata contract")
            raw=base64.b64decode(ev["csv_b64"],validate=True)
            need(sha(raw)==ev["source_sha256"] and re.fullmatch(r"[a-f0-9]{64}",ev["table_sha256"]),"receipt digest")
            hist=cf_history if i==38 else site_history
            a=hist(r);b={period(d,f):v for d,v in csv_values(raw,code).items()}
            lo,hi=min(a),max(a); overlap={d:v for d,v in b.items() if lo<=d<=hi}
            need(len(a)>=n and set(a)==set(overlap),"full period coverage")
            delta=[d for d in a if a[d]!=overlap[d]]
            released=survey_date(m,cutoff)
            def available(d):return date.fromisoformat(d)<=released if i in (25,74,75,76,77) else ending(d,f)<=cutoff
            need(available(hi),"future observation")
            if delta:
                need(i==19,"full exact overlap")
                approved("fred_residual_us:19",a,{d:v for d,v in b.items() if available(d)},{"source_sha256":ev["source_sha256"],"table_sha256":ev["table_sha256"]})
            tail=sorted((d,v) for d,v in b.items() if d>hi and available(d))
            ref=[x for x in regs if x["c"]=="USD" and x["label"]==label and all(r.get(k)==v for k,v in x["macro_identity"].items())]
            need(len(ref)==(1 if i==25 else 0) and (("USD",i) in linked)==(i==25),"shared identity")
            def append(old):
                out=copy.deepcopy(old);a0=hist(old)
                need(max(a0)==hi and a0=={d:v for d,v in a.items() if min(a0)<=d<=hi},"shared overlap")
                out["dates"] += [d+"T00:00:00Z" if i==38 else (d[:7] if len(old["last_date"])==7 else d) for d,v in tail]
                out["values"] += [float(v) for d,v in tail]
                out.update(last_date=out["dates"][-1],last_value=out["values"][-1])
                if "observation_count" in old:out["observation_count"]=len(out["dates"])
                need(hist(out)==a0|dict(tail),"append roundtrip")
                return out
            if tail or delta:
                if delta:
                    need(not ref,"independent reviewed claims revision")
                    out=copy.deepcopy(r);out["dates"] += [d for d,v in tail]
                    out["values"]=[float(b[d]) for d in out["dates"]]
                    out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                    need(hist(out)==overlap|dict(tail),"revision roundtrip")
                else:out=append(r)
                out["staging_update_receipt"]={"status":"FRED_RESIDUAL_US_VERIFIED","fred_id":code,"source_sha256":ev["source_sha256"],"table_sha256":ev["table_sha256"],"added":len(tail),"first_release_PIT_certified":False}
                if delta:out["staging_update_receipt"].update(preserve(r),revised=len(delta))
                if "archived_checkpoint_run" in ev:out["staging_update_receipt"].update(archived_checkpoint_run=ev["archived_checkpoint_run"],source_archive_cutoff=ev["archived_cutoff"])
                elif i==19 and r.get("staging_update_receipt",{}).get("previous_site_history"):
                    out["staging_update_receipt"].update({k:copy.deepcopy(v) for k,v in r["staging_update_receipt"].items() if k in ("previous_site_history","prior_staging_update_receipt","reviewed_run")})
                if ref:
                    x=ref[0];view=current[x["section"]]["USD"][x["k"]]
                    need(data[x["section"]]["USD"][x["k"]]==view and all(view.get(k)==v for k,v in x["view_identity"].items()),"shared view identity")
                    # view rows may not store observation_count
                    vv=copy.deepcopy(view);vv.setdefault("observation_count",len(vv["dates"]))
                    vo=append(vv)
                    if "observation_count" not in view:vo.pop("observation_count")
                    data[x["section"]]["USD"][x["k"]]=vo
                data["macro"]["USD"][i]=out
                rows.append({"currency":"USD","site_index":i,"label":label,"state":"REVISED" if delta else "APPENDED","reason":"FRED_RESIDUAL_US_VERIFIED","added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"code":code,"status":"REVISION_VERIFIED" if delta else "APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a)})
        except Exception as e:reports.append({"i":i,"code":code,"status":"BLOCKED_REVIEW","added":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
def acquire(cutoff):
    with ThreadPoolExecutor(max_workers=4) as pool:r=list(pool.map(acquire_one,SPECS))
    return {"status":"ACQUIRED","cutoff":cutoff.isoformat(),"rows":{str(x["i"]):x for x in r}}
def recover_claims(p,current):
    if p["rows"]["19"]["status"]=="ACQUIRED" or fingerprint(site_history(current["macro"]["USD"][19]))!=PINS["fred_residual_us:19"]["old"]:return p
    try:
        p["rows"]["19"]=archived_row("fred_residual_us_v1",19)
        print("PINNED_CLAIMS_ARCHIVE_RECOVERED",ARCHIVE_RUN,flush=True)
    except Exception as e:print("PINNED_CLAIMS_ARCHIVE_UNAVAILABLE",str(e)[:200],flush=True)
    return p

def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    r=json.loads(a.receipt.read_text());p=acquire(date.today())
    from validation.visual28_continuity_v1 import read
    import os
    previous=Path(os.environ["RUNNER_TEMP"])/"visual28-previous-verified"/"visual28.html"
    if previous.is_file():p=recover_claims(p,read(previous.read_bytes()))
    r["fred_residual_us_v1"]=p;a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2))
if __name__=="__main__":main()
