"""SECO construction context. Preserve existing identities and vintages."""
import base64,copy,csv,datetime as dt,hashlib,io,json,re,urllib.request,urllib.parse
from decimal import Decimal as D
SECO="https://scheduler.swissdatas.ch/scheduled/ch-seco-gdp.csv"
META="https://scheduler.swissdatas.ch/scheduled/ch-seco-gdp.json"
KEY="chf_seco_construction_v1"
SPECS={"inv_constr":"Investimenti reali in costruzioni QoQ","constr":"Valore aggiunto reale · Costruzioni QoQ"}
TOL=D(".000001")
def sha(b):return hashlib.sha256(b).hexdigest()
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"FXQuantResearch-SECO-context"}),timeout=30) as r:
        assert urllib.parse.urlparse(r.url).hostname=="scheduler.swissdatas.ch"
        b=r.read(8_000_001)
    assert 0<len(b)<=8_000_000
    return b
def shift(q,n):
    x=int(q[:4])*4+int(q[-1])-1+n
    return f"{x//4:04}-Q{x%4+1}"
def qdate(q):return dt.date(int(q[:4]),(int(q[-1])-1)*3+1,1)
def date_q(s):
    d=dt.date.fromisoformat(s[:10])
    assert d.day==1 and d.month in (1,4,7,10)
    return f"{d.year:04}-Q{(d.month-1)//3+1}"
def lookup(data,key):
    hits=[(i,r) for i,r in enumerate(data["macro"]["CHF"]) if r["label"]==SPECS[key]]
    assert len(hits)==1
    i,r=hits[0]
    assert (r["source_series_id"],r["frequency"],r["unit"],r["context_only"])==(key+"/real/csa:QoQ","quarterly","% QoQ SA",True)
    return i,r
def history(r):
    a={date_q(d):D(str(v)) for d,v in zip(r["dates"],r["values"])}
    assert len(a)==r["observation_count"]==len(r["dates"]) and all(v.is_finite() for v in a.values())
    return a
def parse(raw,meta):
    m=json.loads(meta);l=m["labels"]
    assert l["type"]["real"]["en"]=="Real"
    assert l["seas_adj"]["csa"]["en"]=="Seasonally and calendar adjusted"
    assert "Investment in construction" in l["structure"]["inv_constr"]["en"] and "Construction" in l["structure"]["constr"]["en"]
    f=io.StringIO(raw.decode("utf-8-sig"));d=csv.Sniffer().sniff(f.read(4096),delimiters=",;\t");f.seek(0)
    reader=csv.DictReader(f,dialect=d);assert set(reader.fieldnames)=={"structure","type","seas_adj","date","value"}
    s={k:{} for k in SPECS}
    for r in reader:
        key=r["structure"]
        if key not in s or r["type"]!="real" or r["seas_adj"]!="csa":continue
        if not r["value"]:continue
        q=date_q(r["date"]);v=D(r["value"])
        assert q not in s[key] and v.is_finite() and v>0
        s[key][q]=v
    for z in s.values():
        periods=sorted(z)
        assert len(periods)>=2 and all(shift(a,1)==b for a,b in zip(periods,periods[1:])),"source gaps"
    return {k:{q:(v/z[shift(q,-1)]-1)*100 for q,v in z.items() if shift(q,-1) in z} for k,z in s.items()}
def acquire(current,cutoff,force=False):
    """Only poll around next quarterly-release window; current vintage hash retained."""
    try:
        # Earliest polling: last week of second month after next quarter ends.
        last=min(max(history(lookup(current,k)[1])) for k in SPECS)
        next_start=qdate(shift(last,1));x=next_start.year*12+next_start.month-1+4
        earliest=dt.date(x//12,x%12+1,22)
        if not force and cutoff<earliest:
            return {"status":"NOT_DUE","cutoff":cutoff.isoformat(),"next_poll":earliest.isoformat()}
        raw=get(SECO);meta=get(META)
        parse(raw,meta)
        return {"status":"VERIFIED_SOURCE","cutoff":cutoff.isoformat(),"csv_sha256":sha(raw),"meta_sha256":sha(meta),
                "csv_b64":base64.b64encode(raw).decode(),"meta_b64":base64.b64encode(meta).decode()}
    except Exception as e:return {"status":"SOURCE_UNAVAILABLE","cutoff":cutoff.isoformat(),"error":str(e)[:160]}
def promote(d,current,receipt,linked):
    ev=receipt.get(KEY)
    if not ev:return [],{"verified":0,"added":0,"rows":[]}
    if ev["status"]!="VERIFIED_SOURCE":return [],{"verified":0,"added":0,"rows":[],"state":ev["status"],"next_poll":ev.get("next_poll"),"error":ev.get("error")}
    rows=[];reports=[]
    try:
        raw=base64.b64decode(ev["csv_b64"],validate=True);meta=base64.b64decode(ev["meta_b64"],validate=True)
        assert len(raw)<=8_000_000 and len(meta)<=100_000 and sha(raw)==ev["csv_sha256"] and sha(meta)==ev["meta_sha256"]
        z=parse(raw,meta);cutoff=dt.date.fromisoformat(ev["cutoff"])
    except Exception as e:return [],{"verified":0,"added":0,"rows":[],"state":"BLOCKED_SOURCE","error":str(e)[:160]}
    for key in SPECS:
        try:
            i,r=lookup(current,key)
            assert ("CHF",i) not in linked and d["macro"]["CHF"][i]==r
            a=history(r)
            new={q:v for q,v in z[key].items() if qdate(shift(q,1))<=cutoff+dt.timedelta(days=1)}
            assert set(a)<=set(new),"missing history"
            revised=[q for q in a if abs(a[q]-new[q])>TOL]
            if revised:
                reports.append({"label":r["label"],"state":"BLOCKED_REVISION","revised":revised,"added":0})
                continue
            tail=sorted(q for q in new if q>max(a))
            assert all(shift(x,1)==y for x,y in zip([max(a)]+tail,tail)),"gap"
            if tail:
                out=copy.deepcopy(r)
                out["dates"] += [qdate(q).isoformat() for q in tail]
                out["values"] += [float(new[q]) for q in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                out["staging_update_receipt"]={"status":"SECO_CONSTRUCTION_APPEND_ONLY","source_url":SECO,"source_csv_sha256":ev["csv_sha256"],"source_metadata_sha256":ev["meta_sha256"],"source_series_id":r["source_series_id"],"first_release_PIT_certified":False,"context_only":True,"overlap_exact":len(a),"added":len(tail)}
                assert all(history(out)[q]==a[q] for q in a)
                d["macro"]["CHF"][i]=out
                rows.append({"currency":"CHF","site_index":i,"label":r["label"],"state":"APPENDED","reason":"SECO_CONSTRUCTION_APPEND_ONLY","added":len(tail),"revised":0})
            reports.append({"label":r["label"],"state":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(new)})
        except Exception as e:reports.append({"label":SPECS[key],"state":"BLOCKED_REVIEW","added":0,"error":str(e)[:160]})
    return rows,{"verified":sum(r["state"].startswith("VERIFIED") for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
