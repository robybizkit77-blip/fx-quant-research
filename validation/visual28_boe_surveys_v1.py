"""Exact CCS past-three-month balances and DMP monthly / three-month-average contracts."""
import copy,json,base64,io,re,calendar
from datetime import date,datetime
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urljoin,urlparse
from openpyxl import load_workbook
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
CCS=json.loads("[{\"i\":211,\"sheet\":\"Secured annex \",\"question\":\"How has the availability of secured credit provided to households changed?\",\"n\":78,\"label\":\"CCS · disponibilità mutui famiglie\",\"id\":\"BOE_CCS_SECURED_AVAIL\"},{\"i\":212,\"sheet\":\"Unsecured annex\",\"question\":\"How has the availability of unsecured credit provided to households changed?\",\"n\":78,\"label\":\"CCS · disponibilità credito non garantito famiglie\",\"id\":\"BOE_CCS_UNSECURED_AVAIL\"},{\"i\":213,\"sheet\":\"Secured annex \",\"question\":\"How has demand for secured lending for house purchase from households changed?\",\"n\":78,\"label\":\"CCS · domanda mutui acquisto casa\",\"id\":\"BOE_CCS_SECURED_PURCHASE_DEMAND\"},{\"i\":214,\"sheet\":\"Unsecured annex\",\"question\":\"How has demand for total unsecured lending from households changed?\",\"n\":78,\"label\":\"CCS · domanda credito non garantito famiglie\",\"id\":\"BOE_CCS_UNSECURED_DEMAND\"},{\"i\":215,\"sheet\":\"Corporate annex\",\"question\":\"How has overall demand for lending from small businesses changed?\",\"n\":68,\"label\":\"CCS · domanda credito piccole imprese\",\"id\":\"BOE_CCS_SMALL_DEMAND\"},{\"i\":216,\"sheet\":\"Corporate annex\",\"question\":\"How has demand for lending from medium PNFCs changed?\",\"n\":78,\"label\":\"CCS · domanda credito medie imprese\",\"id\":\"BOE_CCS_MEDIUM_DEMAND\"},{\"i\":217,\"sheet\":\"Corporate annex\",\"question\":\"How has demand for lending from large PNFCs changed?\",\"n\":78,\"label\":\"CCS · domanda credito grandi imprese\",\"id\":\"BOE_CCS_LARGE_DEMAND\"},{\"i\":218,\"sheet\":\"Corporate annex\",\"question\":\"How has the availability of credit provided to small businesses changed?\",\"n\":68,\"label\":\"CCS · disponibilità credito piccole imprese\",\"id\":\"BOE_CCS_SMALL_AVAIL\"},{\"i\":219,\"sheet\":\"Corporate annex\",\"question\":\"How has the availability of credit provided to medium PNFCs changed?\",\"n\":69,\"label\":\"CCS · disponibilità credito medie imprese\",\"id\":\"BOE_CCS_MEDIUM_AVAIL\"},{\"i\":220,\"sheet\":\"Unsecured annex\",\"question\":\"How has the default rate on total unsecured loans to households changed?\",\"n\":78,\"label\":\"CCS · default credito non garantito famiglie\",\"id\":\"BOE_CCS_UNSECURED_DEFAULT\"},{\"i\":221,\"sheet\":\"Secured annex \",\"question\":\"How has the default rate on secured loans to households changed?\",\"n\":78,\"label\":\"CCS · default mutui famiglie\",\"id\":\"BOE_CCS_SECURED_DEFAULT\"}]")
DMP=json.loads("[{\"i\":20,\"sheet\":\"Overall uncertainty\",\"cols\":[4,5],\"mode\":\"sum\",\"n\":82,\"label\":\"DMP — alta incertezza\",\"id\":\"UK_BOE_DMP_LEAD_INDICATORS_history_HighVeryHighUncertainty\",\"engine\":\"UK_BOE_DMP_LEAD_INDICATORS_history_HighVeryHighUncertainty\",\"unit\":\"\"},{\"i\":21,\"sheet\":\"Employment growth\",\"cols\":[12],\"mode\":\"exact\",\"n\":86,\"label\":\"DMP — occupazione attesa\",\"id\":\"UK_BOE_DMP_LEAD_INDICATORS_history_EmploymentExpected\",\"engine\":\"UK_BOE_DMP_LEAD_INDICATORS_history_EmploymentExpected\",\"unit\":\"\"},{\"i\":22,\"sheet\":\"Employment growth\",\"cols\":[1],\"mode\":\"exact\",\"n\":86,\"label\":\"DMP — occupazione realizzata\",\"id\":\"UK_BOE_DMP_LEAD_INDICATORS_history_EmploymentRealised\",\"engine\":\"UK_BOE_DMP_LEAD_INDICATORS_history_EmploymentRealised\",\"unit\":\"\"},{\"i\":23,\"sheet\":\"Price growth\",\"cols\":[12],\"mode\":\"exact\",\"n\":86,\"label\":\"DMP — prezzi attesi\",\"id\":\"UK_BOE_DMP_LEAD_INDICATORS_history_PriceExpected\",\"engine\":\"UK_BOE_DMP_LEAD_INDICATORS_history_PriceExpected\",\"unit\":\"\"},{\"i\":24,\"sheet\":\"Price growth\",\"cols\":[1],\"mode\":\"exact\",\"n\":86,\"label\":\"DMP — prezzi realizzati\",\"id\":\"UK_BOE_DMP_LEAD_INDICATORS_history_PriceRealised\",\"engine\":\"UK_BOE_DMP_LEAD_INDICATORS_history_PriceRealised\",\"unit\":\"\"},{\"i\":25,\"sheet\":\"Sales growth\",\"cols\":[14],\"mode\":\"exact\",\"n\":86,\"label\":\"DMP — vendite attese\",\"id\":\"UK_BOE_DMP_LEAD_INDICATORS_history_SalesExpected\",\"engine\":\"UK_BOE_DMP_LEAD_INDICATORS_history_SalesExpected\",\"unit\":\"\"},{\"i\":26,\"sheet\":\"Sales growth\",\"cols\":[2],\"mode\":\"exact\",\"n\":86,\"label\":\"DMP — vendite realizzate\",\"id\":\"UK_BOE_DMP_LEAD_INDICATORS_history_SalesRealised\",\"engine\":\"UK_BOE_DMP_LEAD_INDICATORS_history_SalesRealised\",\"unit\":\"\"},{\"i\":47,\"sheet\":\"CPI expectations\",\"cols\":[4],\"mode\":\"rounded\",\"n\":25,\"label\":\"BoE DMP · CPI atteso imprese 1Y\",\"id\":\"UK_BOE_DMP_CPI_EXPECT_1Y_3M_AVG\",\"engine\":null,\"unit\":\"% a/a\"},{\"i\":48,\"sheet\":\"CPI expectations\",\"cols\":[6],\"mode\":\"rounded\",\"n\":25,\"label\":\"BoE DMP · CPI atteso imprese 3Y\",\"id\":\"UK_BOE_DMP_CPI_EXPECT_3Y_3M_AVG\",\"engine\":null,\"unit\":\"% a/a\"}]")
ROOT="https://www.bankofengland.co.uk"
PINS={"ccs":("2026-q3","7c6a586b0b0dc2dbbfd7820218c7b51de29ad1c66c318390dfefba7f2d969892"),"dmp":("november-2026","c975d115f25588e117cb95aa1c14541b8ee1132d4242002c6a993738ac81615d")}
class Anchors(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.urls=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            u=dict(attrs).get("href")
            if u:self.urls.append(urljoin(ROOT,u))
def urls(raw):
    a=Anchors();a.feed(raw.decode("utf-8",errors="replace"));return [u for u in a.urls if urlparse(u).scheme=="https" and urlparse(u).hostname=="www.bankofengland.co.uk"]
def discover(kind,cutoff):
    family="credit-conditions-survey" if kind=="ccs" else "decision-maker-panel"
    # Probe the dated publication pages in newest-first order, not a guessed landing page.
    # A missing future edition is normal. Any non-404 acquisition error blocks the batch.
    from urllib.error import HTTPError
    candidates=[]
    if kind=="ccs":
        y,q=cutoff.year,(cutoff.month-1)//3+1
        for offset in range(5):
            n=y*4+q-1-offset;yy,qq=divmod(n,4);qq+=1
            t=date(yy,qq*3,1)
            if t>cutoff:continue
            candidates.append((t,ROOT+f"/{family}/{yy}/{yy}-q{qq}"))
    else:
        for offset in range(5):
            n=cutoff.year*12+cutoff.month-1-offset;yy,mm=divmod(n,12);mm+=1
            t=date(yy,mm,1)
            candidates.append((t,ROOT+f"/{family}/{yy}/{calendar.month_name[mm].lower()}-{yy}"))
    found=None;checked=[]
    for t,page in candidates:
        try:raw,ph=get(page)
        except HTTPError as e:
            if e.code!=404:raise
            checked.append({"page":page,"status":"404"});continue
        if kind=="ccs":expected=f"ccs-{t.year}-q{t.month//3}-annex.xlsx"
        else:expected=f"monthly-dmp-data-{calendar.month_name[t.month].lower()}-{t.year}.xlsx"
        hits=sorted(set(u.split("?")[0] for u in urls(raw) if urlparse(u).path.lower().endswith("/"+expected)))
        checked.append({"page":page,"sha":ph,"xlsx_links":sorted(set(u for u in urls(raw) if ".xlsx" in urlparse(u).path.lower()))[:15]})
        if len(hits)==1:
            found=(t,page,ph,hits);break
        need(not hits,"ambiguous publisher workbook")
        # A current-quarter page may be a preview rather than the released survey.
        # Only skip it if that observation quarter has not yet finished.
        end_day=date(t.year,t.month,calendar.monthrange(t.year,t.month)[1]) if kind=="ccs" else date(t.year,t.month,calendar.monthrange(t.year,t.month)[1])
        need(end_day>cutoff,"publisher workbook missing for completed period "+json.dumps(checked[-1])[:1000])
    need(found is not None,"no recent official workbook "+json.dumps(checked)[:1000])
    t,page,ph,hits=found
    hh=sha(json.dumps(checked,sort_keys=True,separators=(",",":")).encode())
    blob,h=get(hits[0]);need(sha(blob)==h,"workbook digest")
    return {"status":"ACQUIRED","period":t.isoformat(),"page":page,"page_sha":ph,"hub_sha":hh,"url":hits[0],"sha":h,"b64":base64.b64encode(blob).decode()}
def acquire(cutoff):
    out={}
    for kind in ("ccs","dmp"):
        try:out[kind]=discover(kind,cutoff)
        except Exception as e:out[kind]={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":out}
def month(d):
    try:return datetime.strptime(d,"%b-%y").strftime("%Y-%m")
    except ValueError:return date.fromisoformat(d+"-01" if len(d)==7 else d).strftime("%Y-%m")
def hist(s,kind):
    a={}
    for d,v in zip(s["dates"],s["values"]):
        k=d if kind=="ccs" else month(d);need(k not in a,"duplicate period");a[k]=Decimal(str(v))
    need(len(a)==len(s["dates"])==len(s["values"])==s["observation_count"] and list(a)==sorted(a),"site history")
    return a
def qdate(y,q):return date(y,3*(q-1)+1,1).isoformat()
def ccs_values(w,s):
    tab=w[s["sheet"]];h=list(tab.iter_rows(min_row=15,max_row=17,max_col=200,values_only=True))
    need(str(h[0][2]).startswith("Net percentage balances"),"balance definition")
    periods={};y=None
    for j in range(2,len(h[2])):
        if h[1][j] is not None:y=int(h[1][j])
        q=str(h[2][j]).strip()
        if re.fullmatch("Q[1-4]",q):need(y is not None,"year header");periods[j]=qdate(y,int(q[1]))
    need(periods and list(periods.values())==sorted(set(periods.values())),"quarter header")
    rows=[r for r in tab.iter_rows(max_col=max(periods)+1,values_only=True) if str(r[0]).strip()==s["question"] and str(r[1]).strip()=="Past three months"]
    need(len(rows)==1,"question and retrospective horizon")
    vals={}
    for j,d in periods.items():
        v=rows[0][j]
        if v is None or str(v).strip().lower() in ("","n/a","n/a**","n/a*","-"):continue
        z=Decimal(str(v));need(z.is_finite() and abs(z)<=100,"balance value");vals[d]=z
    return vals
def dmp_values(w,s):
    tab=w[s["sheet"]];cols=s["cols"];rows=list(tab.iter_rows(max_col=max(cols)+1,values_only=True))
    i=s["i"]
    if i==20:need([rows[2][j] for j in cols]==["High","Very high"],"uncertainty definition")
    else:
        need(rows[3][cols[0]]==("3 month average" if i in (47,48) else "Single month"),"DMP averaging")
        expected={21:"Mean expected employment growth (%)",22:"Mean realised employment growth (%)",23:"Mean expected price growth (%)",24:"Mean realised price growth (%)",25:"Mean expected sales growth (%)",26:"Mean realised sales growth (%)",47:"1-year ahead expectations",48:"3-year ahead expectations"}[i]
        need(rows[2][cols[0]-(1 if i in (47,48) else 0)]==expected,"DMP header")
    vals={}
    for r in rows:
        try:d=r[0].strftime("%Y-%m") if isinstance(r[0],datetime) else datetime.strptime(str(r[0]),"%b-%y").strftime("%Y-%m")
        except ValueError:continue
        if any(r[j] is None or str(r[j]).strip().lower() in ("","n/a","n/a*","-") for j in cols):continue
        v=sum((Decimal(str(r[j])) for j in cols),Decimal(0));need(v.is_finite() and d not in vals,"DMP observation")
        vals[d]=v
    return vals
def promote(data,current,receipt,linked):
    p=receipt.get("boe_surveys_v1") or {}
    if not p:return [],{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(p["cutoff"]);updates=[];reports=[]
    for kind,ss in (("ccs",CCS),("dmp",DMP)):
        try:
            ev=p["rows"][kind];need(ev["status"]=="ACQUIRED",ev.get("reason","source unavailable"))
            blob=base64.b64decode(ev["b64"],validate=True);need(sha(blob)==ev["sha"],"workbook receipt")
            t=date.fromisoformat(ev["period"]);need(t<=cutoff,"future survey")
            w=load_workbook(io.BytesIO(blob),read_only=True,data_only=True)
        except Exception as e:
            reports.extend({"i":s["i"],"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0} for s in ss);continue
        for s in ss:
            i=s["i"]
            try:
                old=current["macro"]["GBP"][i];need(data["macro"]["GBP"][i]==old and ("GBP",i) not in linked,"independent source")
                need(old["label"]==s["label"] and old["source_series_id"]==s["id"] and old["frequency"]==("quarterly" if kind=="ccs" else "monthly"),"site definition")
                if kind=="dmp":need(old.get("engine_series_id")==s["engine"] and old["unit"]==s["unit"],"site DMP definition")
                else:need(old["unit"]=="Saldo netto percentuale","site CCS unit")
                a=hist(old,kind);b=ccs_values(w,s) if kind=="ccs" else dmp_values(w,s)
                upper=qdate(t.year,t.month//3) if kind=="ccs" else t.strftime("%Y-%m")
                need(max(b)<=upper and max(a)<=upper,"survey horizon")
                need(len(a)>=s["n"] and set(a)=={d for d in b if min(a)<=d<=max(a)},"full period coverage")
                rounded=kind=="dmp" and s["mode"]=="rounded"
                tol=Decimal("0.05") if rounded else Decimal(0)
                need(all(abs(a[d]-b[d])<=tol for d in a),"historical revision requires review")
                tail=sorted((d,v) for d,v in b.items() if d>max(a));out=copy.deepcopy(old)
                if tail:
                    out["dates"] += [datetime.strptime(d,"%Y-%m").strftime("%b-%y") if kind=="dmp" and len(old["last_date"])==6 else d for d,v in tail]
                    out["values"] += [float(round(v,1) if rounded else v) for d,v in tail]
                    out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                    need(list(hist(out,kind).items())[:len(a)]==list(a.items()),"append preservation")
                    out["staging_update_receipt"]={"status":"BOE_SURVEY_VERIFIED","source_sha256":ev["sha"],"source_url":ev["url"],"release_page":ev["page"],"first_release_PIT_certified":False,"added":len(tail)}
                    updates.append((i,out,{"currency":"GBP","site_index":i,"label":s["label"],"state":"APPENDED","reason":"BOE_SURVEY_VERIFIED","added":len(tail)}))
                reports.append({"i":i,"status":"APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"source_sha":ev["sha"]})
            except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
        w.close()
    rows=[]
    for i,out,r in updates:data["macro"]["GBP"][i]=out;rows.append(r)
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    r=json.loads(a.receipt.read_text());r["boe_surveys_v1"]=acquire(date.today());a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2))
if __name__=="__main__":main()
