"""Four reviewed liquidity contracts; verify independent official sources before shadow append."""
import copy,csv,io,json,hashlib,urllib.request,urllib.parse,urllib.error,time,threading
from datetime import datetime
from decimal import Decimal
from validation.visual28_guarded_append_v1 import (PAT,ENGINE_URL,need,sha,snapshot,uk_series,uk_end,verify_shared_registry)

SPECS={
 ("CHF","CH_SNB_SIGHT_DEPOSITS_DOMESTIC_BANKS_history_value"):("GB","SNB — sight deposits","M","CHF millions","liquidity"),
 ("CHF","CH_SNB_TOTAL_ASSETS_history_value"):("T0","SNB — totale attivi","M","CHF millions",None),
 ("AUD","AU_EXCHANGE_SETTLEMENT_BALANCES_history_value"):("ARBALESBW","Exchange Settlement balances","W","AUD millions","liquidity"),
 ("AUD","AU_RBA_TOTAL_ASSETS_history_value"):("ARBAATAW","RBA — totale attivi","W","AUD millions",None)}
RBA_URL="https://www.rba.gov.au/statistics/tables/csv/a1-data.csv"
# Retry only temporary failures at the Swiss federal statistics endpoints.
# At most two extra requests per hostname/process, so an outage cannot
# multiply the acquisition duration. No retries on source/identity failures.
_FSO_RETRY_HOSTS={"dam-api.bfs.admin.ch","disseminate.stats.swiss","www.bfs.admin.ch","www.pxweb.bfs.admin.ch","statistik.admin.ch"}
_fso_retry_budget={}
_fso_retry_lock=threading.Lock()
def get(url):
    host=urllib.parse.urlparse(url).hostname
    req=urllib.request.Request(url,headers={"User-Agent":"FX Quant Research validation/1.0","Accept":"*/*"})
    retried=False
    while True:
        try:
            with urllib.request.urlopen(req,timeout=35) as f:
                raw=f.read(20_000_001)
                need(f.status==200 and urllib.parse.urlparse(f.url).hostname==host and len(raw)<=20_000_000,"official response")
            return raw,sha(raw)
        except (TimeoutError,urllib.error.URLError) as exc:
            temporary=(exc.code in (502,503,504) if isinstance(exc,urllib.error.HTTPError)
                       else isinstance(getattr(exc,"reason",exc),TimeoutError))
            if not (temporary and host in _FSO_RETRY_HOSTS and not retried):
                raise
            with _fso_retry_lock:
                if _fso_retry_budget.get(host,0)>=2:
                    raise
                _fso_retry_budget[host]=_fso_retry_budget.get(host,0)+1
            retried=True
            time.sleep(2)


def compare(a,b,minimum=20):
    lo,hi=max(min(a),min(b)),min(max(a),max(b))
    aa={d:v for d,v in a.items() if lo<=d<=hi};bb={d:v for d,v in b.items() if lo<=d<=hi}
    need(len(aa)>=minimum and aa==bb,"history overlap mismatch")
    return len(aa)

def compare_direct(engine,official,precision):
    # Decimal comparison at declared source resolution, never use rounded values in stored history.
    quantum=Decimal(precision)
    def q(v):return Decimal(str(v)).quantize(quantum)
    need(set(engine)<=set(official),"official source missing engine observations")
    need(all(q(v)==q(official[d]) for d,v in engine.items()),"official numeric reconciliation")
    return len(engine)

def snb(code,cutoff):
    base="https://data.snb.ch/api/cube/snbbipo/data/"
    query=urllib.parse.urlencode({"dimSel":"D0("+code+")","fromDate":"2019-10","toDate":cutoff.strftime("%Y-%m")})
    url=base+"json/en?"+query
    raw,h=get(url);data=json.loads(raw)
    ts=data["timeseries"];need(len(ts)==1,"SNB series count")
    r=ts[0];meta=r["metadata"];key=r.get("key",meta.get("key"))
    need(key=="EPB@SNB.snbbipo{"+code+"}" and meta.get("frequency")=="P1M" and meta.get("unit")=="In CHF millions" and meta.get("scale")== "","SNB metadata")
    csvurl=base+"csv/en?"+query
    b,bh=get(csvurl);table=list(csv.reader(io.StringIO(b.decode("utf-8-sig")),delimiter=";"))
    heads=[i for i,r in enumerate(table) if "Date" in r and "Value" in r and "D0" in r]
    need(len(heads)==1,"SNB CSV header")
    i=heads[0];header=table[i];out={}
    for row in table[i+1:]:
        if not row or not any(row):continue
        r=dict(zip(header,row));need(r["D0"]==code,"SNB dimension")
        d=r["Date"][:7];v=r["Value"]
        if not v or v in ("-","NA"):continue
        need(d not in out,"SNB duplicate month")
        out[d]=Decimal(v);need(out[d].is_finite(),"SNB finite")
    return out,{"source":csvurl,"metadata_url":url,"source_csv_sha256":bh,"metadata_sha256":h,"source_series_id":key,"source_unit":"CHF millions","source_frequency":"M","decimal_resolution":"0.000001"}

def rba():
    raw,h=get(RBA_URL);table=list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    heads=[i for i,r in enumerate(table) if r and r[0].strip().lower()=="series id"]
    need(len(heads)==1,"RBA series ID row")
    i=heads[0];header=[x.strip() for x in table[i]];meta={r[0].strip().lower():r for r in table[:i] if r}
    out={}
    for code,title in [("ARBALESBW","exchange settlement balances"),("ARBAATAW","total assets")]:
        need(header.count(code)==1,"RBA ID")
        j=header.index(code)
        need(meta["frequency"][j].strip().lower()=="weekly" and meta["units"][j].strip().lower()=="$ million","RBA unit/frequency")
        need(title in meta["title"][j].strip().lower(),"RBA series title")
        values={}
        for row in table[i+1:]:
            if not row or len(row)<=j or not row[0].strip() or not row[j].strip():continue
            val=row[j].strip()
            if val in ("-","NA","N/A"):continue
            d=datetime.strptime(row[0].strip(),"%d-%b-%Y").date().isoformat()
            need(d not in values,"RBA duplicate date")
            values[d]=Decimal(val);need(values[d].is_finite(),"RBA finite")
        out[code]=(values,{"source":RBA_URL,"source_csv_sha256":h,"source_series_id":code,"source_unit":"AUD millions","source_frequency":"W","decimal_resolution":"1"})
    return out

def append(row,tail,kind,receipt=None):
    out=copy.deepcopy(row);before=uk_series(row,kind)
    if not tail:return out
    dates=[]
    for d,v in tail:
        need(d>max(before),"non-tail insertion")
        if kind=="M":
            last=row["last_date"];need(len(last) in (7,10) and (len(last)==7 or last.endswith("-01")),"monthly anchor")
            dates.append(d if len(last)==7 else d+"-01")
        else:dates.append(d)
    out["dates"]+=dates;out["values"] += [v for _,v in tail]
    out.update(last_date=out["dates"][-1],last_value=out["values"][-1])
    if "observation_count" in out:out["observation_count"]=len(out["dates"])
    if receipt is not None:out["staging_update_receipt"]=receipt
    need(uk_series(out,kind)==before|dict(tail),"append scope")
    return out

def extend(raw,candidate,up,cutoff,upstream_blob):
    data=snapshot(candidate);original=copy.deepcopy(data);reports=[]
    for currency in ("CHF","AUD"):
        stage=copy.deepcopy(data);batch=[]
        try:
            official_rba=rba() if currency=="AUD" else None
            for (c,ident),(code,label,kind,unit,viewkey) in SPECS.items():
                if c!=currency:continue
                positions=[i for i,r in enumerate(stage["macro"][c]) if r.get("engine_series_id")==ident]
                matches=[r for r in up[c] if r.get("id")==ident]
                need(len(positions)==len(matches)==1,"liquidity identity")
                i=positions[0];s=stage["macro"][c][i];r=matches[0]
                need(s.get("label")==r.get("label")==label and s.get("unit")==r.get("unit")==unit and s.get("frequency")==("monthly" if kind=="M" else "weekly") and r.get("frequency")==kind,"liquidity site metadata")
                need(s.get("source_url")== (ENGINE_URL if c=="CHF" else RBA_URL),"liquidity site source")
                p=r["current_vintage_provenance"]
                expected_id="EPB@SNB.snbbipo{"+code+"}" if c=="CHF" else code
                need(p.get("source_series_id")==expected_id and p.get("source_series_first_release_PIT_certified") is False,"upstream provenance")
                need(p.get("status")==("SNB_CURRENT_REVISED_HISTORY_NOT_PIT" if c=="CHF" else "RBA_CURRENT_REVISED_HISTORY_NOT_PIT"),"source vintage")
                if c=="CHF":
                    need(urllib.parse.urlparse(p["source_url"]).hostname=="data.snb.ch" and p["source_metadata"]=={"key":expected_id,"frequency":"P1M","scale":"","unit":"In CHF millions"},"SNB upstream metadata")
                    values,receipt=snb(code,cutoff)
                else:
                    need(p.get("source_url")==RBA_URL and p.get("source_unit")=="$ million" and s.get("source_series_id")==code and p.get("stock_level_not_break_adjusted_growth") is True,"RBA upstream metadata")
                    values,receipt=official_rba[code]
                a,b=uk_series(s,kind),uk_series(r,kind)
                need(s.get("observation_count")==len(a),"site count")
                need(uk_end(max(a),kind)<=cutoff and uk_end(max(b),kind)<=cutoff,"future observation")
                overlap=compare(a,b)
                direct=compare_direct(b,values,receipt["decimal_resolution"])
                # For RBA, verify the entire existing official local window too.
                if c=="AUD":compare_direct(a,values,"1")
                tail=sorted((d,v) for d,v in b.items() if d>max(a))
                receipt.update(status="UNPUBLISHED_SHADOW",upstream_blob=upstream_blob,first_release_PIT_certified=False,overlap_exact=overlap,official_overlap=direct)
                after=append(s,tail,kind,receipt)
                stage["macro"][c][i]=after
                if viewkey:
                    view=stage["liq"][c][viewkey]
                    need(view.get("label")==label and view.get("unit")==unit and view.get("source_url")==s.get("source_url"),"shared liquidity metadata")
                    va=uk_series(view,kind)
                    need({d:v for d,v in a.items() if min(va)<=d<=max(va)}==va and max(va)==max(a),"shared liquidity history")
                    stage["liq"][c][viewkey]=append(view,tail,kind)
                batch.append(dict(receipt,currency=c,id=ident,added=len(tail),last_date=after["last_date"],shared_view=viewkey))
            need(verify_shared_registry(raw,stage)==46,"shared registry")
            data=stage;reports.extend(batch)
        except Exception as e:
            reports.append({"currency":currency,"status":"BLOCKED_BATCH","reason":str(e)[:400],"added":0})
    count=lambda d:sum(len(s["dates"]) for rows in d["macro"].values() for s in rows)
    need(count(data)-count(original)==sum(r["added"] for r in reports),"liquidity conservation")
    if data==original:return candidate,reports
    m=PAT.search(candidate)
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
    out=candidate[:m.start(1)]+payload+candidate[m.end(1):]
    need(PAT.sub(b"",out)==PAT.sub(b"",raw) and snapshot(out)==data,"HTML integrity")
    return out,reports
