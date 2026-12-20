"""Official FSO IMPI successor chain and atomic append-only replay for six existing rows."""
import base64,copy,datetime as dt,hashlib,io,re,urllib.request,urllib.parse
from decimal import Decimal as D
from openpyxl import load_workbook
from validation.visual28_fso_source_review_v1 import AssetPage
from validation.visual28_chf_seco_construction_v1 import shift,qdate,date_q
KEY="chf_impi_v1"
SOURCES={"level":("36929507","su-q-05.06.03.01.02","Index values,","T2"),
         "yoy":("36929506","su-q-05.06.03.01.04","Rates of change compared with the same quarter of the previous year,","T4")}
SPECS={20:(1,False,"Prezzi immobili residenziali · IMPI"),84:(1,True,"Prezzi immobili residenziali · IMPI YoY"),
       85:(7,False,"Prezzi case unifamiliari · IMPI"),86:(7,True,"Prezzi case unifamiliari · IMPI YoY"),
       87:(13,False,"Prezzi appartamenti in proprietà · IMPI"),88:(13,True,"Prezzi appartamenti in proprietà · IMPI YoY")}
EPS=D(".000001")
def sha(b):return hashlib.sha256(b).hexdigest()
def get(url):
    host=urllib.parse.urlparse(url).hostname
    assert host in ("statistik.admin.ch","dam-api.bfs.admin.ch")
    for attempt in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; FXQuantResearch source validation)","Accept":"*/*"}),timeout=15) as r:
                assert urllib.parse.urlparse(r.url).hostname==host
                b=r.read(1_000_001)
            assert 0<len(b)<=1_000_000
            return b
        except Exception:
            if attempt:raise
def discover(kind,fetch,start=None):
    anchor,num,title,sheet=SOURCES[kind];page="https://statistik.admin.ch/en/asset/"+(start or anchor);seen=set();chain=[]
    for _ in range(24):
        assert re.fullmatch(r"https://statistik\.admin\.ch/en/asset/\d+",page) and page not in seen
        seen.add(page);raw=fetch(page);p=AssetPage();p.feed(raw.decode("utf-8-sig"))
        body=" ".join(" ".join(p.words).split())
        assert all(x in body for x in ("Swiss Residential Property Price Index, IMPI",title,num,"Periodicity Quarterly","Federal Statistical Office","Total index and sub-indices (Base: Q4 2019 = 100)"))
        chain.append({"page":page,"sha256":sha(raw)})
        nexts={urllib.parse.urljoin(page,u) for u,label in p.links if label.startswith(title) and re.fullmatch(r"https://statistik\.admin\.ch/en/asset/\d+",urllib.parse.urljoin(page,u)) and urllib.parse.urljoin(page,u)!=page}
        if nexts:
            assert len(nexts)==1,"ambiguous FSO successor"
            page=next(iter(nexts));continue
        assert "newer version" not in body.lower(),"unresolved successor"
        url="https://dam-api.bfs.admin.ch/hub/api/dam/assets/"+page.rsplit("/",1)[1]+"/master"
        assert any(urllib.parse.urljoin(page,u)==url and label.startswith("XLSX") for u,label in p.links)
        return url,chain
    raise ValueError("successor limit")
def parse(raw,kind):
    sheet=SOURCES[kind][3]
    w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
    try:
        rows=list(w[sheet].iter_rows(max_col=14,values_only=True))
        assert "Schweizerischer Wohnimmobilienpreisindex, IMPI" in str(rows[7][0])
        assert ("Indexwerte" if kind=="level" else "Veränderungsraten gegenüber dem gleichen Quartal im Vorjahr") in str(rows[6][0])
        assert "Q4 2019 = 100" in str(rows[10][0])
        cols=(1,7,13)
        assert tuple(rows[9][i] for i in cols)==("Wohneigentum","Einfamilienhäuser","Eigentumswohnungen")
        assert tuple(str(rows[10][i]).strip() for i in cols)==("Total","EFH","EGW")
        z={i:{} for i in cols}
        for row in rows[11:]:
            m=re.fullmatch(r"Q([1-4]) (\d{4})",str(row[0]).strip())
            if not m:continue
            q=m[2]+"-Q"+m[1]
            for i in cols:
                v=D(str(row[i]));assert v.is_finite() and (kind!="level" or v>0) and q not in z[i]
                z[i][q]=v
        for a in z.values():
            periods=sorted(a);assert periods and periods[0]==("2017-Q1" if kind=="level" else "2018-Q1")
            assert all(shift(x,1)==y for x,y in zip(periods,periods[1:]))
            if kind=="level":assert a["2019-Q4"]==100
        return z
    finally:w.close()
def history(r):
    h={date_q(k):D(str(v)) for k,v in zip(r["dates"],r["values"])}
    assert len(h)==len(r["dates"])==len(r["values"])==r["observation_count"] and all(v.is_finite() for v in h.values())
    return h
def identity(r,i):
    col,yoy,label=SPECS[i];sid=f"IMPI/T2/column{col+1}"+(":YoY" if yoy else "")
    assert r["label"]==label and r["frequency"]=="quarterly" and r["unit"]==("% YoY" if yoy else "Indice Q4 2019=100")
    assert r["current_vintage_provenance"]["source_series_id"]==sid and not r.get("engine_series_id")
    if i==20:assert r.get("source_series_id") is None and r["latest_only"] is True
    else:assert r["source_series_id"]==sid and r["context_only"] is True
def acquire(current,cutoff,force=False):
    try:
        last=min(max(history(current["macro"]["CHF"][i])) for i in SPECS)
        end=qdate(shift(last,2));earliest=end.replace(day=20)
        if not force and cutoff<earliest:return {"status":"NOT_DUE","cutoff":cutoff.isoformat(),"next_poll":earliest.isoformat()}
        evidence={};chains={}
        def capture(url):
            if url not in evidence:
                b=get(url);evidence[url]={"sha256":sha(b),"b64":base64.b64encode(b).decode()}
            return base64.b64decode(evidence[url]["b64"])
        for kind in SOURCES:
            url,chain=discover(kind,capture);parse(capture(url),kind);chains[kind]={"url":url,"chain":chain}
        return {"status":"VERIFIED_SOURCE","cutoff":cutoff.isoformat(),"chains":chains,"evidence":evidence}
    except Exception as e:return {"status":"SOURCE_UNAVAILABLE","cutoff":cutoff.isoformat(),"error":str(e)[:250]}
def promote(data,current,receipt,linked):
    ev=receipt.get(KEY) or {}
    if ev.get("status")!="VERIFIED_SOURCE":return [],{"verified":0,"added":0,"state":ev.get("status","ABSENT"),"next_poll":ev.get("next_poll"),"error":ev.get("error")}
    try:
        def replay(url):
            p=ev["evidence"][url];b=base64.b64decode(p["b64"],validate=True)
            assert 0<len(b)<=1_000_000 and sha(b)==p["sha256"]
            return b
        parsed={}
        for kind in SOURCES:
            url,chain=discover(kind,replay);assert ev["chains"][kind]=={"url":url,"chain":chain}
            parsed[kind]=parse(replay(url),kind)
        cutoff=dt.date.fromisoformat(ev["cutoff"]);updates={};reports=[]
        for i,(col,yoy,label) in SPECS.items():
            r=current["macro"]["CHF"][i];identity(r,i)
            assert data["macro"]["CHF"][i]==r and ("CHF",i) not in linked
            a=history(r);levels=parsed["level"][col];pub=parsed["yoy"][col]
            annual={q:(v/levels[shift(q,-4)]-1)*100 for q,v in levels.items() if shift(q,-4) in levels}
            assert set(pub)==set(annual) and all(abs(pub[q]-annual[q])<=D(".051") for q in annual),"official YoY rounding crosscheck"
            source=annual if yoy else levels;v={q:x for q,x in source.items() if qdate(shift(q,1))<=cutoff+dt.timedelta(days=1)}
            assert set(a)<=set(v) and all(abs(a[q]-v[q])<=EPS for q in a),"unreviewed revision or missing history"
            tail=sorted(q for q in v if q>max(a));assert all(shift(x,1)==y for x,y in zip([max(a)]+tail,tail))
            reports.append({"site_index":i,"label":label,"overlap":len(a),"latest":max(v),"added":len(tail)})
            if tail:
                out=copy.deepcopy(r);out["dates"] += [qdate(q).isoformat() for q in tail];out["values"] += [float(v[q]) for q in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                assert all(history(out)[q]==a[q] for q in a)
                out["staging_update_receipt"]={"status":"FSO_IMPI_APPEND_ONLY","source_url":ev["chains"]["level"]["url"],"source_sha256":ev["evidence"][ev["chains"]["level"]["url"]]["sha256"],"yoy_crosscheck_url":ev["chains"]["yoy"]["url"],"observed_as_of":ev["cutoff"],"source_series_id":r["current_vintage_provenance"]["source_series_id"],"first_release_PIT_certified":False,"added":len(tail),"overlap":len(a)}
                updates[i]=(out,len(tail),label)
        rows=[]
        for i,(out,n,label) in updates.items():
            data["macro"]["CHF"][i]=out;rows.append({"currency":"CHF","site_index":i,"label":label,"state":"APPENDED","reason":"FSO_IMPI_APPEND_ONLY","added":n,"revised":0})
        return rows,{"verified":len(reports),"added":sum(x["added"] for x in rows),"rows":reports}
    except Exception as e:return [],{"verified":0,"added":0,"state":"BLOCKED_REVIEW","error":str(e)[:250]}
