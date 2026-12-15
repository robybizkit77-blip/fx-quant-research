"""Official JILPT rolling 14-month table. Older vintages are frozen, never recertified."""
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

def acquire(day):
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

def promote(d,a,r,linked):
    rows=[]
    try:
        x=a["macro"]["JPY"][30]
        check(d["macro"]["JPY"][30]==x and x["source_url"]==URL and x["label"]=="Rapporto posti di lavoro disponibili / candidati" and x["frequency"]=="monthly" and ("JPY",30) not in linked,"identity")
        check(r.get("url")==URL and re.fullmatch("[a-f0-9]{64}",r["sha"]),r.get("error","source"))
        b=r["data"]
        contiguous(list(b))
        contiguous(x["dates"])
        old=dict(zip(x["dates"],x["values"]))
        check(len(old)==len(x["values"])==x["observation_count"]==len(x["dates"]) and max(old)==x["last_date"] and old[max(old)]==x["last_value"],"history")
        common=old.keys()&b.keys()
        check(len(common)>=12 and max(b)>=max(old) and all(old[k]==b[k] for k in common),"overlap or revision")
        tail=[k for k in b if k>max(old)]
        if tail:
            y=copy.deepcopy(x)
            y["dates"].extend(tail)
            y["values"].extend(b[k] for k in tail)
            y.update(last_date=max(b),last_value=b[max(b)],observation_count=len(y["dates"]))
            y.setdefault("staging_update_receipt",{}).setdefault("jil_events",[]).append({k:r[k] for k in ("asof","url","sha")}|{"added":len(tail),"overlap":len(common)})
            d["macro"]["JPY"][30]=y
            rows.append(dict(currency="JPY",site_index=30,label=x["label"],state="APPENDED",reason="JILPT_ACTIVE_SA",added=len(tail),revised=0))
        report=dict(currency="JPY",i=30,status="ROLLING_WINDOW_ONLY",overlap=len(common),latest=max(b),older_history_certified=False)
    except Exception as e:
        report=dict(currency="JPY",i=30,status="BLOCKED_REVIEW",reason=str(e)[:180])
    return rows,dict(verified=int(report["status"]=="ROLLING_WINDOW_ONLY"),added=sum(x["added"] for x in rows),revised=0,rows=[report])
