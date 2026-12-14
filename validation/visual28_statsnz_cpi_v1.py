"""Stats NZ CPI aggregate YoY, guarded current-vintage append. No historical revisions."""
import base64,calendar,copy,csv,hashlib,html,io,json,re,urllib.error,zlib
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from urllib.parse import urljoin,urlsplit
from validation.visual28_guarded_append_v1 import need
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
SPECS={2:("CPALTT01NZQ659N","CPI headline","CPIQ.SE9A","All groups"),49:("STATSNZ_CPI_TRADEABLES_YOY","CPI tradeables YoY","CPIQ.SE9NS6000","Tradable All Groups"),50:("STATSNZ_CPI_NONTRADEABLES_YOY","CPI non-tradeables YoY","CPIQ.SE9NS6500","Non-Tradable All Groups")}
LIMIT=20_000_000
PACKED_LIMIT=2_000_000
def sha(x):return hashlib.sha256(x).hexdigest()
def release(q):
    y,n=int(q[:4]),int(q[-1])
    need(re.fullmatch(r"\d{4}-Q[1-4]",q),"quarter identity")
    slug="consumers-price-index-"+calendar.month_name[n*3].lower()+"-"+str(y)+"-quarter"
    return "https://www.stats.govt.nz/information-releases/"+slug+"/",slug+"-tradeables-and-non-tradeables.csv"
def official(url,name):
    u=urlsplit(url)
    return u.scheme=="https" and u.netloc=="www.stats.govt.nz" and u.path.startswith("/assets/Uploads/") and u.path.rsplit("/",1)[-1]==name and not u.query and not u.fragment
def quarter_add(q,n):
    v=int(q[:4])*4+int(q[-1])-1+n
    return f"{v//4:04d}-Q{v%4+1}"
def acquire(cutoff):
    q=f"{cutoff.year}-Q{(cutoff.month-1)//3+1}"
    for offset in range(1,4):
        k=quarter_add(q,-offset)
        page,name=release(k)
        try:raw,ph=get(page)
        except urllib.error.HTTPError as ex:
            if ex.code==404:continue
            raise
        body=html.unescape(raw.decode("utf-8-sig")).replace("\\/","/")
        urls={urljoin(page,x) for x in re.findall(r'"DocumentLink"\s*:\s*"([^"]+)"',body) if x.rsplit("/",1)[-1]==name}
        need(len(urls)==1,"exact release attachment")
        url=next(iter(urls));need(official(url,name),"official CSV URL")
        b,h=get(url);need(0<len(b)<=LIMIT and sha(b)==h,"source receipt bounds")
        packed=zlib.compress(b,9);need(len(packed)<=PACKED_LIMIT,"compressed receipt bounds")
        return {"status":"ACQUIRED","cutoff":cutoff.isoformat(),"quarter":k,"url":url,"page_url":page,"page_sha256":ph,"sha256":h,"csv_zlib_b64":base64.b64encode(packed).decode("ascii"),"source_bytes":len(b)}
    return {"status":"SOURCE_UNAVAILABLE","reason":"No completed CPI release found"}
def parse(payload):
    cutoff=date.fromisoformat(payload["cutoff"]);q=payload["quarter"];page,name=release(q)
    need(payload["page_url"]==page and official(payload["url"],name) and ending(q,"Q")<=cutoff,"release identity")
    need(re.fullmatch(r"[a-f0-9]{64}",payload["page_sha256"]) is not None,"page digest")
    packed=base64.b64decode(payload["csv_zlib_b64"],validate=True)
    need(0<len(packed)<=PACKED_LIMIT,"compressed receipt bounds")
    decoder=zlib.decompressobj();raw=decoder.decompress(packed,LIMIT+1)
    need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail and len(raw)==payload["source_bytes"],"compressed receipt integrity")
    need(0<len(raw)<=LIMIT and sha(raw)==payload["sha256"],"CSV digest")
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    need({"Series_reference","Period","Data_value","UNITS","Subject","Group","Series_title_1","Series_title_2"}<=set(reader.fieldnames or []),"CSV schema")
    levels={i:{} for i in SPECS};codes={s[2]:i for i,s in SPECS.items()}
    for r in reader:
        i=codes.get(r["Series_reference"])
        if i is None:continue
        need(r["UNITS"]=="Index" and r["Subject"]=="CPI" and r["Group"]==("CPI All Groups for New Zealand" if i==2 else "CPI Non-standard Tradable & Non-tradable Component Series") and r["Series_title_1"]==SPECS[i][3] and r["Series_title_2"]=="NA","series identity")
        if r["Data_value"] in ("","NA",".."):continue
        d=r["Period"];need(re.fullmatch(r"\d{4}\.(03|06|09|12)",d),"quarter format")
        d=d[:4]+"-Q"+str(int(d[5:])//3);v=Decimal(r["Data_value"])
        need(v.is_finite() and v>0 and d not in levels[i] and ending(d,"Q")<=cutoff and d<=q,"source observation")
        levels[i][d]=v
    result={}
    for i,lev in levels.items():
        need(lev and max(lev)==q,"source latest quarter")
        result[i]={d:((v/lev[quarter_add(d,-4)]-1)*100).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP) for d,v in lev.items() if quarter_add(d,-4) in lev}
    return result
def one(old,i,official_values,payload,linked):
    ident,label,code,_=SPECS[i]
    need(("NZD",i) not in linked,"shared dependency not approved")
    need(old["source_series_id"]==ident and old["label"]==label and old["unit"]=="% YoY" and old["frequency"]=="quarterly","canonical definition")
    need(not old.get("proxy") and not old.get("latest_only"),"canonical history type")
    if i==2:need(old.get("engine_series_id")=="NZ_CPI_HEADLINE_YOY_history_value" and old["source_url"]=="https://fred.stlouisfed.org/data/CPALTT01NZQ659N","reviewed headline identity")
    a=history(old,"Q")
    need(len(a)>=(139 if i==2 else 31) and {d:v for d,v in official_values.items() if min(a)<=d<=max(a)}==a,"historical revision or incomplete overlap")
    tail=sorted((d,v) for d,v in official_values.items() if d>max(a))
    need(all(d==quarter_add(max(a),j+1) for j,(d,v) in enumerate(tail)),"missing intervening quarter")
    report={"site_index":i,"code":code,"status":"VERIFIED_NO_NEW_PERIOD" if not tail else "APPEND_VERIFIED","overlap":len(a),"added":len(tail),"first_release_PIT_certified":False}
    if not tail:return None,report
    out=copy.deepcopy(old)
    out["dates"] += [d[:4]+"-"+str(int(d[-1])*3).zfill(2)+"-01" if i==2 else format_period(d,"Q",old["last_date"]) for d,v in tail]
    out["values"] += [float(v) for d,v in tail]
    out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
    need(history(out,"Q")==a|dict(tail),"append roundtrip")
    out["staging_update_receipt"]={"status":"STATSNZ_CPI_GUARDED_APPEND","source_url":payload["url"],"source_csv_sha256":payload["sha256"],"source_series_id":code,"source_page_sha256":payload["page_sha256"],"source_cutoff":payload["cutoff"],"method":"YoY from index rounded to one decimal HALF_UP","overlap":len(a),"added":len(tail),"first_release_PIT_certified":False}
    return out,report
def promote(data,current,receipt,linked):
    p=receipt.get("statsnz_cpi_v1") or {}
    if p.get("status")!="ACQUIRED":return [],{"status":p.get("status","NO_EVIDENCE"),"verified":0,"reason":p.get("reason"),"rows":[]}
    try:values=parse(p)
    except Exception as ex:return [],{"status":"BLOCKED_SOURCE","verified":0,"reason":str(ex)[:250],"rows":[]}
    rows=[];reports=[]
    for i in SPECS:
        try:
            old=current["macro"]["NZD"][i]
            need(data["macro"]["NZD"][i]==old,"competing candidate")
            out,rep=one(old,i,values[i],p,linked)
            if out is not None:
                data["macro"]["NZD"][i]=out
                rows.append({"currency":"NZD","site_index":i,"label":out["label"],"state":"APPENDED","reason":"STATSNZ_CPI_GUARDED_APPEND","added":rep["added"]})
            reports.append(rep)
        except Exception as ex:reports.append({"site_index":i,"status":"BLOCKED_REVIEW","reason":str(ex)[:250],"added":0})
    return rows,{"status":"SOURCE_REPLAY","verified":sum(r["status"] in ("VERIFIED_NO_NEW_PERIOD","APPEND_VERIFIED") for r in reports),"rows":reports,"added":sum(r["added"] for r in reports)}
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    receipt=json.loads(a.receipt.read_text())
    try:payload=acquire(date.today())
    except Exception as ex:payload={"status":"SOURCE_UNAVAILABLE","reason":str(ex)[:250]}
    receipt["statsnz_cpi_v1"]=payload
    a.receipt.write_text(json.dumps(receipt,sort_keys=True,indent=2))
    print("STATSNZ_CPI_ACQUISITION",json.dumps({k:v for k,v in payload.items() if k!="csv_zlib_b64"}))
if __name__=="__main__":main()
