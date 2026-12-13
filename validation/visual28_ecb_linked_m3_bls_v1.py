"""Exact recurring ECB M3 and enterprise credit standards, with atomic linked views."""
import base64,copy,csv,io
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha,same
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
SPECS=[
 {"i":9,"f":"Q","n":44,"label":"BLS — standard credito imprese","unit":"Net percentage","engine":"EA_BLS_CREDIT_STANDARDS_ENTERPRISES_history_value","view":"conditions","key":"BLS.Q.U2.ALL.O.E.Z.B3.ST.S.WFNET","start":"2014-Q1","title":"Credit standards-Overall-Enterprise","description":"Backward looking three months - domain of Credit standards Loan supply","publisher_unit":"PC","mult":"0"},
 {"i":14,"f":"M","n":130,"label":"M3","unit":"","engine":"EA_M3_history_value","view":"money","key":"BSI.M.U2.Y.V.M30.X.1.U2.2300.Z01.E","start":"2014-01","title":"Monetary aggregate M3, Stocks","description":"Outstanding amounts at the end of the period (stocks)","publisher_unit":"EUR","mult":"6"}]
def url(p):
    return "https://data-api.ecb.europa.eu/service/data/"+p["key"].replace(".","/",1)+"?format=csvdata&startPeriod="+p["start"]
def acquire(cutoff):
    rows={}
    for p in SPECS:
        try:
            b,h=get(url(p));need(0<len(b)<=4_000_000 and sha(b)==h,"source digest")
            rows[str(p["i"])]={"sha":h,"b64":base64.b64encode(b).decode()}
        except Exception as e:rows[str(p["i"])]={"error":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def hist(s,f):
    return history(dict(s,observation_count=len(s["dates"])),f)
def append(s,f,z,tail):
    out=copy.deepcopy(s);out["dates"] += [format_period(k,f,s["last_date"]) for k in tail]
    out["values"] += [float(z[k]) for k in tail];out.update(last_date=out["dates"][-1],last_value=out["values"][-1])
    if "observation_count" in s:out["observation_count"]=len(out["dates"])
    need(hist(out,f)==hist(s,f)|{k:z[k] for k in tail},"precision roundtrip")
    return out
def promote(d,current,receipt,linked,regs):
    ev=receipt.get("ecb_linked_m3_bls_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for p in SPECS:
        i,f=p["i"],p["f"]
        try:
            s=current["macro"]["EUR"][i];need(d["macro"]["EUR"][i]==s and ("EUR",i) in linked,"linked scope")
            need((s["label"],s["unit"],s["frequency"],s["engine_series_id"])==(p["label"],p["unit"],{"M":"monthly","Q":"quarterly"}[f],p["engine"]),"site identity")
            refs=[r for r in regs if r["c"]=="EUR" and r["label"]==p["label"] and same(s,r["macro_identity"])]
            need(len(refs)==1 and refs[0]["section"]=="liq" and refs[0]["k"]==p["view"],"pinned registry")
            old=current["liq"]["EUR"][p["view"]];need(same(old,refs[0]["view_identity"]) and d["liq"]["EUR"][p["view"]]==old,"view identity")
            a=hist(s,f);v=hist(old,f);need(a==v and s["dates"]==old["dates"],"complete linked history")
            r=ev["rows"][str(i)];b=base64.b64decode(r["b64"],validate=True);need(0<len(b)<=4_000_000 and sha(b)==r["sha"],"receipt digest")
            z={}
            for row in csv.DictReader(io.StringIO(b.decode("utf-8-sig"))):
                need(row["KEY"]==p["key"] and row["UNIT"]==p["publisher_unit"] and row["UNIT_MULT"]==p["mult"] and row["FREQ"]==f and row["TITLE"]==p["title"] and p["description"] in row["TITLE_COMPL"],"publisher identity")
                if not row["OBS_VALUE"]:continue
                k=row["TIME_PERIOD"]
                if f=="Q":
                    y,q=int(k[:4]),int(k[-1]);need(k==f"{y}-Q{q}" and 1<=q<=4,"quarter identity")
                    if date(y,(q-1)*3+1,1)>cutoff:continue
                    k=f"{y-1 if q==1 else y}-Q{4 if q==1 else q-1}"
                if ending(k,f)>cutoff:continue
                val=Decimal(row["OBS_VALUE"]);need(val.is_finite() and k not in z,"unique finite period");z[k]=val
            need(len(a)>=p["n"] and a=={k:val for k,val in z.items() if min(a)<=k<=max(a)},"full exact archive overlap")
            tail=sorted(k for k in z if k>max(a));ordinal=lambda k:int(k[:4])*(4 if f=="Q" else 12)+int(k[-1:] if f=="Q" else k[-2:])
            need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"period continuity")
            if tail:
                out=append(s,f,z,tail);view=append(old,f,z,tail)
                need(out["dates"]==view["dates"] and out["values"]==view["values"],"atomic linked values")
                out["staging_update_receipt"]={"status":"ECB_LINKED_M3_BLS_EXACT","source_url":url(p),"source_sha256":r["sha"],"source_series_id":p["key"],"reference_quarter_offset":-1 if f=="Q" else 0,"first_release_PIT_certified":False,"added":len(tail),"observed_as_of":ev["cutoff"]}
                d["macro"]["EUR"][i]=out;d["liq"]["EUR"][p["view"]]=view
                rows.append({"currency":"EUR","site_index":i,"label":p["label"],"state":"APPENDED","reason":"ECB_LINKED_M3_BLS_EXACT","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"].startswith("VERIFIED") for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
