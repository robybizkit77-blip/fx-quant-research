"""BoE nominal spot curve: four reviewed maturities, atomic shared rates updates."""
import base64,copy,io,zipfile,urllib.request
from urllib.parse import urlparse
from datetime import date,datetime
from decimal import Decimal
from openpyxl import load_workbook
from validation.visual28_continuity_v1 import need,sha,same
from validation.visual28_daily_yields_residual_v1 import hist,append
SPECS={14:(10,"",True,302),15:(25,"",False,38),16:(2,"",True,302),17:(5,"%",False,69)}
ROOT="https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/"
ARCHIVES={"glcnominalddata.zip":None,"latest-yield-curve-data.zip":"GLC Nominal daily data current month.xlsx"}
TOL=Decimal("0.00005")
def member_names(z,archive,cutoff):
    if ARCHIVES[archive]:return [ARCHIVES[archive]]
    # Current reviewed site histories start in 2025, no earlier workbook needed.
    return [n for n in z.namelist() if n.startswith("GLC Nominal daily data_") and n.endswith(".xlsx") and ("2025" in n or str(cutoff.year) in n)]
def acquire(cutoff):
    rows={}
    for archive in ARCHIVES:
        try:
            u=ROOT+archive
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"FX Quant Research validation/1.0"}),timeout=90) as f:
                need(f.status==200 and urlparse(f.url).scheme=="https" and urlparse(f.url).hostname=="www.bankofengland.co.uk","official response")
                b=f.read(100_000_001)
            need(0<len(b)<=100_000_000,"bounded official archive")
            z=zipfile.ZipFile(io.BytesIO(b));names=member_names(z,archive,cutoff);need(names and len(names)==len(set(names)),"member inventory")
            ms={}
            for n in names:
                need(0<z.getinfo(n).file_size<=20_000_000,"bounded workbook")
                raw=z.read(n);ms[n]={"sha":sha(raw),"b64":base64.b64encode(raw).decode()}
            rows[archive]={"url":u,"sha":sha(b),"members":ms}
        except Exception as e:rows[archive]={"error":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def parse(ev,cutoff):
    sources={m:{} for m,_,_,_ in SPECS.values()}
    for archive in ARCHIVES:
        a=ev["rows"][archive];need(a["url"]==ROOT+archive and len(a["sha"])==64,"archive provenance")
        ms=a["members"];need(bool(ms),"member inventory")
        if ARCHIVES[archive]:need(list(ms)==[ARCHIVES[archive]],"latest member identity")
        else:need(all(n.startswith("GLC Nominal daily data_") and n.endswith(".xlsx") for n in ms),"archive member identity")
        for n,r in ms.items():
            b=base64.b64decode(r["b64"],validate=True);need(sha(b)==r["sha"] and 0<len(b)<=20_000_000,"member digest")
            w=load_workbook(io.BytesIO(b),read_only=True,data_only=True)
            try:
                t=w["4. spot curve"];need(t.cell(1,2).value=="UK nominal spot curve","nominal curve identity")
                hdr=list(t.iter_rows(min_row=4,max_row=4,values_only=True))[0];need(hdr[0]=="years:","maturity unit")
                cols={m:hdr.index(m) for m in sources};seen=set()
                for row in t.iter_rows(min_row=5,values_only=True):
                    if not isinstance(row[0],datetime):continue
                    k=row[0].date().isoformat();need(k not in seen and row[0].date()<=cutoff,"unique nonfuture date");seen.add(k)
                    for m,j in cols.items():
                        if not isinstance(row[j],(int,float)):continue
                        v=Decimal(str(row[j]));need(v.is_finite(),"finite yield")
                        old=sources[m].get(k);need(old is None or abs(old-v)<=Decimal("0.00000001"),"overlapping official archives disagree")
                        sources[m][k]=v
            finally:w.close()
    return sources
def promote(data,current,receipt,linked,regs):
    ev=receipt.get("uk_nominal_yields_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    try:
        cutoff=date.fromisoformat(ev["cutoff"]);sources=parse(ev,cutoff)
    except Exception as e:return rows,{"verified":0,"added":0,"rows":[{"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0} for i in SPECS]}
    for i,(m,unit,is_linked,n) in SPECS.items():
        try:
            s=current["macro"]["GBP"][i]
            need(s==data["macro"]["GBP"][i] and s["label"]==f"Rendimento {m}Y" and s["engine_series_id"]==f"GBP_RATES_2016_2026_{m}Y" and s["unit"]==unit and s["frequency"]=="daily","site identity")
            need((("GBP",i) in linked)==is_linked,"shared scope")
            a=hist(s);z=sources[m];b={k:v for k,v in z.items() if min(a)<=k<=max(a)}
            need(len(a)>=n and set(a)<=set(b) and all(abs(a[k]-b[k])<=TOL for k in a),"complete precision-matched overlap: missing="+str(sorted(set(a)-set(b)))[:200])
            gaps=sorted(set(b)-set(a))
            # Preserve the reviewed stored calendar; separately record additional historical source sessions.
            need(not gaps or is_linked,"unreviewed internal source dates for unlinked maturity")
            tail=sorted((k,v) for k,v in z.items() if k>max(a));refs=[r for r in regs if r["c"]=="GBP" and r["label"]==s["label"] and same(s,r["macro_identity"])]
            need(len(refs)==int(is_linked),"registered view count");views=[]
            for ref in refs:
                sec,k=ref["section"],ref["k"];old=current[sec]["GBP"][k]
                need(sec=="rates" and same(old,ref["view_identity"]) and data[sec]["GBP"][k]==old,"view identity")
                h=hist(old);need(max(h)==max(a) and h=={k:v for k,v in a.items() if min(h)<=k<=max(h)},"view overlap")
                views.append((sec,k,append(old,tail)))
            if tail:
                out=append(s,tail);out["staging_update_receipt"]={"status":"UK_NOMINAL_YIELDS_VERIFIED","source_url":ROOT+"glcnominalddata.zip","source_sha256":ev["rows"]["glcnominalddata.zip"]["sha"],"latest_sha256":ev["rows"]["latest-yield-curve-data.zip"]["sha"],"as_of":ev["cutoff"],"added":len(tail),"overlap_tolerance":"0.00005 percentage points; preserve stored values","historical_source_dates_not_in_stored_calendar":gaps,"first_release_PIT_certified":False}
                data["macro"]["GBP"][i]=out
                for sec,k,v in views:data[sec]["GBP"][k]=v
                rows.append({"currency":"GBP","site_index":i,"label":s["label"],"state":"APPENDED","reason":"UK_NOMINAL_YIELDS_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"historical_source_dates_not_in_stored_calendar":gaps,"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
