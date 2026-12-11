"""Seven reviewed Eurostat full revisions. Preserve old checkpoint histories.
Dual publisher formats, pinned first migration, exact append-only subsequent editions.
Not a point-in-time archive certification."""
import base64,copy,json
from datetime import date
from decimal import Decimal
from urllib.parse import urlencode
from unittest.mock import patch
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_eurostat_direct_bulk_v1 import identity,history,period,ending,format_period
from validation.visual28_eurostat_revision_crosscheck_v1 import extract
from validation.visual28_liquidity_batch_v1 import get
import validation.visual28_eurostat_direct_bulk_v1 as bulk
SPECS={int(k):v for k,v in json.loads("{\"71\":{\"label\":\"PIL reale EA21 · livello\",\"dataset\":\"namq_10_gdp\",\"key\":[\"Q\",\"CLV20_MEUR\",\"SCA\",\"B1GQ\",\"EA21\"],\"old\":\"55d297a3838f506cb28f8aad7c34465e7fe5bf8ad6b41c61774e6523b84f0694\",\"current\":\"6d7be2aab3df27a86184aa80dad4c74d878b510b06f208d3f88ce81f96c77295\",\"n\":127,\"revised\":127,\"added\":0,\"archive\":\"c6185bf9fa02436890655b88ed68f7f5e62efe064d35842bc34f5f0b5517aa5a\"},\"74\":{\"label\":\"Consumi reali famiglie e NPISH EA21 · livello\",\"dataset\":\"namq_10_gdp\",\"key\":[\"Q\",\"CLV20_MEUR\",\"SCA\",\"P31_S14_S15\",\"EA21\"],\"old\":\"75e26a9f013abd81dec16589fac743f11d23da6cad5575404ab9201a12b10b51\",\"current\":\"de1f9f8660d0a3b9eb492d9def576abe736271e8fa23c040c987ce3c3676de62\",\"n\":126,\"revised\":126,\"added\":1,\"archive\":\"c6185bf9fa02436890655b88ed68f7f5e62efe064d35842bc34f5f0b5517aa5a\"},\"108\":{\"label\":\"Ore lavorate totali · EA21\",\"dataset\":\"namq_10_a10_e\",\"key\":[\"Q\",\"THS_HW\",\"TOTAL\",\"SCA\",\"EMP_DC\",\"EA21\"],\"old\":\"c8571116c7f18d2a3ce2ef2adc578b74784d021cfa1f12e3e3791ce398350eac\",\"current\":\"a088b1337fcef59c2e1ef7646c449f215775300b1220e93c1c17b9036b901bf2\",\"n\":126,\"revised\":126,\"added\":1,\"archive\":\"8d63ef00d4aa6aadc1da72f1f26aecb08b27d222531cf7bba31c0cc72be9f105\"},\"109\":{\"label\":\"Ore lavorate dipendenti · EA21\",\"dataset\":\"namq_10_a10_e\",\"key\":[\"Q\",\"THS_HW\",\"TOTAL\",\"SCA\",\"SAL_DC\",\"EA21\"],\"old\":\"36de5d83452797382e0cb09d55e062265478ac00aad4df5f34cfdfa72c61bda5\",\"current\":\"21298b2e5a94272c09ead1b6408dbd84858c0b7f757a1b03c75212380d87d302\",\"n\":126,\"revised\":126,\"added\":1,\"archive\":\"8d63ef00d4aa6aadc1da72f1f26aecb08b27d222531cf7bba31c0cc72be9f105\"},\"110\":{\"label\":\"Occupazione conti nazionali · EA21\",\"dataset\":\"namq_10_a10_e\",\"key\":[\"Q\",\"THS_PER\",\"TOTAL\",\"SCA\",\"EMP_DC\",\"EA21\"],\"old\":\"945d5131a2487ed52da2a783f09787c5778d00009385b578c57cc94c0687b55e\",\"current\":\"1d5efd96ba9c416e12ab5c23c7f893dc0c767b779fdf88530c41850db08db717\",\"n\":127,\"revised\":127,\"added\":0,\"archive\":\"8d63ef00d4aa6aadc1da72f1f26aecb08b27d222531cf7bba31c0cc72be9f105\"},\"111\":{\"label\":\"Occupati dipendenti · EA21\",\"dataset\":\"namq_10_a10_e\",\"key\":[\"Q\",\"THS_PER\",\"TOTAL\",\"SCA\",\"SAL_DC\",\"EA21\"],\"old\":\"37917488d43ef6fb3016602d5bc37026cf40482d094ce615c2d98ed050c02e6c\",\"current\":\"a4792450c329e5c5c53f6df2e068d7e481b0467a745de1f8c217a384b048a4af\",\"n\":126,\"revised\":126,\"added\":1,\"archive\":\"8d63ef00d4aa6aadc1da72f1f26aecb08b27d222531cf7bba31c0cc72be9f105\"},\"112\":{\"label\":\"Occupati autonomi · EA21\",\"dataset\":\"namq_10_a10_e\",\"key\":[\"Q\",\"THS_PER\",\"TOTAL\",\"SCA\",\"SELF_DC\",\"EA21\"],\"old\":\"0c8ac14f3e25c3087222e070771212d881edbc40fd4f3e9fed78b80e9e96765a\",\"current\":\"0d397ed08e4cc9fddcb01ca1699e0403187678f2780303b12a9a1fe9b1bcfbf8\",\"n\":126,\"revised\":126,\"added\":1,\"archive\":\"8d63ef00d4aa6aadc1da72f1f26aecb08b27d222531cf7bba31c0cc72be9f105\"}}").items()}
STATUS="EUROSTAT_FULL_REVISION_VERIFIED"
LIMIT=2_000_000
def fingerprint(m):
    return sha(json.dumps([[k,str(m[k])] for k in sorted(m)],separators=(",",":")).encode())
def pack(raw,h):
    need(0<len(raw)<=LIMIT and sha(raw)==h,"source bytes")
    return {"sha":h,"b64":base64.b64encode(raw).decode()}
def unpack(p):
    b=base64.b64decode(p["b64"],validate=True)
    need(0<len(b)<=LIMIT and sha(b)==p["sha"],"source digest")
    return b,p["sha"]
def task(s,i):
    p=SPECS[i]
    key,f,factor=identity(s,"EUR",p["dataset"])
    need(list(key)==p["key"] and f=="Q" and factor==1 and s["label"]==p["label"] and s["current_vintage_provenance"]["file_sha256"]==p["archive"],"pinned identity")
    a=history(s,f)
    return (p["dataset"],[key],int(min(a)[:4])),a
def source(s,i,ev=None):
    task0,a=task(s,i)
    captured={}
    def grab(url):
        need(url.startswith("https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/"),"TSV host")
        if ev is None:
            b,h=get(url);captured[url]=pack(b,h);return b,h
        return unpack(ev["tsv"][url])
    with patch.object(bulk,"get",grab):
        _,res,err=bulk.fetch(task0)
    need(res is not None,err or "TSV unavailable")
    rows,h,url,dims=res;key=task0[1][0];v,flags=rows[key]
    filters=dict(zip(dims,key))
    ju="https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"+task0[0]+"?"+urlencode({"lang":"EN","sinceTimePeriod":min(a),**filters})
    if ev is None:
        b,jh=get(ju)
        return {"tsv":captured,"json_url":ju,"json":pack(b,jh)}
    need(ev["json_url"]==ju and set(ev["tsv"])=={url},"source URL identity")
    b,jh=unpack(ev["json"])
    return a,v,flags,extract(json.loads(b,parse_float=Decimal),filters),url,h,ju,jh
def acquire(data,cutoff):
    rows={}
    for i in SPECS:
        try:rows[str(i)]={"status":"ACQUIRED",**source(data["macro"]["EUR"][i],i)}
        except Exception as e:rows[str(i)]={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def promote(data,current,receipt,linked):
    ev=receipt.get("eurostat_full_revision_v1") or {}
    if not ev:return [],{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"]);rows=[];reports=[]
    for i,p in SPECS.items():
        try:
            s=current["macro"]["EUR"][i]
            need(data["macro"]["EUR"][i]==s and ("EUR",i) not in linked and not s.get("engine_series_id"),"independent row")
            evidence=ev["rows"][str(i)];need(evidence["status"]=="ACQUIRED","source unavailable")
            a,v,flags,jv,url,h,ju,jh=source(s,i,evidence)
            v={k:q for k,q in v.items() if k>=min(a) and ending(k,"Q")<=cutoff}
            jv={k:q for k,q in jv.items() if k>=min(a) and ending(k,"Q")<=cutoff}
            need(v==jv,"dual official format mismatch")
            b={k:q for k,q in v.items() if k<=max(a)}
            need(set(a)==set(b),"complete period coverage")
            delta=[k for k in a if a[k]!=b[k]];tail=sorted(k for k in v if k>max(a))
            need(not any(set(flags[k].split())&{"b","d","u"} for k in delta+tail if k in flags),"definition/quality flags")
            prior=s.get("staging_update_receipt") or {}
            first=prior.get("status")!=STATUS
            if first:
                need(fingerprint(a)==p["old"] and fingerprint(v)==p["current"] and len(a)==p["n"] and len(delta)==p["revised"] and len(tail)==p["added"],"reviewed edition fingerprints")
            else:
                preserved=prior["previous_site_history"]
                need(fingerprint(history(preserved,"Q"))==p["old"] and not delta,"active revision requires review")
            if first or tail:
                out=copy.deepcopy(s)
                out["dates"]+= [format_period(k,"Q",s["last_date"]) for k in tail]
                out["values"]=[float(v[period(k,"Q")]) for k in out["dates"]]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,"Q")==v,"numeric roundtrip")
                r=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":48799883414,"original_archive_bytes_verified":False,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
                r.setdefault("events",[]).append({"as_of":cutoff.isoformat(),"tsv_url":url,"tsv_sha256":h,"json_url":ju,"json_sha256":jh,"added":len(tail),"revised":len(delta),"flags":{k:flags[k] for k in delta+tail if k in flags}})
                out["staging_update_receipt"]=r
                data["macro"]["EUR"][i]=out
                rows.append({"currency":"EUR","site_index":i,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
