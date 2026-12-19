"""Six Eurostat residual series with dual-format full-history reconciliation. Original checkpoint retained; not PIT."""
import base64,copy,json
from datetime import date
from decimal import Decimal
from urllib.parse import urlencode
from unittest.mock import patch
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_reviewed_dec18_vintages_v1 import approved,preserve,REVIEW_RUN
from validation.visual28_eurostat_direct_bulk_v1 import identity,history,period,ending,format_period
from validation.visual28_eurostat_revision_crosscheck_v1 import extract
from validation.visual28_liquidity_batch_v1 import get
import validation.visual28_eurostat_direct_bulk_v1 as bulk
SPECS={int(k):v for k,v in json.loads("{\"1\":{\"i\":1,\"dataset\":\"sts_trtu_m\",\"key\":[\"M\",\"VOL_SLS\",\"G47\",\"SCA\",\"I21\",\"EA21\"],\"dims\":[\"freq\",\"indic_bt\",\"nace_r2\",\"s_adj\",\"unit\",\"geo\"],\"label\":\"Vendite al dettaglio reali\",\"unit\":\"Index 2021=100\",\"frequency\":\"monthly\",\"id\":\"EA_RETAIL_VOL_history_value\",\"engine\":\"EA_RETAIL_VOL_history_value\",\"source\":\"https://github.com/robybizkit77-blip/global-macro-fx-quant/blob/main/live_data/sections/MACRO_SERIES.json\",\"linked\":false,\"n\":84,\"old\":\"b4044d42088bb9589dd136f2cbe9ebf27c03e215b58a7a8ba90183c6f5eb4ff3\",\"current\":\"61bb1313a89cf8b89c549417804bb32d91126f51c00f2716dfd04f5b1151f8c9\",\"revised\":14,\"added\":1,\"tsv_sha\":\"8166bb1b5e2fcb61170cadceff0246813d77fb30fc32db47726665e373eecaf4\",\"json_sha\":\"440b44321626e8382f21b21f1fce057b2cf6529cd6be016828c695d1b97fd0fb\",\"flags\":{},\"examples\":[[\"2025-09\",\"103.6\",\"103.7\"],[\"2025-10\",\"103.9\",\"104.0\"],[\"2026-02\",\"103.9\",\"104.0\"]],\"publication\":false},\"6\":{\"i\":6,\"dataset\":\"namq_10_pe\",\"key\":[\"Q\",\"THS_PER\",\"SCA\",\"EMP_DC\",\"EA21\"],\"dims\":[\"freq\",\"unit\",\"s_adj\",\"na_item\",\"geo\"],\"label\":\"Occupazione\",\"unit\":\"Thousands of persons\",\"frequency\":\"quarterly\",\"id\":\"EA_EMPLOYMENT_history_value\",\"engine\":\"EA_EMPLOYMENT_history_value\",\"source\":\"https://github.com/robybizkit77-blip/global-macro-fx-quant/blob/main/live_data/sections/MACRO_SERIES.json\",\"linked\":false,\"n\":43,\"old\":\"e08ec1141c5b24f2cbde65db64a0808ae4757b6eae66b479c017462e22a11d76\",\"current\":\"6ebeaa18648728af5281630ff090317688435b4f3c17063d8d0a956863552aeb\",\"revised\":43,\"added\":0,\"tsv_sha\":\"6828127f2d65f4db67b5334b981fb8bd6b64e78e30165ad9ebf654cb3151eefa\",\"json_sha\":\"dd165b08e3f18e8f559c4587ae747535e0aab423774e8225079e2b65598fd76f\",\"flags\":{},\"examples\":[[\"2026-Q1\",\"176320.99\",\"176310.79\"],[\"2026-Q2\",\"176535.71\",\"176546.74\"],[\"2026-Q3\",\"176547.1\",\"176634.84\"]],\"publication\":false},\"29\":{\"i\":29,\"dataset\":\"prc_hpi_q\",\"key\":[\"Q\",\"TOTAL\",\"RCH_A\",\"EA21\"],\"dims\":[\"freq\",\"purchase\",\"unit\",\"geo\"],\"label\":\"Prezzi abitazioni · crescita annua\",\"unit\":\"Percent YoY\",\"frequency\":\"quarterly\",\"id\":null,\"engine\":null,\"source\":\"https://ec.europa.eu/eurostat/en/web/products-euro-indicators/w/2-01102026-bp\",\"linked\":false,\"n\":7,\"old\":\"fd9c4ac5b8c76adbda9fcf6e71014d7d0b245959ec1582db2b2a76dcb7bcf987\",\"current\":\"d1d8a854a47c6ccdba2f1642693174cca1a0b853f33acade163ddd290cb32961\",\"revised\":1,\"added\":0,\"tsv_sha\":\"a84bbc851a3b616397342436e68ddbc96f5f320952c70bba1809c8ef18b03490\",\"json_sha\":\"dbe10163c6528040e1466fa56e5ccb0d751f97544d46c31c615df67df3973647\",\"flags\":{},\"examples\":[[\"2025-Q1\",\"5.4\",\"5.5\"]],\"publication\":false},\"30\":{\"i\":30,\"dataset\":\"sts_copr_m\",\"key\":[\"M\",\"PRD\",\"F41\",\"CA\",\"PCH_SM\",\"EA21\"],\"dims\":[\"freq\",\"indic_bt\",\"nace_r2\",\"s_adj\",\"unit\",\"geo\"],\"label\":\"Produzione costruzione edifici · crescita annua (proxy)\",\"unit\":\"Percent YoY\",\"frequency\":\"monthly\",\"id\":null,\"engine\":null,\"source\":\"https://ec.europa.eu/eurostat/databrowser/view/sts_copr_m/default/table?lang=en\",\"linked\":false,\"n\":93,\"old\":\"4f27462f9481c17b22ee7b3592015d651b20b5d3fdf43ff333996257726b041e\",\"current\":\"4f27462f9481c17b22ee7b3592015d651b20b5d3fdf43ff333996257726b041e\",\"revised\":0,\"added\":0,\"tsv_sha\":\"f6831f2a3e65c4a54debd09e8cc50d673ef74a7a48342b25ad3222bbdd0aeb56\",\"json_sha\":\"f6acdf3771b0f2574dbf65ce589e793b228f9bd4a6ace4a648eee09621108a83\",\"flags\":{},\"examples\":[],\"publication\":false},\"45\":{\"i\":45,\"dataset\":\"nasq_10_ki\",\"key\":[\"Q\",\"PC\",\"SCA\",\"SRG_S14_S15\",\"S14_S15\",\"EA21\"],\"dims\":[\"freq\",\"unit\",\"s_adj\",\"na_item\",\"sector\",\"geo\"],\"label\":\"Tasso di risparmio famiglie\",\"unit\":\"%, SA\",\"frequency\":\"quarterly\",\"id\":\"EUROSTAT_NASQ_10_KI_SAVING\",\"engine\":null,\"source\":\"https://ec.europa.eu/eurostat/en/web/products-euro-indicators/w/2-28102026-ap\",\"linked\":false,\"n\":10,\"old\":\"aabd68a29b47f6d74b99a9dcd873bcdea4dadd753766061680f0fb4fda82f11f\",\"current\":\"780bdf1daa53a68bd9d624920fa40feb38fe1ed1a4be59f09a9182020e10df95\",\"revised\":9,\"added\":0,\"tsv_sha\":\"eeb237449a67bcc3407d43d134192e43848deee815f31e2259283c5f144fd704\",\"json_sha\":\"b165017662236738ad4e6d427a43b789a40af2ff401dd38022171fe5015fabaa\",\"flags\":{},\"examples\":[[\"2025-Q3\",\"14.7\",\"14.73\"],[\"2025-Q4\",\"14.3\",\"14.32\"],[\"2026-Q1\",\"14.4\",\"14.43\"]],\"publication\":false},\"46\":{\"i\":46,\"dataset\":\"nasq_10_ki\",\"key\":[\"Q\",\"PC\",\"SCA\",\"B6G_R_HAB_GR\",\"S14_S15\",\"EA21\"],\"dims\":[\"freq\",\"unit\",\"s_adj\",\"na_item\",\"sector\",\"geo\"],\"label\":\"Reddito disponibile reale pro capite QoQ\",\"unit\":\"% QoQ reale, SA\",\"frequency\":\"quarterly\",\"id\":\"EUROSTAT_NASQ_10_KI_REAL_INCOME\",\"engine\":null,\"source\":\"https://ec.europa.eu/eurostat/en/web/products-euro-indicators/w/2-28102026-ap\",\"linked\":false,\"n\":10,\"old\":\"0ab75f68facc03f8958fb521d9eef9b4ae70af5053dea83e9669d3520325cefc\",\"current\":\"f335beba1842f6f9e1da32015a043bbf518d4818703f1947bcc59a62d2564202\",\"revised\":9,\"added\":0,\"tsv_sha\":\"ceca1dd659480bdc9eac1d38b94ef3df4af4ed7f267a69c03ea36e032847a2e9\",\"json_sha\":\"f5ad23d606b6f3cae527b244836bc62db3d3467864e5fa6c756fbdee6173047e\",\"flags\":{},\"examples\":[[\"2025-Q4\",\"0.2\",\"0.16\"],[\"2026-Q1\",\"0.1\",\"-0.06\"],[\"2026-Q2\",\"0.1\",\"0.01\"]],\"publication\":false}}").items()}
STATUS="EUROSTAT_CORE_RESIDUAL_VERIFIED"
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
    key=tuple(p["key"]);f=key[0]
    need((s["label"],s["unit"],s["frequency"],s.get("source_series_id"),s.get("engine_series_id"),s["source_url"])==(p["label"],p["unit"],p["frequency"],p["id"],p["engine"],p["source"]),"pinned identity")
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
    need(dims==SPECS[i]["dims"],"exact dimension order")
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
    ev=receipt.get("eurostat_core_residual_v1") or {}
    if not ev:return [],{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"]);rows=[];reports=[]
    for i,p in SPECS.items():
        try:
            s=current["macro"]["EUR"][i]
            need(data["macro"]["EUR"][i]==s and ("EUR",i) not in linked,"independent row")
            f=p["key"][0]
            evidence=ev["rows"][str(i)];need(evidence["status"]=="ACQUIRED","source unavailable")
            a,v,flags,jv,url,h,ju,jh=source(s,i,evidence)
            v={k:q for k,q in v.items() if k>=min(a) and ending(k,f)<=cutoff}
            jv={k:q for k,q in jv.items() if k>=min(a) and ending(k,f)<=cutoff}
            need(v==jv,"dual official format mismatch")
            b={k:q for k,q in v.items() if k<=max(a)}
            need(set(a)==set(b),"complete period coverage")
            delta=[k for k in a if a[k]!=b[k]];tail=sorted(k for k in v if k>max(a))
            need(not any(set(flags[k].split())&{"b","d","u"} for k in delta+tail if k in flags),"definition/quality flags")
            prior=s.get("staging_update_receipt") or {}
            first=prior.get("status")!=STATUS
            dec18=False
            if delta and i==30:
                approved("eurostat_core_residual:30",a,v,{"tsv":h,"json":jh});dec18=True
            elif first:
                if p["revised"]:
                    need(fingerprint(a)==p["old"] and fingerprint(v)==p["current"] and len(a)==p["n"] and len(delta)==p["revised"] and len(tail)==p["added"],"reviewed edition fingerprints")
                else:
                    need(not delta and len(a)>=p["n"],"exact append-only history")
            else:
                preserved=prior["previous_site_history"]
                need((not p["revised"] or fingerprint(history(preserved,f))==p["old"]) and not delta,"active revision requires review")
            if (first and delta) or dec18 or tail:
                out=copy.deepcopy(s)
                out["dates"]+= [format_period(k,f,s["last_date"]) for k in tail]
                out["values"]=[float(v[period(k,f)]) for k in out["dates"]]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,f)==v,"numeric roundtrip")
                r=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":48870468001,"original_archive_bytes_verified":False,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
                if dec18:r.setdefault("reviewed_active_vintages",[]).append(preserve(s))
                r.setdefault("events",[]).append({"as_of":cutoff.isoformat(),"tsv_url":url,"tsv_sha256":h,"json_url":ju,"json_sha256":jh,"added":len(tail),"revised":len(delta),"flags":{k:flags[k] for k in delta+tail if k in flags}})
                out["staging_update_receipt"]=r
                data["macro"]["EUR"][i]=out
                rows.append({"currency":"EUR","site_index":i,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
