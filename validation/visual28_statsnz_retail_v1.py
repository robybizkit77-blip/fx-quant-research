"""Official Stats NZ retail trade volume. Strict append-only current-vintage replay."""
import base64,calendar,copy,csv,hashlib,html,io,json,re,urllib.error,zipfile
from datetime import date
from decimal import Decimal
from urllib.parse import urljoin,urlsplit
from validation.visual28_guarded_append_v1 import need
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_statsnz_cpi_v1 import quarter_add
INDEX=1
CODE="RTTQ.SF91KS"
LIMIT=2_000_000
def sha(x):return hashlib.sha256(x).hexdigest()
def release(q):
    need(re.fullmatch(r"\d{4}-Q[1-4]",q),"quarter identity")
    slug="retail-trade-survey-"+calendar.month_name[int(q[-1])*3].lower()+"-"+q[:4]+"-quarter"
    return "https://www.stats.govt.nz/information-releases/"+slug+"/",slug+".zip"
def official(url,name):
    u=urlsplit(url)
    return u.scheme=="https" and u.netloc=="www.stats.govt.nz" and u.path.startswith("/assets/Uploads/") and u.path.rsplit("/",1)[-1]==name and not u.query and not u.fragment
def acquire(cutoff):
    q=f"{cutoff.year}-Q{(cutoff.month-1)//3+1}"
    for offset in range(1,4):
        k=quarter_add(q,-offset);page,name=release(k)
        try:raw,ph=get(page)
        except urllib.error.HTTPError as ex:
            if ex.code==404:continue
            raise
        body=html.unescape(raw.decode("utf-8-sig")).replace("\\/","/")
        urls={urljoin(page,x) for x in re.findall(r'"DocumentLink"\s*:\s*"([^"]+)"',body) if x.rsplit("/",1)[-1]==name}
        need(len(urls)==1,"exact release attachment")
        url=next(iter(urls));need(official(url,name),"official ZIP URL")
        b,h=get(url);need(0<len(b)<=LIMIT and sha(b)==h,"source receipt bounds")
        return {"status":"ACQUIRED","cutoff":cutoff.isoformat(),"quarter":k,"url":url,"page_url":page,"page_sha256":ph,"sha256":h,"zip_b64":base64.b64encode(b).decode("ascii")}
    return {"status":"SOURCE_UNAVAILABLE","reason":"No completed retail release found"}
def parse(p):
    cutoff=date.fromisoformat(p["cutoff"]);q=p["quarter"];page,name=release(q)
    need(p["page_url"]==page and official(p["url"],name) and ending(q,"Q")<=cutoff,"release identity")
    need(re.fullmatch(r"[a-f0-9]{64}",p["page_sha256"]) is not None,"page digest")
    raw=base64.b64decode(p["zip_b64"],validate=True)
    need(0<len(raw)<=LIMIT and sha(raw)==p["sha256"],"ZIP digest")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        fs=z.infolist()
        need(len(fs)==1 and fs[0].filename==name[:-4]+".csv" and 0<fs[0].file_size<=30_000_000,"exact bounded CSV member")
        with z.open(fs[0]) as stream:
            reader=csv.DictReader(io.TextIOWrapper(stream,encoding="utf-8-sig"))
            result={}
            for r in reader:
                if r["Series_reference"]!=CODE:continue
                need(r["UNITS"]=="Dollars" and r["Magnitude"]=="6" and r["Group"]=="Sales and stocks by industry, in current and constant prices (SAFC)" and r["Series_title_1"]=="All industries total" and r["Series_title_2"]=="Sales (operating income)" and r["Series_title_3"]=="Deflated, at September 2010 quarter prices" and r["Series_title_4"]=="Seasonally adjusted","provider definition")
                if r["Data_value"] in ("","NA",".."):continue
                d=r["Period"];need(re.fullmatch(r"\d{4}\.(03|06|09|12)",d),"quarter format")
                d=d[:4]+"-Q"+str(int(d[5:])//3);v=Decimal(r["Data_value"])
                need(v.is_finite() and v>0 and d not in result and d<=q and ending(d,"Q")<=cutoff,"source observation")
                result[d]=v
    need(result and max(result)==q,"source latest quarter")
    return result
def one(old,values,p,linked):
    need(("NZD",INDEX) not in linked,"shared dependency not approved")
    need(old["engine_series_id"]=="NZ_RETAIL_VOLUME_Q_history_value" and old["source_series_id"]=="NZ_RETAIL_VOLUME_Q_history_value" and old["label"]=="Retail volume" and old["unit"]=="NZD million, deflated Sep 2010 quarter prices, SA" and old["frequency"]=="quarterly","canonical definition")
    need(not old.get("proxy") and not old.get("latest_only"),"canonical history type")
    a=history(old,"Q")
    need(len(a)>=43 and {d:v for d,v in values.items() if min(a)<=d<=max(a)}==a,"historical revision or incomplete overlap")
    tail=sorted((d,v) for d,v in values.items() if d>max(a))
    need(all(d==quarter_add(max(a),j+1) for j,(d,v) in enumerate(tail)),"missing intervening quarter")
    rep={"site_index":INDEX,"code":CODE,"status":"APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","overlap":len(a),"added":len(tail),"first_release_PIT_certified":False}
    if not tail:return None,rep
    out=copy.deepcopy(old)
    out["dates"] += [format_period(d,"Q",old["last_date"]) for d,v in tail]
    out["values"] += [float(v) for d,v in tail]
    out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
    need(history(out,"Q")==a|dict(tail),"append roundtrip")
    out["staging_update_receipt"]={"status":"STATSNZ_RETAIL_GUARDED_APPEND","source_url":p["url"],"source_zip_sha256":p["sha256"],"source_series_id":CODE,"source_page_sha256":p["page_sha256"],"source_cutoff":p["cutoff"],"overlap":len(a),"added":len(tail),"first_release_PIT_certified":False}
    return out,rep
def promote(data,current,receipt,linked):
    p=receipt.get("statsnz_retail_v1") or {}
    if p.get("status")!="ACQUIRED":return [],{"status":p.get("status","NO_EVIDENCE"),"verified":0,"reason":p.get("reason"),"rows":[]}
    try:
        values=parse(p);old=current["macro"]["NZD"][INDEX]
        need(data["macro"]["NZD"][INDEX]==old,"competing candidate")
        out,rep=one(old,values,p,linked)
        rows=[]
        if out is not None:
            data["macro"]["NZD"][INDEX]=out
            rows.append({"currency":"NZD","site_index":INDEX,"label":out["label"],"state":"APPENDED","reason":"STATSNZ_RETAIL_GUARDED_APPEND","added":rep["added"]})
        return rows,{"status":"SOURCE_REPLAY","verified":1,"rows":[rep],"added":rep["added"]}
    except Exception as ex:return [],{"status":"BLOCKED_REVIEW","verified":0,"reason":str(ex)[:250],"rows":[]}
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    receipt=json.loads(a.receipt.read_text())
    try:payload=acquire(date.today())
    except Exception as ex:payload={"status":"SOURCE_UNAVAILABLE","reason":str(ex)[:250]}
    receipt["statsnz_retail_v1"]=payload
    a.receipt.write_text(json.dumps(receipt,sort_keys=True,indent=2))
    print("STATSNZ_RETAIL_ACQUISITION",json.dumps({k:v for k,v in payload.items() if k!="zip_b64"}))
if __name__=="__main__":main()
