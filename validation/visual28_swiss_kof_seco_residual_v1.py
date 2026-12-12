"""KOF and SECO exact archived series; never replace existing observations."""
import base64,copy,csv,io,zipfile,xml.etree.ElementTree as ET,re
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,period,format_period
KOF="https://tsdb-api.kof.ethz.ch/v2/ts?keys="
SECO="https://scheduler.swissdatas.ch/scheduled/ks-exp-seco.csv"
SPECS=[
(33,"KOF_ECONOMIC_BAROMETER","ch.kof.barometer","M","Punti indice"),
(34,"KOF_EMPLOYMENT_INDICATOR","ch.kof.ie.retro.ch_total.ind.d11","Q","Punti indice"),
(83,"ch.kof.ie.retro.ch_total.ass.d11","ch.kof.ie.retro.ch_total.ass.d11","Q","Saldo %"),
(35,"KOF_EMPLOYMENT_EXPECTATIONS","ch.kof.ie.retro.ch_total.exp.d11","Q","Saldo %"),
(48,"ks_s22_1_price_exp_med_m","ks_s22_1_price_exp_med_m","M","%"),
(49,"ks_s23_1_price_exp_5_med_m","ks_s23_1_price_exp_5_med_m","M","%")]
URLS=[KOF+SPECS[0][2]+"&mime=xlsx&access_type=public",KOF+",".join(p[2] for p in SPECS[1:4])+"&mime=xlsx&access_type=public",SECO]
def acquire(d,cutoff):
    rows={}
    for u in URLS:
        try:
            b,h=get(u);need(0<len(b)<=4_000_000 and sha(b)==h,"source digest")
            rows[u]={"sha":h,"b64":base64.b64encode(b).decode()}
        except Exception as e:rows[u]={"error":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def workbook(b):
    ns={"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        need(sum(x.file_size for x in z.infolist())<=16_000_000,"expanded workbook limit")
        ss=["".join(x.itertext()) for x in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si",ns)] if "xl/sharedStrings.xml" in z.namelist() else []
        root=ET.fromstring(z.read("xl/worksheets/sheet1.xml"));rr=[]
        for row in root.findall(".//m:sheetData/m:row",ns):
            out={}
            for cell in row.findall("m:c",ns):
                v=cell.find("m:v",ns);inline=cell.find("m:is",ns)
                x=v.text if v is not None else "".join(inline.itertext()) if inline is not None else ""
                if cell.get("t")=="s":x=ss[int(x)]
                if x:out[re.sub(r"\d+$","",cell.get("r"))]=x
            rr.append(out)
    return rr
def parse(b,key,f,i,cutoff):
    z={}
    if i<48 or i==83:
        rr=workbook(b);headers=[j for j,row in enumerate(rr[:15]) if row.get("A")=="date" and key in row.values()]
        need(len(headers)==1,"KOF header");j=headers[0];cols=[k for k,v in rr[j].items() if v==key];need(len(cols)==1,"KOF identity")
        pairs=[(r.get("A"),r.get(cols[0])) for r in rr[j+1:] if r.get(cols[0]) not in (None,"")]
    else:
        r=csv.DictReader(io.StringIO(b.decode("utf-8-sig")));need(r.fieldnames==["structure","type","seas_adj","date","value"],"SECO schema")
        pairs=[]
        for row in r:
            if row["structure"]!=key:continue
            need(row["type"]=="med" and row["seas_adj"]=="na","SECO median identity")
            if row["value"] not in ("","NA"):pairs.append((row["date"],row["value"]))
    for day,val in pairs:
        dt=date.fromisoformat(day);need(dt.day==1 and (f!="Q" or dt.month in (1,4,7,10)),"period anchor")
        if dt>cutoff:continue
        k=period(day,f);q=Decimal(val);need(q.is_finite() and k not in z,"unique finite period")
        z[k]=q.quantize(Decimal("0.1"),rounding=ROUND_HALF_UP) if i==33 else q
    need(z,"empty series");return z
def ordinal(k,f):return int(k[:4])*(4 if f=="Q" else 12)+int(k[-1] if f=="Q" else k[5:7])
def promote(d,current,receipt,linked):
    ev=receipt.get("swiss_kof_seco_residual_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for i,ident,key,f,unit in SPECS:
        try:
            s=current["macro"]["CHF"][i];need(d["macro"]["CHF"][i]==s and ("CHF",i) not in linked,"independent scope")
            need(s["source_series_id"]==ident and s["unit"]==unit and s["frequency"]==("monthly" if f=="M" else "quarterly") and s.get("context_only") is True,"site identity")
            u=URLS[0 if i==33 else 2 if i in (48,49) else 1]
            r=ev["rows"][u];b=base64.b64decode(r["b64"],validate=True);need(0<len(b)<=4_000_000 and sha(b)==r["sha"],"receipt digest")
            old=history(s,f);z=parse(b,key,f,i,cutoff);overlap={k:v for k,v in z.items() if min(old)<=k<=max(old)}
            need(set(old)==set(overlap),"complete overlap")
            tol=Decimal("1e-14") if i in (48,49) else Decimal(0)
            need(all(abs(old[k]-overlap[k])<=tol for k in old),"historical revision requires review")
            tail=sorted(k for k in z if k>max(old));need(all(ordinal(b0,f)-ordinal(a0,f)==1 for a0,b0 in zip([max(old)]+tail,tail)),"period continuity")
            if tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,f,s["last_date"]) for k in tail];out["values"] += [float(z[k]) for k in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                h=history(out,f);need(all(h[k]==old[k] for k in old),"old history preserved");need(all(abs(h[k]-z[k])<=Decimal("1e-14") for k in tail),"numeric roundtrip")
                out["staging_update_receipt"]={"status":"SWISS_KOF_SECO_RESIDUAL_VERIFIED","source_url":u,"source_sha256":r["sha"],"source_series_id":key,"as_of":cutoff.isoformat(),"added":len(tail),"first_release_PIT_certified":False}
                d["macro"]["CHF"][i]=out;rows.append({"currency":"CHF","site_index":i,"label":s["label"],"state":"APPENDED","reason":"SWISS_KOF_SECO_RESIDUAL_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(old),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
