"""MHLW e-Stat table 3, independently checked against the JILPT rolling window."""
import copy, hashlib, re, urllib.request, calendar
from html.parser import HTMLParser
URL="https://www.jil.go.jp/english/estatis/eshuyo/e0208.html"

class Tables(HTMLParser):
    def __init__(self):super().__init__();self.tables=[];self.t=None;self.row=None;self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=="table":self.t=[]
        elif tag=="tr" and self.t is not None:self.row=[]
        elif tag in ("td","th") and self.row is not None:self.cell=[]
    def handle_data(self,t):
        if self.cell is not None:self.cell.append(t)
    def handle_endtag(self,tag):
        if tag in ("td","th") and self.cell is not None:self.row.append(" ".join("".join(self.cell).split()));self.cell=None
        elif tag=="tr" and self.row is not None:self.t.append(self.row);self.row=None
        elif tag=="table" and self.t is not None:self.tables.append(self.t);self.t=None

def check(v,msg):
    if not v: raise ValueError(msg)

def contiguous(keys):
    check(all(re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])",k) for k in keys),"month")
    n=[int(k[:4])*12+int(k[-2:]) for k in keys]
    check(all(b==a+1 for a,b in zip(n,n[1:])),"gap")

def recent(day):
    try:
        with urllib.request.urlopen(URL,timeout=25) as f:
            check(f.geturl()==URL,"redirect")
            raw=f.read()
        p=Tables()
        p.feed(raw.decode("utf-8",errors="replace"))
        t,=[v for v in p.tables if v and v[0][1:2]==["Active job openings-to-applicants ratio"]]
        check(t[1][0]=="Excluding new school graduates and including part-timers" and "MHLW" in t[-1][1],"scope")
        start=t.index([""]+["(S.A.)"]*6)+1
        data={}
        year=""
        for row in t[start:-1]:
            check(len(row)==8 and re.fullmatch(r"\d+\.\d{2}",row[2]),"structure")
            year=row[0] or year
            k=year+"-%02d"%list(calendar.month_abbr).index(row[1])
            check(k not in data and k<day.isoformat()[:7],"period")
            data[k]=float(row[2])
        contiguous(list(data))
        check(len(data)>=14,"window")
        return dict(url=URL,asof=day.isoformat(),sha=hashlib.sha256(raw).hexdigest(),data=data)
    except Exception as e:
        return {"error":str(e)[:160]}


CATALOG="https://www.e-stat.go.jp/stat-search/files?tstat=000001020327&layout=dataset&cycle=1"
BOOK="https://www.e-stat.go.jp/stat-search/file-download?statInfId={}&fileKind=0"
REVIEWED="7d1dd941fdb1cc2cc829f73c309069a1216a1cf53966bba955173a7537130c49"
PREVIOUS="16efd3b194212dacbb73fd055aaa5fd6c485b2ed09fd66c3aa3b5613cdb1cccd"

def acquire(day):
    import base64
    from validation.visual28_liquidity_batch_v1 import get
    try:
        index=get(CATALOG)[0].decode()
        before,sep,_=index.partition(">有効求人倍率（実数、季節調整値）</span>")
        check(sep and "長期時系列表" in before[-520:] and ">3</span>" in before[-260:],"table 3")
        code=re.findall(r'data-value="([0-9]{12})"',before[-1100:])[-1]
        check("stat_infid="+code in before[-1100:],"release link")
        b,h=get(BOOK.format(code))
        check(0<len(b)<3000000,"file size")
        return dict(code=code,sha=h,b64=base64.b64encode(b).decode(),recent=recent(day))
    except Exception as exc:
        return dict(error=str(exc)[:180])

def extract(ev):
    import openpyxl,base64,io,unicodedata
    from datetime import date
    raw=base64.b64decode(ev["b64"],validate=True)
    check(hashlib.sha256(raw).hexdigest()==ev["sha"] and re.fullmatch(r"\d{12}",ev["code"]),"digest")
    book=openpyxl.load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
    a=list(book.worksheets[0].values)
    check(a[0][0]=="有効求人倍率（パートタイムを含む一般）","MHLW population")
    check(a[2][20:32]==("季節調整値",)*12 and a[4][20:32]==("倍",)*12,"SA ratio")
    check([unicodedata.normalize("NFKC",x) for x in a[3][20:32]]==[str(m)+"月" for m in range(1,13)],"month columns")
    recent=ev["recent"]
    check(recent["url"]==URL and re.fullmatch("[a-f0-9]{64}",recent["sha"]),"JIL source")
    limit=date.fromisoformat(recent["asof"]).strftime("%Y-%m")
    z={}
    for row in a[5:]:
        year=str(row[0])
        if not re.fullmatch(r"\d{4}年",year) or year[:4]<"2019":continue
        for m,v in enumerate(row[20:32],1):
            if v is None:continue
            k=year[:4]+"-%02d"%m
            check(k<limit and k not in z and type(v) in (float,int) and 0<v<10,"eligible ratio")
            z[k]=v
    contiguous(list(z))
    window=recent["data"]
    contiguous(list(window))
    check(len(window)>=14 and max(window)==max(z) and all(z[k]==v for k,v in window.items()),"JILPT cross check")
    return z

def promote(d,a,r,linked):
    import json
    try:
        x=a["macro"]["JPY"][30]
        check(d["macro"]["JPY"][30]==x and x["source_url"]==URL and x["label"]=="Rapporto posti di lavoro disponibili / candidati" and x["frequency"]=="monthly" and ("JPY",30) not in linked,"identity")
        z=extract(r)
        keys=list(z)
        n=x["observation_count"]
        check(len(z)>=n>=94 and keys[:n]==x["dates"] and len(x["values"])==n and x["last_value"]==x["values"][-1] and x["last_date"]==keys[n-1],"history")
        delta=[k for k,v in zip(keys,x["values"]) if v!=z[k]]
        if delta:
            old=hashlib.sha256(json.dumps(x["values"],separators=(',',':')).encode()).hexdigest()
            check(old==PREVIOUS and r["sha"]==REVIEWED and r["code"]=="000040533420" and delta==["2024-10","2024-11","2025-01","2025-02","2025-03","2025-04","2025-05"],"unreviewed MHLW revision")
        added=len(z)-n
        rows=[]
        if added or delta:
            y=copy.deepcopy(x)
            y.update(dates=keys,values=list(z.values()),last_date=keys[-1],last_value=z[keys[-1]],observation_count=len(keys))
            event=dict(status="MHLW_VERIFIED",source_url=BOOK.format(r["code"]),source_sha256=r["sha"],jilpt_sha256=r["recent"]["sha"],prior_receipt=x.get("staging_update_receipt"),added=added,revised=len(delta),first_release_PIT_certified=False)
            if delta:
                event["previous_site_history"]={k:copy.deepcopy(x[k]) for k in ("dates","values","observation_count","last_date","last_value")}
            y["staging_update_receipt"]=event
            rows.append(dict(currency="JPY",site_index=30,label=x["label"],state="REVISED" if delta else "APPENDED",reason="MHLW_VERIFIED",added=added,revised=len(delta)))
            d["macro"]["JPY"][30]=y
        return rows,dict(verified=1,added=added,revised=len(delta),rows=[dict(currency="JPY",i=30,status="VERIFIED",added=added,revised=len(delta),overlap=n,latest=keys[-1],sha=r["sha"])])
    except Exception as exc:
        return [],dict(verified=0,added=0,revised=0,rows=[dict(currency="JPY",i=30,status="BLOCKED_REVIEW",added=0,reason=str(exc)[:180])])
