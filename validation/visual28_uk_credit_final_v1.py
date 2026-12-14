"""UK corporate credit and bank liabilities survey, retrospective quarter."""
import base64,copy,io,re,calendar
from datetime import date
from decimal import Decimal
from urllib.error import HTTPError
from openpyxl import load_workbook
from validation.visual28_continuity_v1 import need,sha,same
from validation.visual28_eurostat_direct_bulk_v1 import history,period,ending,format_period
from validation.visual28_boe_surveys_v1 import discover,ccs_values,urls,ROOT
from validation.visual28_liquidity_batch_v1 import get
SPECS={
10:("Disponibilità credito corporate","UK_CCS_CORPORATE_CREDIT_AVAILABILITY_history_value","How has the availability of credit provided to the corporate sector overall changed?"),
18:("BLS — capitale bancario","UK_BLS_TOTAL_CAPITAL_history_value","1. How has the level of total capital changed?"),
19:("BLS — costo marginale funding","UK_BLS_TRANSFER_PRICE_history_value","How has the marginal absolute cost of providing funds to business units changed?")}
def bls(cutoff):
    for offset in range(5):
        n=cutoff.year*4+(cutoff.month-1)//3-offset;y,q=divmod(n,4);q+=1
        t=date(y,q*3,calendar.monthrange(y,q*3)[1])
        if t>cutoff:continue
        page=ROOT+f"/bank-liabilities-survey/{y}/{y}-q{q}"
        try:b,h=get(page)
        except HTTPError as e:
            if e.code==404:continue
            raise
        matches=sorted(set(u.split("?")[0] for u in urls(b) if u.split("?")[0].endswith(f"/bls-{y}-q{q}-annex.xlsx")))
        need(len(matches)==1,"unique BLS annex")
        b,h=get(matches[0]);need(sha(b)==h,"source digest")
        return {"status":"ACQUIRED","period":t.isoformat(),"page":page,"url":matches[0],"sha":h,"b64":base64.b64encode(b).decode()}
    raise ValueError("No current BLS release")
def acquire(cutoff):
    rows={}
    for k,fn in [("ccs",lambda:discover("ccs",cutoff)),("bls",lambda:bls(cutoff))]:
        try:rows[k]=fn()
        except Exception as e:rows[k]={"error":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def parse(ev,i,cutoff):
    need(ev["status"]=="ACQUIRED" and date.fromisoformat(ev["period"])<=cutoff,"release chronology")
    b=base64.b64decode(ev["b64"],validate=True);need(sha(b)==ev["sha"],"source digest")
    w=load_workbook(io.BytesIO(b),read_only=True,data_only=True)
    try:
        if i==10:return {period(k,"Q"):v for k,v in ccs_values(w,{"sheet":"Corporate annex","question":SPECS[i][2]}).items()}
        t=w["Full Results Annex"]
        need("net percentage balances" in str(t.cell(7,2).value).lower(),"balance definition")
        h=list(t.iter_rows(min_row=24,max_row=25,max_col=200,values_only=True))
        periods={};year=None
        for j,q in enumerate(h[1]):
            if isinstance(h[0][j],int):year=h[0][j]
            if re.fullmatch("Q[1-4]",str(q)):
                need(year is not None,"year header");periods[j]=f"{year}-Q{q[1]}"
        need(periods and list(periods.values())==sorted(set(periods.values())),"quarter header")
        rows=[];question=None
        for r in t.iter_rows(max_col=max(periods)+1,values_only=True):
            if r[1] is not None and str(r[1]).strip():question=str(r[1]).strip()
            if question==SPECS[i][2] and str(r[2]).strip()==("Next three months" if i==18 else "Past three months"):rows.append(r)
        need(len(rows)==1,"exact question and past three months")
        z={}
        for j,k in periods.items():
            v=rows[0][j]
            if v is None or str(v).strip().lower() in ("","n/a","n/a*","n/a**","-"):continue
            q=Decimal(str(v));need(q.is_finite() and abs(q)<=100,"balance")
            if ending(k,"Q")<=cutoff:z[k]=q
        return z
    finally:w.close()
def append(s,tail,z):
    out=copy.deepcopy(s);out["dates"] += [format_period(k,"Q",s["last_date"]) for k in tail];out["values"] += [float(z[k]) for k in tail]
    out.update(last_date=out["dates"][-1],last_value=out["values"][-1])
    if "observation_count" in s:out["observation_count"]=len(out["dates"])
    return out
def promote(d,current,receipt,linked,regs):
    p=receipt.get("uk_credit_final_v1") or {};rows=[];reports=[]
    if not p:return rows,{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(p["cutoff"])
    for i,(label,engine,_) in SPECS.items():
        try:
            s=current["macro"]["GBP"][i];need(s==d["macro"]["GBP"][i] and s["label"]==label and s.get("engine_series_id")==engine and s["unit"]=="Net percentage balance" and s["frequency"]=="quarterly","site identity")
            need((("GBP",i) in linked)==(i==10),"linked scope")
            ev=p["rows"]["ccs" if i==10 else "bls"];a=history(s,"Q");z={k:v for k,v in parse(ev,i,cutoff).items() if k>=min(a) and ending(k,"Q")<=cutoff}
            b={k:v for k,v in z.items() if k<=max(a)};need(set(a)==set(b),"complete overlap")
            delta=[k for k in a if a[k]!=b[k]]
            need(not delta,"revision requires review: "+str([(k,str(a[k]),str(b[k])) for k in delta[:8]])+"; count="+str(len(delta)))
            tail=sorted(k for k in z if k>max(a));ordq=lambda k:int(k[:4])*4+int(k[-1])
            need(all(ordq(v)==ordq(u)+1 for u,v in zip([max(a)]+tail,tail)),"quarter continuity")
            old=ref=None
            if i==10:
                refs=[r for r in regs if r["c"]=="GBP" and r["label"]==label and same(s,r["macro_identity"])]
                need(len(refs)==1,"registered credit view");ref=refs[0];old=current[ref["section"]]["GBP"][ref["k"]]
                need(same(old,ref["view_identity"]) and d[ref["section"]]["GBP"][ref["k"]]==old,"view identity")
                h=history(dict(old,observation_count=len(old["dates"])),"Q");need(max(h)==max(a) and h=={k:v for k,v in a.items() if min(h)<=k<=max(h)},"view overlap")
            if tail:
                out=append(s,tail,z);need(history(out,"Q")==z,"history roundtrip")
                out["staging_update_receipt"]={"status":"UK_CREDIT_FINAL_VERIFIED","source_url":ev["url"],"source_sha256":ev["sha"],"as_of":p["cutoff"],"added":len(tail),"first_release_PIT_certified":False,"observation_semantics":"survey quarter; expected next three months" if i==18 else "observed past three months","prior_staging_update_receipt":s.get("staging_update_receipt")}
                if old is not None:d[ref["section"]]["GBP"][ref["k"]]=append(old,tail,z)
                d["macro"]["GBP"][i]=out;rows.append({"currency":"GBP","site_index":i,"label":label,"state":"APPENDED","reason":"UK_CREDIT_FINAL_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:500],"added":0})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
