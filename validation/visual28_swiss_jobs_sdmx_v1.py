"""Official FSO quarterly jobs: archived XLSX -> SDMX, reviewed vintage.
Preserve all original observations, not first-release PIT certification."""
import base64,copy,io
import xml.etree.ElementTree as ET
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from openpyxl import load_workbook
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,period,format_period,ending
from validation.visual28_eurostat_full_revision_v1 import fingerprint
ARCHIVE="https://dam-api.bfs.admin.ch/hub/api/dam/assets/36829770/master"
CURRENT="https://disseminate.stats.swiss/rest/data/CH1.BESTA,DF_BESTA_EMPL1,1.0.0/B-S...Q?dimensionAtObservation=AllDimensions&startPeriod=2016-Q1"
OLD="94c381416edae6e632e6d88499691d6a5485773be61bbbecfaf8af6061b06d64"
PIN_ARCHIVE="af786702ad6130cb09829b5c0ea91f29605ff9c8c2470604669893b7fefafc52"
PIN_CURRENT="9dcde3e73dbe9422edb48cae4f67e9fc186f043b15adf30d03e44e74847f8de6"
STATUS="FSO_JOBS_SDMX_VINTAGE_VERIFIED"
def pack(url):
    b,h=get(url);need(0<len(b)<=8_000_000 and sha(b)==h,"source bytes")
    return {"url":url,"sha":h,"b64":base64.b64encode(b).decode()}
def unpack(r,url):
    b=base64.b64decode(r["b64"],validate=True)
    need(r["url"]==url and 0<len(b)<=8_000_000 and sha(b)==r["sha"],"source integrity")
    return b
def acquire(cutoff):
    result={"cutoff":cutoff.isoformat()}
    for key,url in (("archive",ARCHIVE),("current",CURRENT)):
        try:result[key]=pack(url)
        except Exception as e:
            result["error"]=key+": "+str(e)[:210]
            break
    return result
def archived(r):
    b=unpack(r,ARCHIVE);need(r["sha"]==PIN_ARCHIVE,"archived edition")
    w=load_workbook(io.BytesIO(b),read_only=True,data_only=True)
    try:
        s=w["Seasonally adjusted total"]
        rows=list(s.iter_rows(min_row=6,max_row=9,max_col=144,values_only=True))
        need(rows[3][:3]==("B-S","5-96","Total"),"official aggregate")
        year=None;z={};roman={"I":1,"II":2,"III":3,"IV":4}
        for y,q,v in zip(rows[0][3:],rows[1][3:],rows[3][3:]):
            if y is not None:year=int(y)
            if q in roman and v is not None:
                k=f"{year}-Q{roman[q]}";need(k not in z,"unique historical quarter")
                z[k]=Decimal(str(v)).quantize(Decimal("1"),rounding=ROUND_HALF_UP)
        return z
    finally:w.close()
def published(r,cutoff):
    b=unpack(r,CURRENT);root=ET.fromstring(b)
    ns={"g":"http://www.sdmx.org/resources/sdmxml/schemas/v2_1/data/generic"}
    z={}
    for el in root.findall(".//g:Obs",ns):
        key={v.attrib["id"]:v.attrib["value"] for v in el.findall("g:ObsKey/g:Value",ns)}
        if tuple(key.get(k) for k in ("NOGA","OCCUPATION_RATE","SEX","FREQ"))!=("B-S","7","_T","Q"):continue
        k=key["TIME_PERIOD"];q=Decimal(el.find("g:ObsValue",ns).attrib["value"])
        need(k not in z and q.is_finite() and q==q.to_integral_value() and q>0 and ending(k,"Q")<=cutoff,"unique eligible quarterly job count")
        z[k]=q
    need(z,"no quarterly aggregate")
    return z
def promote(data,current,ev,linked):
    i=5;rows=[]
    try:
        need(not ev.get("error"),"official source acquisition: "+str(ev.get("error","")))
        s=current["macro"]["CHF"][i]
        need(data["macro"]["CHF"][i]==s and ("CHF",i) not in linked,"independent site row")
        sid="CH_EMPLOYMENT_history_value"
        need(s["source_series_id"]==s["engine_series_id"]==sid and s["label"]=="Occupazione" and s["frequency"]=="quarterly" and s["unit"] in ("Persons","Posti di lavoro"),"exact site row identity")
        def duplicate(obj):
            if isinstance(obj,dict):
                if "dates" in obj and sid in (obj.get("source_series_id"),obj.get("engine_series_id")):return True
                return any(duplicate(v) for v in obj.values())
            if isinstance(obj,list):return any(duplicate(v) for v in obj)
            return False
        need(not any(duplicate(v) for k,v in current.items() if k!="macro"),"separate engine view requires coordinated migration")
        a=history(s,"Q");prior=s.get("staging_update_receipt") or {}
        first=prior.get("status")!=STATUS
        old=a if first else history(prior["previous_site_history"],"Q")
        need(fingerprint(old)==OLD and len(old)==42,"protected baseline")
        av=archived(ev["archive"]);need(set(old)<=set(av),"complete archived coverage")
        diff={k:old[k]-av[k] for k in old if old[k]!=av[k]}
        need(diff=={"2016-Q1":Decimal(-1),"2023-Q3":Decimal(-1),"2024-Q1":Decimal(-1)},"reviewed archive rounding")
        v=published(ev["current"],date.fromisoformat(ev["cutoff"]))
        v={k:q for k,q in v.items() if k>=min(a)}
        need(set(a)<=set(v),"complete current coverage")
        delta={k:v[k] for k in a if a[k]!=v[k]};tail=sorted(set(v)-set(a))
        ordq=lambda k:int(k[:4])*4+int(k[-1])
        need(all(ordq(y)==ordq(x)+1 for x,y in zip([max(a)]+tail,tail)),"quarterly gap")
        if first:need(fingerprint(v)==PIN_CURRENT and len(delta)==42 and tail==["2026-Q3"],"reviewed transition vintage")
        else:need(not delta,"new historical revisions require review")
        if first or tail:
            out=copy.deepcopy(s)
            out["dates"] += [format_period(k,"Q",s["last_date"]) for k in tail]
            out["values"]=[float(v[period(k,"Q")]) for k in out["dates"]]
            out.update(last_value=out["values"][-1],last_date=out["dates"][-1],observation_count=len(out["dates"]),unit="Posti di lavoro")
            need(history(out,"Q")==v,"roundtrip")
            rec=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":49785410556,"first_release_PIT_certified":False,"definition":"Total jobs, seasonally adjusted, NOGA B-S (5-96), all sexes","previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","last_value","last_date","observation_count","unit")},"prior_receipt":s.get("staging_update_receipt")}
            rec.setdefault("events",[]).append({"as_of":ev["cutoff"],"archive_url":ARCHIVE,"archive_sha256":ev["archive"]["sha"],"source_url":CURRENT,"source_sha256":ev["current"]["sha"],"added":tail,"revised":{k:[str(a[k]),str(q)] for k,q in delta.items()}})
            out["staging_update_receipt"]=rec;data["macro"]["CHF"][i]=out
            rows.append({"currency":"CHF","site_index":i,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
        return rows,{"verified":1,"added":len(tail),"revised":len(delta),"rows":[{"i":i,"status":"VERIFIED","overlap":len(a),"latest":max(v)}]}
    except Exception as e:return [],{"verified":0,"added":0,"revised":0,"rows":[{"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250]}]}
