"""Official daily RBA and SNB yields; append macro and registered rate views atomically."""
import base64,copy,csv,io,json
from datetime import date,datetime
from decimal import Decimal
from urllib.parse import urlencode
from validation.visual28_continuity_v1 import need,sha,links,same
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[{\"c\":\"AUD\",\"i\":19,\"label\":\"Fcmygbag10D\",\"code\":\"FCMYGBAG10D\",\"engine\":\"AU_FCMYGBAG10D_history_FCMYGBAG10D\",\"unit\":\"% p.a.\",\"n\":1998,\"linked\":true,\"meta\":{\"title\":\"Australian Government 10 year bond\",\"description\":\"Yields on Australian government bonds, interpolated, 10 years maturity\",\"frequency\":\"Daily\",\"type\":\"Original\",\"units\":\"Per cent per annum\",\"source\":\"RBA\",\"publication date\":\"11-Dec-2026\"}},{\"c\":\"AUD\",\"i\":20,\"label\":\"Rendimento governativo 2Y Australia\",\"code\":\"FCMYGBAG2D\",\"engine\":\"AU_FCMYGBAG2D_history_FCMYGBAG2D\",\"unit\":\"% p.a.\",\"n\":1998,\"linked\":true,\"meta\":{\"title\":\"Australian Government 2 year bond\",\"description\":\"Yields on Australian government bonds, interpolated, 2 years maturity\",\"frequency\":\"Daily\",\"type\":\"Original\",\"units\":\"Per cent per annum\",\"source\":\"RBA\",\"publication date\":\"11-Dec-2026\"}},{\"c\":\"CHF\",\"i\":14,\"label\":\"Confed Spot 10Y\",\"code\":\"rendeiduebd:CHF:10J\",\"engine\":\"CH_CONFED_SPOT_10Y_history_value_pct\",\"unit\":\"%\",\"n\":7869,\"linked\":true,\"meta\":{\"key\":\"EPB@SNB.rendeiduebd{CHF,10J}\",\"frequency\":\"P1D_L\",\"scale\":\"\",\"unit\":\"In percent\"}},{\"c\":\"CHF\",\"i\":15,\"label\":\"Confed Spot 20Y\",\"code\":\"rendeiduebd:CHF:20J\",\"engine\":\"CH_CONFED_SPOT_20Y_history_CH_CONFED_SPOT_20Y\",\"unit\":\"%\",\"n\":7869,\"linked\":false,\"meta\":{\"key\":\"EPB@SNB.rendeiduebd{CHF,20J}\",\"frequency\":\"P1D_L\",\"scale\":\"\",\"unit\":\"In percent\"}},{\"c\":\"CHF\",\"i\":16,\"label\":\"Confed Spot 2Y\",\"code\":\"rendeiduebd:CHF:2J\",\"engine\":\"CH_CONFED_SPOT_2Y_history_value_pct\",\"unit\":\"%\",\"n\":7869,\"linked\":true,\"meta\":{\"key\":\"EPB@SNB.rendeiduebd{CHF,2J}\",\"frequency\":\"P1D_L\",\"scale\":\"\",\"unit\":\"In percent\"}},{\"c\":\"CHF\",\"i\":17,\"label\":\"Confed Spot 30Y\",\"code\":\"rendeiduebd:CHF:30J\",\"engine\":\"CH_CONFED_SPOT_30Y_history_value_pct\",\"unit\":\"%\",\"n\":7248,\"linked\":false,\"meta\":{\"key\":\"EPB@SNB.rendeiduebd{CHF,30J}\",\"frequency\":\"P1D_L\",\"scale\":\"\",\"unit\":\"In percent\"}},{\"c\":\"CHF\",\"i\":18,\"label\":\"Confed Spot 5Y\",\"code\":\"rendeiduebd:CHF:5J\",\"engine\":\"CH_CONFED_SPOT_5Y_history_value_pct\",\"unit\":\"%\",\"n\":7869,\"linked\":false,\"meta\":{\"key\":\"EPB@SNB.rendeiduebd{CHF,5J}\",\"frequency\":\"P1D_L\",\"scale\":\"\",\"unit\":\"In percent\"}}]")
LIMIT=4_000_000
def pack(url):
    b,h=get(url);need(0<len(b)<=LIMIT and sha(b)==h,"source bytes")
    return {"url":url,"sha":h,"b64":base64.b64encode(b).decode()}
def unpack(e,url):
    need(e["url"]==url,"source URL")
    b=base64.b64decode(e["b64"],validate=True)
    need(0<len(b)<=LIMIT and sha(b)==e["sha"],"source digest")
    return b
def hist(s):
    ds=s["dates"];vs=s["values"]
    need(ds and ds==sorted(set(ds)) and len(ds)==len(vs) and s["last_date"]==ds[-1] and s["last_value"]==vs[-1],"history inventory")
    need(s.get("observation_count",len(ds))==len(ds),"history count")
    need(all(date.fromisoformat(d).isoformat()==d and type(v) in (float,int) and Decimal(str(v)).is_finite() for d,v in zip(ds,vs)),"history values")
    return dict(zip(ds,map(lambda v:Decimal(str(v)),vs)))
def urls(s,p,cutoff):
    if p["c"]=="AUD":return ["https://www.rba.gov.au/statistics/tables/csv/f2-data.csv"]
    tenor=p["code"].split(":")[-1]
    root="https://data.snb.ch/api/cube/rendeiduebd/data/"
    q=urlencode({"dimSel":"D0(CHF),D1("+tenor+")","fromDate":min(hist(s)),"toDate":cutoff.isoformat()})
    return [root+"csv/en?"+q,root+"json/en?"+q]
# US Treasury publishes the same nominal constant-maturity series as H.15.
# This narrowly scoped fallback is independent of the FRED CSV route.
def treasury_url(year):
    return ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
            f"daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv")

def treasury_years(cutoff, data):
    # Cover the full displayed view and all intervening calendar years,
    # including a year boundary. Never shorten an existing history.
    start=min(date.fromisoformat(data["rates"]["USD"][k]["dates"][0]).year for k in ("history2","history10"))
    need(0<=cutoff.year-start<=5,"Treasury window")
    return range(start,cutoff.year+1)

def treasury_acquire(data,cutoff):
    try:
        urls=[treasury_url(y) for y in treasury_years(cutoff,data)]
        return {"status":"ACQUIRED","urls":urls,"sources":{u:pack(u) for u in urls}}
    except Exception as e:
        return {"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}

def treasury_parse(u,cache,cutoff,tenor):
    vals={}
    for url in u:
        year=int(url.split("/daily-treasury-rates.csv/")[1].split("/")[0])
        b=unpack(cache[url],url)
        tab=csv.DictReader(io.StringIO(b.decode("utf-8-sig")))
        key=f"{tenor} Yr"
        need(tab.fieldnames and tab.fieldnames.count("Date")==1 and tab.fieldnames.count(key)==1
             and len(tab.fieldnames)==len(set(tab.fieldnames)),"Treasury CMT header")
        seen=set()
        for row in tab:
            dt=datetime.strptime(row["Date"],"%m/%d/%Y").date()
            need(dt.year==year and dt<=cutoff and dt not in seen,"Treasury period")
            seen.add(dt)
            value=row[key].strip()
            if value in ("","N/A","NA","--"):continue
            q=Decimal(value)
            need(q.is_finite(),"Treasury yield")
            vals[dt.isoformat()]=q
    need(vals,"Treasury complete CSV")
    return vals

def promote_treasury(data,current,ev,cutoff,linked,regs):
    # Stage both nominal 2Y/10Y and their registered views first.
    # An error in either leg must not publish the other.
    try:
        need(ev.get("status")=="ACQUIRED","Treasury source unavailable")
        u=[treasury_url(y) for y in treasury_years(cutoff,current)]
        need(ev["urls"]==u,"Treasury annual source identity")
        pending=[]; reports=[]
        for t in (2,10):
            code=f"DGS{t}"; ident=f"US_{code}_history_{code}";key=f"history{t}"
            hits=[(i,x) for i,x in enumerate(current["macro"]["USD"]) if x.get("engine_series_id")==ident]
            need(len(hits)==1,"Treasury macro identity")
            i,s=hits[0]; old=current["rates"]["USD"][key]
            refs=[r for r in regs if r["c"]=="USD" and r["section"]=="rates" and r["k"]==key
                  and same(s,r["macro_identity"]) and same(old,r["view_identity"])]
            need((s["label"],s["unit"],s["frequency"],s["source_url"],s.get("fred_series_id"))==
                 (f"Treasury {t}Y","Percent","daily",f"https://fred.stlouisfed.org/series/{code}",code)
                 and ("USD",i) in linked and len(refs)==1,"Treasury registered identity")
            need(data["macro"]["USD"][i]==s and data["rates"]["USD"][key]==old,
                 "Treasury candidate already changed by another source")
            a=hist(s);v=hist(old); official=treasury_parse(u,ev["sources"],cutoff,t)
            # Compare the entire covered slice both ways; historical macro
            # observations outside annual files remain byte-for-byte unchanged.
            need(min(a)<=min(official)<=max(a) and min(official)<=min(v) and max(v)==max(a),
                 "Treasury history coverage")
            expected={k:q for k,q in a.items() if min(official)<=k<=max(a)}
            need(len(expected)>=60 and expected=={k:q for k,q in official.items() if k<=max(a)},
                 "Treasury official overlap")
            need(all(a.get(k)==q for k,q in v.items()),"Treasury view overlap")
            tail=sorted((k,q) for k,q in official.items() if k>max(a))
            missing=sorted((k,q) for k,q in a.items() if min(v)<=k<=max(v) and k not in v)
            need(all(official.get(k)==q for k,q in missing),"Treasury view gap evidence")
            # Preserve existing macro and view observations; only add
            # source-verified new dates and exact older view omissions.
            if tail:
                out=append(s,tail)
                merged=dict(sorted((v|dict(missing)|dict(tail)).items()))
                view=copy.deepcopy(old)
                view.update(dates=list(merged),values=[float(q) for q in merged.values()],
                            last_date=max(merged),last_value=float(merged[max(merged)]))
                if "observation_count" in old:view["observation_count"]=len(merged)
                need(hist(view)==merged and all(merged[k]==q for k,q in v.items()),"Treasury view conservation")
                out["staging_update_receipt"]={"status":"US_TREASURY_CMT_VERIFIED","source_series_id":code,
                    "source_urls":u,"source_sha256":[ev["sources"][x]["sha"] for x in u],
                    "overlap":len(expected),"view_gaps_restored":[k for k,q in missing],
                    "as_of":cutoff.isoformat(),"added":len(tail),"first_release_PIT_certified":False}
                pending.append((i,key,out,view,{"currency":"USD","site_index":i,"label":s["label"],
                                  "state":"APPENDED","reason":"US_TREASURY_CMT_VERIFIED","added":len(tail)}))
            reports.append({"c":"USD","i":i,"tenor":t,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD",
                "added":len(tail),"overlap":len(expected),"view_gaps":len(missing),"last_source_date":max(official)})
        need(len(pending) in (0,2),"Treasury paired promotion")
        if pending:need(pending[0][2]["last_date"]==pending[1][2]["last_date"],"Treasury common date")
        for i,k,out,view,r in pending:data["macro"]["USD"][i]=out;data["rates"]["USD"][k]=view
        return [x[4] for x in pending],reports
    except Exception as e:
        return [],[{"c":"USD","status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0}]

# The SNB publishes the same 10-year spot rate daily in a rolling workbook
# even while the full maturity cube is released on a slower schedule.
SNB10_DAILY="https://www.snb.ch/public/rates/interestRates.xlsx"
SNB10_PAGE="https://www.snb.ch/en/srv/current_interest_exchange_rates"
def snb10_acquire():
    try:return {"status":"ACQUIRED","source":pack(SNB10_DAILY)}
    except Exception as e:return {"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}

def snb10_parse(ev,cutoff):
    from openpyxl import load_workbook
    need(ev["status"]=="ACQUIRED","SNB daily workbook unavailable")
    raw=unpack(ev["source"],SNB10_DAILY)
    w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
    try:
        need(w.sheetnames==["Interest_Rates"],"SNB workbook sheet")
        tab=list(w.active.values)
        need(200<=len(tab)<=400 and tab[8][0]=="R10" and "Yield on bonds of the Swiss Confederation" in tab[8][1]
            and tab[9][8]=="R10" and list(tab[9]).count("R10")==1 and isinstance(tab[0][8],datetime),"SNB workbook definition")
        pub=tab[0][8].date();need(pub<=cutoff,"SNB workbook future edition")
        v={};prev=None
        for row in tab[10:]:
            dt,q=row[0],row[8]
            if q is None or q=="":continue
            need(isinstance(dt,datetime) and type(q) in (float,int),"SNB workbook observation")
            dt=dt.date();d=dt.isoformat();q=Decimal(str(q))
            need(dt<=pub and (prev is None or dt<prev) and d not in v and q.is_finite(),"SNB workbook ordered dated rates")
            prev=dt;v[d]=q
        need(len(v)>=200 and max(v)==pub.isoformat(),"SNB workbook recent inventory")
        return v
    finally:w.close()

def snb10_union(a,cube,ev,cutoff):
    # Compare every cube observation in the old history. Do not silently
    # truncate canonical dates just because the next monthly cube lags.
    through=min(max(a),max(cube))
    need({k:q for k,q in a.items() if k<=through}=={k:q for k,q in cube.items() if min(a)<=k<=through},"SNB cube exact historical overlap")
    book=snb10_parse(ev,cutoff)
    overlap={k:q for k,q in cube.items() if min(book)<=k<=max(cube)}
    need(len(overlap)>=60 and all(book.get(k)==q for k,q in overlap.items()),"SNB workbook/cube overlap")
    oldslice={k:q for k,q in a.items() if min(book)<=k<=max(a)}
    need(len(oldslice)>=60 and all(book.get(k)==q for k,q in oldslice.items()),"SNB workbook/canonical overlap")
    need(all(k in book for k in a if k>max(cube)),"SNB workbook covers retained daily tail")
    # 24 Dec 2025 is absent in the official curve cube but present in the
    # daily workbook. Do not backfill that old gap into the canonical archive.
    extras=[k for k in book if min(a)<=k<=max(a) and k not in a]
    need(all(k=="2025-12-24" and book[k]==Decimal("0.348") and k not in cube for k in extras),"unreviewed historical workbook-only date")
    need(max(book)>=max(cube),"SNB daily workbook lag")
    return cube|{k:q for k,q in book.items() if k>max(cube)},len(oldslice),extras

def acquire(data,cutoff):
    out={};cache={}
    for p in SPECS:
        try:
            u=urls(data["macro"][p["c"]][p["i"]],p,cutoff)
            for x in u:
                if x not in cache:cache[x]=pack(x)
            out[p["c"]+str(p["i"])]={"status":"ACQUIRED","urls":u}
        except Exception as e:out[p["c"]+str(p["i"])]={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":out,"sources":cache,"treasury":treasury_acquire(data,cutoff),"snb10_daily":snb10_acquire()}
def parse(p,u,cache,cutoff):
    b=unpack(cache[u[0]],u[0]);v={}
    def add(d,x):
        if x.strip().lower() in ("","-","na","n/a",".",".."):return
        q=Decimal(x);need(d not in v and q.is_finite() and date.fromisoformat(d)<=cutoff,"source observation")
        v[d]=q
    if p["c"]=="AUD":
        table=list(csv.reader(io.StringIO(b.decode("utf-8-sig"))))
        heads=[i for i,r in enumerate(table) if r and r[0].strip().lower()=="series id"];need(len(heads)==1,"RBA header")
        h=heads[0];ids=[x.strip() for x in table[h]];need(ids.count(p["code"])==1,"RBA code");j=ids.index(p["code"])
        m={r[0].strip().lower():r[j].strip() for r in table[:h] if r and len(r)>j}
        need(all(m.get(k)==x for k,x in p["meta"].items() if k!="publication date"),"RBA metadata")
        need(datetime.strptime(m["publication date"],"%d-%b-%Y").date()<=cutoff,"RBA release")
        for r in table[h+1:]:
            if r and len(r)>j and r[0].strip() and r[j].strip().lower() not in ("","-","na","n/a",".",".."):
                add(datetime.strptime(r[0].strip(),"%d-%b-%Y").date().isoformat(),r[j].strip())
    else:
        meta=json.loads(unpack(cache[u[1]],u[1]))["timeseries"]
        need(len(meta)==1 and meta[0]["metadata"]==p["meta"],"SNB exact metadata")
        t=p["code"].split(":")[-1];table=list(csv.reader(io.StringIO(b.decode("utf-8-sig")),delimiter=";"))
        heads=[i for i,r in enumerate(table) if {"Date","Value","D0","D1"}<=set(r)];need(len(heads)==1,"SNB header");h=heads[0]
        for r in table[h+1:]:
            if not r or not any(r):continue
            z=dict(zip(table[h],r));need((z["D0"],z["D1"])==("CHF",t),"SNB dimension")
            add(date.fromisoformat(z["Date"]).isoformat(),z["Value"])
    return v
def append(s,tail):
    out=copy.deepcopy(s);a=hist(s)
    out["dates"] += [k for k,q in tail];out["values"] += [float(q) for k,q in tail]
    out.update(last_date=out["dates"][-1],last_value=out["values"][-1])
    if "observation_count" in s:out["observation_count"]=len(out["dates"])
    need(hist(out)==a|dict(tail),"append roundtrip")
    return out
def promote(data,current,receipt,linked,regs):
    ev=receipt.get("daily_yields_residual_v1") or {}
    if not ev:return [],{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"]);rows=[];reports=[]
    for p in SPECS:
        c,i=p["c"],p["i"]
        try:
            s=current["macro"][c][i]
            need(data["macro"][c][i]==s and (s["label"],s["unit"],s["frequency"],s["source_series_id"],s.get("engine_series_id"))==(p["label"],p["unit"],"daily",p["code"],p["engine"]),"canonical identity")
            need(((c,i) in linked)==p["linked"],"shared scope")
            r=ev["rows"][c+str(i)];u=urls(s,p,cutoff);need(r["status"]=="ACQUIRED" and r["urls"]==u,"source route")
            a=hist(s);v=parse(p,u,ev["sources"],cutoff)
            daily=None
            if c=="CHF" and i==14 and ev.get("snb10_daily",{}).get("status")=="ACQUIRED":
                v,overlap,gaps=snb10_union(a,v,ev["snb10_daily"],cutoff)
                daily={"source_url":SNB10_DAILY,"source_sha256":ev["snb10_daily"]["source"]["sha"],"overlap":overlap,"historical_workbook_only_dates":gaps}
            else:
                need(len(a)>=p["n"] and a=={k:q for k,q in v.items() if min(a)<=k<=max(a)},"full exact overlap")
            need(len(a)>=p["n"],"canonical minimum history")
            tail=sorted((k,q) for k,q in v.items() if k>max(a))
            refs=[x for x in regs if x["c"]==c and x["label"]==s["label"] and same(s,x["macro_identity"])]
            need(len(refs)==int(p["linked"]),"registered view count")
            views=[]
            for ref in refs:
                sec,k=ref["section"],ref["k"];old=current[sec][c][k]
                need(sec=="rates" and same(old,ref["view_identity"]) and data[sec][c][k]==old,"view identity")
                oldh=hist(old);need(max(oldh)==max(a) and oldh=={k:q for k,q in a.items() if min(oldh)<=k<=max(oldh)},"shared full overlap")
                views.append((sec,k,append(old,tail)))
            if tail:
                out=append(s,tail);out["staging_update_receipt"]={"status":"DAILY_YIELDS_RESIDUAL_VERIFIED","source_sha256":ev["sources"][u[0]]["sha"],"source_url":u[0],"as_of":cutoff.isoformat(),"added":len(tail),"first_release_PIT_certified":False}
                if daily:
                    out["staging_update_receipt"].update(status="SNB_DAILY_10Y_VERIFIED",daily_workbook=daily)
                data["macro"][c][i]=out
                for sec,k,view in views:data[sec][c][k]=view
                if daily:
                    r10=data["rates"]["CHF"]; end,quote=tail[-1]
                    previous=sorted((k,q) for k,q in v.items() if k<end)[-1]
                    r10["separate_recent_10Y"]={"date":end,"value":float(quote),"unit":"%","source_url":SNB10_DAILY,"source":"SNB official daily 10-year Confederation spot rate","curve_eligible":False,"note":"Dato autonomo; la curva richiede scadenze della stessa seduta."}
                    r10["latest_standalone_observations"]=[z for z in r10.get("latest_standalone_observations",[]) if z["tenor"]!="10Y"]+[{"tenor":"10Y","date":end,"value":float(quote),"unit":"%","source":"Swiss National Bank · Current interest rates and exchange rates","source_url":SNB10_DAILY,"status":"OFFICIAL_STANDALONE_NOT_CURVE","previous":{"date":previous[0],"value":float(previous[1])}}]
                rows.append({"currency":c,"site_index":i,"label":p["label"],"state":"APPENDED","reason":"DAILY_YIELDS_RESIDUAL_VERIFIED","added":len(tail)})
            reports.append({"c":c,"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"last_source_date":max(v)})
        except Exception as e:reports.append({"c":c,"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    if "treasury" in ev:
        us_rows,us_report=promote_treasury(data,current,ev["treasury"],cutoff,linked,regs)
        rows.extend(us_rows);reports.extend(us_report)
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
