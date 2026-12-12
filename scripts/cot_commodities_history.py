"""CFTC Managed Money Futures Only - isolated research archive. No other datasets modified."""
import argparse, csv, datetime as dt, json, statistics, urllib.parse, urllib.request, pathlib, os
from collections import defaultdict

MARKETS = {"088691":"gold","084691":"silver","085692":"copper","067651":"wti","023651":"natural_gas","002602":"corn","001602":"wheat_chicago","005602":"soybeans","083731":"coffee_arabica","073732":"cocoa"}
API = "https://publicreporting.cftc.gov/resource/72hh-3qpy.json"
START = "2021-12-07"
ROOT = pathlib.Path("research_data/cot_commodities")
FIELDS = ["report_date","contract_code","market","market_name","long","short","net","open_interest","delta_long","delta_short","delta_net","net_oi","publication_date","source"]
SOURCE_FIELDS = ["report_date_as_yyyy_mm_dd","cftc_contract_market_code","market_and_exchange_names","m_money_positions_long_all","m_money_positions_short_all","open_interest_all"]

def fetch(target):
    params = {"$select":",".join(SOURCE_FIELDS),"$where":f"cftc_contract_market_code in ({','.join(repr(x) for x in MARKETS)}) AND report_date_as_yyyy_mm_dd >= '{START}T00:00:00' AND report_date_as_yyyy_mm_dd <= '{target}T23:59:59'","$order":"report_date_as_yyyy_mm_dd ASC,cftc_contract_market_code ASC","$limit":"10000"}
    url = API+"?"+urllib.parse.urlencode(params)
    req = urllib.request.Request(url,headers={"User-Agent":"FXQuantResearch/1.0","Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=90) as response:
        raw = json.load(response)
    if not isinstance(raw,list) or not raw or len(raw)>=10000:
        raise ValueError("Unexpected/possibly truncated CFTC response")
    return raw

def normalize(raw,target):
    seen=set()
    by=defaultdict(list)
    for x in raw:
        code=x["cftc_contract_market_code"]
        date=x["report_date_as_yyyy_mm_dd"][:10]
        d=dt.date.fromisoformat(date)
        if code not in MARKETS or not START<=date<=target or (code,date) in seen:
            raise ValueError(f"Unexpected or duplicate row {code} {date}")
        seen.add((code,date))
        l,s,oi=(int(x[k]) for k in SOURCE_FIELDS[3:])
        if min(l,s)<0 or oi<=0 or max(l,s)>oi:
            raise ValueError(f"Invalid positions {code} {date}")
        by[code].append(dict(report_date=date,contract_code=code,market=MARKETS[code],market_name=x["market_and_exchange_names"],long=l,short=s,net=l-s,open_interest=oi,net_oi=round((l-s)/oi,8),publication_date="2026-12-11" if date=="2026-12-08" else "",source=API))
    if set(by)!=set(MARKETS): raise ValueError("Missing contracts")
    dates=None
    for code,rows in by.items():
        rows.sort(key=lambda x:x["report_date"])
        seq=[x["report_date"] for x in rows]
        if len(rows)<250 or seq[-1]!=target or seq[0]>"2021-12-14": raise ValueError(f"Incomplete history {code}: {len(rows)}, {seq[0]} - {seq[-1]}")
        if dates is not None and dates!=seq: raise ValueError(f"Different reporting dates for {code}")
        dates=seq
        for a,b in zip(rows,rows[1:]):
            gap=(dt.date.fromisoformat(b["report_date"])-dt.date.fromisoformat(a["report_date"])).days
            if gap>10: raise ValueError(f"Calendar gap {code} {a['report_date']} {b['report_date']}")
        for i,row in enumerate(rows):
            for col in ("long","short","net"):
                row["delta_"+col]=row[col]-rows[i-1][col] if i else ""
    return by

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--target",default=None,help="Explicit report date for reproducible checks; otherwise discover the latest published observation")
    args=p.parse_args()
    upper=args.target or dt.datetime.now(dt.timezone.utc).date().isoformat()
    dt.date.fromisoformat(upper)
    raw=fetch(upper)
    target=args.target or max(x["report_date_as_yyyy_mm_dd"][:10] for x in raw)
    by=normalize(raw,target)
    rows=sorted((r for series in by.values() for r in series),key=lambda x:(x["report_date"],x["contract_code"]))
    dest=ROOT/"managed_money_futures_only.csv"
    # Fail closed on revisions, deletions or changes to previously recorded raw positions.
    if dest.exists():
        old=list(csv.DictReader(dest.open()))
        new={(r["contract_code"],r["report_date"]):r for r in rows}
        old_keys={(r["contract_code"],r["report_date"]) for r in old}
        if len(old_keys)!=len(old): raise ValueError("Duplicate archived keys")
        last_old=max(r["report_date"] for r in old)
        if any(r["report_date"]<=last_old and (r["contract_code"],r["report_date"]) not in old_keys for r in rows):
            raise ValueError("Historical insertion requires reconciliation")
        for r in old:
            k=(r["contract_code"],r["report_date"])
            if k not in new or any(str(new[k][f])!=r[f] for f in ("long","short","net","open_interest")):
                raise ValueError(f"Historical discrepancy: {k}")
            new[k]["publication_date"]=r["publication_date"]
        if target==last_old:
            print(f"No new CFTC report: {target}; {len(rows)} archived rows reconciled, no write.")
            return
    metrics={}
    for code,series in by.items():
        n=series[-1]["net"]; hist=[x["net"] for x in series[-105:-1]]
        if len(hist)!=104 or statistics.stdev(hist)==0: raise ValueError(f"Invalid baseline {code}")
        metrics[MARKETS[code]]={"observations":len(series),"first":series[0]["report_date"],"last":series[-1]["report_date"],"net":n,"delta_net":series[-1]["delta_net"],"percentile_104w":100*sum(v<=n for v in hist)/104,"zscore_104w":(n-statistics.mean(hist))/statistics.stdev(hist)}
    ROOT.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix(".tmp")
    with tmp.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
    os.replace(tmp,dest)
    audit={"dataset":"72hh-3qpy","source":API,"category":"Managed Money","scope":"Disaggregated Futures Only","observations":len(rows),"markets":metrics,"release_date_note":"Actual publication dates are retained only when explicitly verified; unknown dates are blank. Do not treat report dates as availability dates in backtests.","validation":"unique keys, common date grid, no gaps >10 days, nonnegative positions, OI bounds, latest date and append-only raw positions"}
    (ROOT/"audit.json").write_text(json.dumps(audit,indent=2)+"\n")
    print(json.dumps(audit,indent=2))

if __name__=="__main__":
    main()
