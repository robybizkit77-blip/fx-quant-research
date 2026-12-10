"""Stats NZ exact official series from large archives; compact extraction receipt.
Full archive SHA256 and exact member name retained; replay uses the extracted
series, not the full original archive bytes. No revisions admitted."""
import calendar,copy,csv,hashlib,html,io,json,re,urllib.error,urllib.request,zipfile
from datetime import date
from decimal import Decimal
from urllib.parse import urljoin,urlsplit
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_guarded_append_v1 import need
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_statsnz_cpi_v1 import quarter_add
SPECS={
17:dict(code="BLDM.SFTZ1100A1S",source_id="BLDM.SFTZ1100A1S",label="Permessi per nuove abitazioni",unit="Unità destagionalizzate",frequency="monthly",f="M",minimum=94,metadata={"Units":"Number","Magnitude":"0","Subject":"Building Consents - BLD","Group":"Building consents by region","Series_title_1":"New Zealand","Series_title_2":"Dwelling units","Series_title_3":"New","Series_title_4":"Number","Series_title_5":"Seasonally adjusted"}),
9:dict(code="HLFQ.S1A3S",source_id="NZ_EMPLOYED_history_value",label="Occupati",unit="thousand persons, seasonally adjusted",frequency="quarterly",f="Q",minimum=43,metadata={"UNITS":"Number","MAGNTUDE":"3","Subject":"Household Labour Force Survey - HLF","Group":"Labour Force Status by Sex: Seasonally Adjusted","Sex":"Total Both Sexes","Persons Employed, Unemployed, Not in Labour Force (for current quarter)":"Persons Employed in Labour Force"})
}
LIMIT=64_000_000
def sha(x):return hashlib.sha256(x).hexdigest()
def jsonsha(x):return sha(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode())
def step(d,f,n):
    if f=="Q":return quarter_add(d,n)
    k=int(d[:4])*12+int(d[5:7])-1+n
    return f"{k//12:04d}-{k%12+1:02d}"
def release(i,d):
    f=SPECS[i]["f"]
    if f=="M":
        need(re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])",d),"month")
        slug="building-consents-issued-"+calendar.month_name[int(d[5:])].lower()+"-"+d[:4]
        member="Building consents by region (Monthly).csv"
    else:
        need(re.fullmatch(r"\d{4}-Q[1-4]",d),"quarter")
        m=calendar.month_name[int(d[-1])*3].lower()
        slug="labour-market-statistics-"+m+"-"+d[:4]+"-quarter"
        member="labour-market-statistics-"+m+"-"+d[:4]+"/hlfs-"+m[:3]+d[2:4]+"qtr-csv.csv"
    return "https://www.stats.govt.nz/information-releases/"+slug+"/",slug+".zip",member
def official(url,name):
    u=urlsplit(url)
    return u.scheme=="https" and u.netloc=="www.stats.govt.nz" and u.path.startswith("/assets/Uploads/") and u.path.rsplit("/",1)[-1]==name and not u.query and not u.fragment
def acquire_one(i,cutoff):
    s=SPECS[i];f=s["f"]
    now=f"{cutoff.year}-Q{(cutoff.month-1)//3+1}" if f=="Q" else cutoff.strftime("%Y-%m")
    for offset in range(1,4):
        d=step(now,f,-offset);page,name,member=release(i,d)
        try:raw,ph=get(page)
        except urllib.error.HTTPError as ex:
            if ex.code==404:continue
            raise
        body=html.unescape(raw.decode("utf-8-sig")).replace("\\/","/")
        urls={urljoin(page,x) for x in re.findall(r'"DocumentLink"\s*:\s*"([^"]+)"',body) if x.rsplit("/",1)[-1]==name}
        need(len(urls)==1,"exact archive attachment")
        url=next(iter(urls));need(official(url,name),"official ZIP URL")
        req=urllib.request.Request(url,headers={"User-Agent":"FX Quant Research validation/1.0","Accept":"*/*"})
        with urllib.request.urlopen(req,timeout=50) as response:
            need(response.status==200 and official(response.url,name),"official archive response")
            b=response.read(LIMIT+1)
        need(0<len(b)<=LIMIT,"archive bounds");h=sha(b)
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            fs=[x for x in z.infolist() if x.filename==member]
            need(len(fs)==1 and 0<fs[0].file_size<=450_000_000,"exact bounded CSV member")
            rows=[];meta=None
            with z.open(fs[0]) as stream:
                reader=csv.reader(io.TextIOWrapper(stream,encoding="utf-8-sig"))
                header=next(reader);keys=["Series_reference","Period","Data_value"]+list(s["metadata"])
                need(len(header)==len(set(header)) and set(keys)<=set(header),"source columns")
                ix={k:header.index(k) for k in keys}
                for r in reader:
                    if len(r)<=ix["Series_reference"] or r[ix["Series_reference"]]!=s["code"]:continue
                    need(len(r)>max(ix.values()),"target row width")
                    observed={k:r[ix[k]] for k in s["metadata"]}
                    need(observed==s["metadata"],"provider definition")
                    meta=observed
                    v=r[ix["Data_value"]]
                    if v in ("","NA",".."):continue
                    rows.append([r[ix["Period"]],v])
        need(meta is not None and 0<len(rows)<=10000,"source rows")
        p={"status":"ACQUIRED","site_index":i,"code":s["code"],"cutoff":cutoff.isoformat(),"period":d,"url":url,"page_url":page,"page_sha256":ph,"archive_sha256":h,"archive_bytes":len(b),"member":member,"metadata":meta,"rows":rows}
        p["extraction_sha256"]=jsonsha(p)
        parse(i,p)
        return p
    return {"status":"SOURCE_UNAVAILABLE","reason":"No completed official release"}
def parse(i,p):
    s=SPECS[i];f=s["f"];cutoff=date.fromisoformat(p["cutoff"]);d=p["period"];page,name,member=release(i,d)
    need(p["site_index"]==i and p["code"]==s["code"] and p["metadata"]==s["metadata"],"series definition")
    need(p["page_url"]==page and official(p["url"],name) and p["member"]==member and ending(d,f)<=cutoff,"release identity")
    need(all(re.fullmatch(r"[a-f0-9]{64}",p[k]) for k in ("archive_sha256","page_sha256","extraction_sha256")) and 0<p["archive_bytes"]<=LIMIT,"archive receipt")
    need(jsonsha({k:v for k,v in p.items() if k!="extraction_sha256"})==p["extraction_sha256"],"extraction digest")
    need(0<len(p["rows"])<=10000,"row count")
    result={}
    for period,v in p["rows"]:
        need(re.fullmatch(r"\d{4}\.(0[1-9]|1[0-2])",period),"source period")
        if f=="Q":
            need(period[-2:] in ("03","06","09","12"),"quarter end")
            period=period[:4]+"-Q"+str(int(period[-2:])//3)
        else:period=period.replace(".","-")
        x=Decimal(v)
        need(x.is_finite() and x>0 and period not in result and period<=d and ending(period,f)<=cutoff,"source observation")
        result[period]=x
    need(result and max(result)==d,"source latest period")
    return result
def one(i,old,values,p,linked):
    s=SPECS[i];f=s["f"]
    need(("NZD",i) not in linked,"shared dependency not approved")
    need(old["source_series_id"]==s["source_id"] and old["label"]==s["label"] and old["unit"]==s["unit"] and old["frequency"]==s["frequency"],"canonical definition")
    need(not old.get("proxy") and not old.get("latest_only"),"canonical history type")
    a=history(old,f)
    need(len(a)>=s["minimum"] and {d:v for d,v in values.items() if min(a)<=d<=max(a)}==a,"historical revision or incomplete overlap")
    tail=sorted((d,v) for d,v in values.items() if d>max(a))
    need(all(d==step(max(a),f,j+1) for j,(d,v) in enumerate(tail)),"missing intervening period")
    rep={"site_index":i,"code":s["code"],"status":"APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","overlap":len(a),"added":len(tail),"first_release_PIT_certified":False}
    if not tail:return None,rep
    out=copy.deepcopy(old)
    out["dates"] += [format_period(d,f,old["last_date"]) for d,v in tail]
    out["values"] += [float(v) for d,v in tail]
    out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
    need(history(out,f)==a|dict(tail),"append roundtrip")
    out["staging_update_receipt"]={"status":"STATSNZ_LARGE_ARCHIVE_GUARDED_APPEND","source_url":p["url"],"source_archive_sha256":p["archive_sha256"],"source_member":p["member"],"source_extraction_sha256":p["extraction_sha256"],"source_series_id":s["code"],"source_page_sha256":p["page_sha256"],"source_cutoff":p["cutoff"],"overlap":len(a),"added":len(tail),"first_release_PIT_certified":False,"archive_bytes_in_receipt":False}
    return out,rep
def acquire(cutoff):
    def safe(i):
        try:return acquire_one(i,cutoff)
        except Exception as ex:return {"status":"SOURCE_UNAVAILABLE","reason":str(ex)[:250]}
    with ThreadPoolExecutor(max_workers=2) as pool:return {str(i):p for i,p in zip(SPECS,pool.map(safe,SPECS))}
def promote(data,current,receipt,linked):
    payload=receipt.get("statsnz_large_v1") or {};rows=[];reports=[]
    for i in SPECS:
        p=payload.get(str(i),{})
        if p.get("status")!="ACQUIRED":
            reports.append({"site_index":i,"status":p.get("status","NO_EVIDENCE"),"reason":p.get("reason"),"added":0});continue
        try:
            values=parse(i,p);old=current["macro"]["NZD"][i]
            need(data["macro"]["NZD"][i]==old,"competing candidate")
            out,rep=one(i,old,values,p,linked)
            if out is not None:
                data["macro"]["NZD"][i]=out
                rows.append({"currency":"NZD","site_index":i,"label":out["label"],"state":"APPENDED","reason":"STATSNZ_LARGE_ARCHIVE_GUARDED_APPEND","added":rep["added"]})
            reports.append(rep)
        except Exception as ex:reports.append({"site_index":i,"status":"BLOCKED_REVIEW","reason":str(ex)[:250],"added":0})
    return rows,{"status":"SOURCE_REPLAY","verified":sum(r["status"] in ("VERIFIED_NO_NEW_PERIOD","APPEND_VERIFIED") for r in reports),"rows":reports,"added":sum(r["added"] for r in reports)}
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    receipt=json.loads(a.receipt.read_text());payload=acquire(date.today());receipt["statsnz_large_v1"]=payload
    a.receipt.write_text(json.dumps(receipt,sort_keys=True,indent=2))
    print("STATSNZ_LARGE_ACQUISITION",json.dumps({i:{k:v for k,v in p.items() if k!="rows"} for i,p in payload.items()}))
if __name__=="__main__":main()
