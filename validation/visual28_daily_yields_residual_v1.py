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
def acquire(data,cutoff):
    out={};cache={}
    for p in SPECS:
        try:
            u=urls(data["macro"][p["c"]][p["i"]],p,cutoff)
            for x in u:
                if x not in cache:cache[x]=pack(x)
            out[p["c"]+str(p["i"])]={"status":"ACQUIRED","urls":u}
        except Exception as e:out[p["c"]+str(p["i"])]={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":out,"sources":cache}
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
            need(len(a)>=p["n"] and a=={k:q for k,q in v.items() if min(a)<=k<=max(a)},"full exact overlap")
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
                data["macro"][c][i]=out
                for sec,k,view in views:data[sec][c][k]=view
                rows.append({"currency":c,"site_index":i,"label":p["label"],"state":"APPENDED","reason":"DAILY_YIELDS_RESIDUAL_VERIFIED","added":len(tail)})
            reports.append({"c":c,"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"last_source_date":max(v)})
        except Exception as e:reports.append({"c":c,"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
