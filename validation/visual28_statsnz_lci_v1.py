"""Published annual LCI chart, not growth derived from the index. Strict append-only."""
import calendar,copy,csv,hashlib,html,io,json,re,urllib.error
from datetime import date
from decimal import Decimal
from validation.visual28_guarded_append_v1 import need
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_statsnz_cpi_v1 import quarter_add
INDEX=39
CODE="LCIQ.SD53Z9"
LABEL="LCI – all salary and wage rates"
def sha(b):return hashlib.sha256(b).hexdigest()
def release(q):
    need(re.fullmatch(r"\d{4}-Q[1-4]",q),"quarter identity")
    return "https://www.stats.govt.nz/information-releases/labour-market-statistics-"+calendar.month_name[int(q[-1])*3].lower()+"-"+q[:4]+"-quarter/"
def extract(raw):
    body=html.unescape(raw.decode("utf-8-sig")).replace("\\/","/")
    matches=set()
    for m in re.finditer(r'"GraphCsvData"\s*:\s*("(?:\\.|[^"\\])*")',body):
        s=json.loads(m.group(1)).lstrip("\ufeff")
        if "LCI and CPI, annual percentage change" not in body[max(0,m.start()-1200):m.start()]:continue
        rows=list(csv.reader(io.StringIO(s)))
        if rows and rows[0][0]=="Quarter" and any(rr and rr[0]==LABEL for rr in rows[1:]):matches.add(s)
    need(len(matches)==1,"unique published annual LCI chart")
    return next(iter(matches))
def parse(p):
    cutoff=date.fromisoformat(p["cutoff"]);q=p["quarter"]
    need(p["url"]==release(q) and ending(q,"Q")<=cutoff,"release identity")
    s=p["csv"];need(0<len(s.encode())<=100_000 and sha(s.encode())==p["csv_sha256"] and re.fullmatch(r"[a-f0-9]{64}",p["page_sha256"]),"chart receipt")
    rows=list(csv.reader(io.StringIO(s)));need(rows and rows[0][0]=="Quarter","chart header")
    rr=[x for x in rows[1:] if x and x[0]==LABEL];need(len(rr)==1 and len(rr[0])==len(rows[0]),"chart series")
    months={"Mar":1,"Jun":2,"Sep":3,"Sept":3,"Dec":4};out={}
    for d,v in zip(rows[0][1:],rr[0][1:]):
        m,y=d.split("-");need(m in months and re.fullmatch(r"\d{2}",y),"quarter label")
        k="20"+y+"-Q"+str(months[m]);v=Decimal(v)
        need(v.is_finite() and k<=q and k not in out,"chart observation")
        out[k]=v
    need(len(out)>=31 and max(out)==q and list(out)==sorted(out),"chart latest quarter")
    return out
def acquire(cutoff):
    q=f"{cutoff.year}-Q{(cutoff.month-1)//3+1}"
    for offset in range(1,4):
        k=quarter_add(q,-offset);url=release(k)
        try:raw,h=get(url)
        except urllib.error.HTTPError as ex:
            if ex.code==404:continue
            raise
        need(sha(raw)==h,"source receipt")
        s=extract(raw)
        p={"status":"ACQUIRED","cutoff":cutoff.isoformat(),"quarter":k,"url":url,"page_sha256":h,"csv":s,"csv_sha256":sha(s.encode())}
        parse(p);return p
    return {"status":"SOURCE_UNAVAILABLE","reason":"No completed official LCI release"}
def one(old,values,p,linked):
    need(("NZD",INDEX) not in linked,"shared dependency not approved")
    need(old["source_series_id"]==CODE and old["label"]=="Labour Cost Index · salari effettivi YoY" and old["unit"]=="% YoY" and old["frequency"]=="quarterly","canonical definition")
    a=history(old,"Q")
    need(len(a)>=31 and {d:v for d,v in values.items() if min(a)<=d<=max(a)}==a,"historical revision or incomplete overlap")
    tail=sorted((d,v) for d,v in values.items() if d>max(a))
    need(all(d==quarter_add(max(a),j+1) for j,(d,v) in enumerate(tail)),"missing intervening quarter")
    rep={"site_index":INDEX,"code":CODE,"status":"APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","overlap":len(a),"added":len(tail),"first_release_PIT_certified":False}
    if not tail:return None,rep
    out=copy.deepcopy(old);out["dates"] += [format_period(d,"Q",old["last_date"]) for d,v in tail];out["values"] += [float(v) for d,v in tail]
    out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
    need(history(out,"Q")==a|dict(tail),"append roundtrip")
    out["staging_update_receipt"]={"status":"STATSNZ_LCI_PUBLISHED_APPEND","source_url":p["url"],"source_csv_sha256":p["csv_sha256"],"source_page_sha256":p["page_sha256"],"source_cutoff":p["cutoff"],"source_series_id":CODE,"method":"Published annual percentage change chart, not derived","overlap":len(a),"added":len(tail),"first_release_PIT_certified":False}
    return out,rep
def promote(data,current,receipt,linked):
    p=receipt.get("statsnz_lci_v1") or {}
    if p.get("status")!="ACQUIRED":return [],{"status":p.get("status","NO_EVIDENCE"),"verified":0,"added":0,"rows":[]}
    try:
        old=current["macro"]["NZD"][INDEX];need(data["macro"]["NZD"][INDEX]==old,"competing candidate")
        out,rep=one(old,parse(p),p,linked);rows=[]
        if out is not None:
            data["macro"]["NZD"][INDEX]=out
            rows.append({"currency":"NZD","site_index":INDEX,"label":out["label"],"state":"APPENDED","reason":"STATSNZ_LCI_PUBLISHED_APPEND","added":rep["added"]})
        return rows,{"status":"SOURCE_REPLAY","verified":1,"added":rep["added"],"rows":[rep]}
    except Exception as ex:return [],{"status":"BLOCKED_REVIEW","verified":0,"added":0,"reason":str(ex)[:250],"rows":[]}
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    receipt=json.loads(a.receipt.read_text())
    try:payload=acquire(date.today())
    except Exception as ex:payload={"status":"SOURCE_UNAVAILABLE","reason":str(ex)[:250]}
    receipt["statsnz_lci_v1"]=payload;a.receipt.write_text(json.dumps(receipt,sort_keys=True,indent=2))
    print("STATSNZ_LCI_ACQUISITION",json.dumps({k:v for k,v in payload.items() if k!="csv"}))
if __name__=="__main__":main()
