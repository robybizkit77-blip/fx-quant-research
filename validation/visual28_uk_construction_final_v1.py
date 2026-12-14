"""Reviewed ONS construction new orders: current revised vintage, previous history retained."""
import base64,copy,io,re
from datetime import date,datetime
from decimal import Decimal
from openpyxl import load_workbook
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period,period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
from validation.visual28_liquidity_batch_v1 import get
SPECS={38}
URL="https://www.ons.gov.uk/file?uri=/businessindustryandtrade/constructionindustry/datasets/newordersintheconstructionindustry/current/bulletindataset7.xlsx"
OLD="6b27a51374db1d52556f4faeedb8029c34efad138b04de07872bc4adcf8f7daa"
CURRENT="616f39787bbd349908ac7c1b59bf2b5d7901a8261e7db37b5f335342086b2834"
STATUS="UK_CONSTRUCTION_REVIEWED_CURRENT_VINTAGE"
def acquire(cutoff):
    try:
        b,h=get(URL);need(sha(b)==h and 0<len(b)<=20000000,"source digest")
        return {"cutoff":cutoff.isoformat(),"url":URL,"sha":h,"b64":base64.b64encode(b).decode()}
    except Exception as e:return {"error":str(e)[:250]}
def promote(d,current,receipt,linked):
    ev=receipt.get("uk_construction_final_v1") or {};i=38
    if not ev:return [],{"verified":0,"added":0,"revised":0,"rows":[]}
    try:
        cutoff=date.fromisoformat(ev["cutoff"]);s=current["macro"]["GBP"][i]
        need(s==d["macro"]["GBP"][i] and ("GBP",i) not in linked and s["source_series_id"]=="ONS_GB_CONSTRUCTION_NEW_ORDERS_QOQ" and s["unit"]=="% QoQ" and s["frequency"]=="quarterly","site identity")
        b=base64.b64decode(ev["b64"],validate=True);need(ev["url"]==URL and sha(b)==ev["sha"] and 0<len(b)<=20000000,"source digest")
        w=load_workbook(io.BytesIO(b),read_only=True,data_only=True)
        try:
            cover=w["Cover Sheet"];need(cover.cell(4,1).value=="Coverage:" and cover.cell(4,2).value=="Great Britain" and cover.cell(7,1).value=="Frequency of release:" and cover.cell(7,2).value=="Quarterly","publisher scope")
            rd=datetime.strptime(cover.cell(5,2).value,"%d %B %Y").date();need(rd<=cutoff,"publication chronology")
            t=w["Table 8"];need(t.cell(1,1).value=="Table 8: New Orders for construction: volume seasonally adjusted growth rates, period on period, by main contractor, by sector, constant prices" and t.cell(5,1).value=="%" and t.cell(6,10).value=="All new work","table definition")
            a=history(s,"Q");z={}
            for r in t.iter_rows(min_row=7,max_col=10,values_only=True):
                m=re.fullmatch(r"(Jan to Mar|Apr to Jun|Jul to Sep|Oct to Dec) (\d{4})",str(r[0]))
                if m and isinstance(r[9],(int,float)):
                    k=f"{m[2]}-Q{['Jan to Mar','Apr to Jun','Jul to Sep','Oct to Dec'].index(m[1])+1}"
                    if k>=min(a) and ending(k,"Q")<=cutoff:
                        q=Decimal(str(r[9]))*100;need(k not in z and q.is_finite(),"quarter identity");z[k]=q
        finally:w.close()
        need(set(a)=={k for k in z if k<=max(a)},"complete overlap")
        delta=[k for k in a if a[k]!=z[k]];tail=sorted(k for k in z if k>max(a));prior=s.get("staging_update_receipt") or {}
        if delta:need(prior.get("status")!=STATUS and fingerprint(a)==OLD and fingerprint(z)==CURRENT and len(delta)==20 and not tail and rd.isoformat()=="2026-12-11","only reviewed December revision")
        if prior.get("status")==STATUS:need(fingerprint(history(prior["previous_site_history"],"Q"))==OLD,"previous vintage retained")
        ordinal=lambda k:int(k[:4])*4+int(k[-1]);need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"quarter continuity")
        rows=[]
        if delta or tail:
            out=copy.deepcopy(s);out["dates"] += [format_period(k,"Q",s["last_date"]) for k in tail];out["values"]=[float(z[period(k,"Q")]) for k in out["dates"]]
            out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,"Q")==z,"history roundtrip")
            rec=copy.deepcopy(prior) if prior.get("status")==STATUS else {"status":STATUS,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","last_date","last_value","observation_count")},"first_release_PIT_certified":False,"prior_staging_update_receipt":s.get("staging_update_receipt")}
            rec.setdefault("events",[]).append({"as_of":ev["cutoff"],"source_url":URL,"source_sha256":ev["sha"],"release_date":rd.isoformat(),"added":len(tail),"revised":len(delta)})
            out["staging_update_receipt"]=rec;d["macro"]["GBP"][i]=out
            rows.append({"currency":"GBP","site_index":i,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
        return rows,{"verified":1,"added":len(tail),"revised":len(delta),"rows":[{"i":i,"status":"VERIFIED" if delta or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(z)}]}
    except Exception as e:return [],{"verified":0,"added":0,"revised":0,"rows":[{"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250]}]}
