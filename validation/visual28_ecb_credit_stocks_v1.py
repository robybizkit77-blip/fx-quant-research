"""Reviewed ECB credit stocks and rounded adjusted housing loan growth; guarded linked updates."""
import base64,copy,csv,io
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from validation.visual28_continuity_v1 import need,sha,same
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
SPECS=[
 {"i":11,"label":"Prestiti imprese","unit":"","engine":"EA_NFC_LOANS_history_value","key":"BSI.M.U2.N.U.A20.A.1.U2.2240.Z01.E","start":"2016-01","title":"Loans to euro area NFCs granted by MFIs, Stocks","description":"Outstanding amounts at the end of the period (stocks)","publisher_unit":"EUR","mult":"6","n":130,"old":"0de77a915d0811ef098a0ad6622909cf884ab345822b40a614625e8bcdfe8d4d","current":"50b3de7e456e090ffeaa3e67a33ec166c90f1f6fe150b0b35b511d34f8a0b991","digest":"4603dc54165de38ffda57d4f38f645f676e1b487d1ae133b1943478e67036954","view":"credit"},
 {"i":28,"label":"Prestiti per acquisto abitazioni · crescita annua","unit":"Percent","key":"BSI.M.U2.Y.U.A22T.A.I.U2.2250.Z01.A","start":"2025-10","title":"Adjusted loans, lending for house purchase to euro area households granted by MFIs, Annual growth rate","description":"Annual growth rate, data Working day and seasonally adjusted","publisher_unit":"PCCH","mult":"0","n":13}]
STATUS="ECB_CREDIT_STOCKS_REVIEWED"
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
def hist(s):return history(dict(s,observation_count=len(s["dates"])),"M")
def promote(d,current,receipt,linked,regs):
    ev=receipt.get("ecb_credit_stocks_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for p in SPECS:
        i=p["i"]
        try:
            s=current["macro"]["EUR"][i];need(d["macro"]["EUR"][i]==s,"unmodified input")
            need((s["label"],s["unit"],s["frequency"])==(p["label"],p["unit"],"monthly"),"site identity")
            a=hist(s);need(len(a)>=p["n"] and min(a)==p["start"],"canonical window")
            oldview=None
            if i==11:
                need(s.get("engine_series_id")==p["engine"] and ("EUR",i) in linked,"engine identity")
                refs=[r for r in regs if r["c"]=="EUR" and r["label"]==p["label"] and same(s,r["macro_identity"])]
                need(len(refs)==1 and refs[0]["section"]=="liq" and refs[0]["k"]=="credit","registry")
                oldview=current["liq"]["EUR"]["credit"];need(same(oldview,refs[0]["view_identity"]) and d["liq"]["EUR"]["credit"]==oldview and hist(oldview)==a and oldview["dates"]==s["dates"],"complete linked history")
            else:
                need(("EUR",i) not in linked and "Monetary developments" in s["source_name"],"independent adjusted housing definition")
            r=ev["rows"][str(i)];need("error" not in r,"source unavailable: "+str(r.get("error",""))[:200]);b=base64.b64decode(r["b64"],validate=True);need(0<len(b)<=4_000_000 and sha(b)==r["sha"],"receipt digest")
            raw={}
            for x in csv.DictReader(io.StringIO(b.decode("utf-8-sig"))):
                need(x["KEY"]==p["key"] and x["UNIT"]==p["publisher_unit"] and x["UNIT_MULT"]==p["mult"] and x["FREQ"]=="M" and x["TITLE"]==p["title"] and p["description"] in x["TITLE_COMPL"],"publisher identity")
                if not x["OBS_VALUE"]:continue
                k=x["TIME_PERIOD"]
                if ending(k,"M")>cutoff:continue
                v=Decimal(x["OBS_VALUE"]);need(k not in raw and v.is_finite() and k>=min(a),"unique eligible period");raw[k]=v
            z={k:(v.quantize(Decimal("0.1"),rounding=ROUND_HALF_UP) if i==28 else Decimal(str(float(v)))) for k,v in raw.items()}
            overlap={k:v for k,v in z.items() if k<=max(a)};need(set(a)==set(overlap),"complete coverage")
            delta=[k for k in a if a[k]!=overlap[k]];tail=sorted(k for k in z if k>max(a));ordinal=lambda k:int(k[:4])*12+int(k[-2:])
            need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"month continuity")
            prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
            if i==11 and first:
                need(len(a)==130 and fingerprint(a)==p["old"] and fingerprint(raw)==p["current"] and r["sha"]==p["digest"] and len(delta)==28 and not tail and max(abs(a[k]-overlap[k]) for k in delta)<=Decimal("1.200000001"),"reviewed edition")
            elif i==11:need(fingerprint(hist(prior["previous_site_history"]))==p["old"] and not delta,"active revision requires review")
            else:need(not delta,"rounded history discrepancy")
            if delta or tail:
                def updated(s0):
                    out=copy.deepcopy(s0);out["dates"] += [format_period(k,"M",s0["last_date"]) for k in tail]
                    out["values"]=[float(z[k]) for k in list(a)+tail];out.update(last_date=out["dates"][-1],last_value=out["values"][-1])
                    if "observation_count" in s0:out["observation_count"]=len(out["dates"])
                    need(hist(out)==z,"numeric roundtrip");return out
                out=updated(s)
                rec=copy.deepcopy(prior) if not first else {"status":STATUS,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","last_date","last_value","observation_count")},"prior_staging_update_receipt":s.get("staging_update_receipt"),"first_release_PIT_certified":False,"original_publisher_archive_verified":False,"method":"official current vintage; no interpolation"}
                rec.setdefault("events",[]).append({"as_of":ev["cutoff"],"source_url":url(p),"source_sha256":r["sha"],"raw_fingerprint":fingerprint(raw),"added":len(tail),"revised":len(delta)})
                out["staging_update_receipt"]=rec
                if oldview is not None:
                    view=updated(oldview);need(view["dates"]==out["dates"] and view["values"]==out["values"],"atomic linked values")
                    d["liq"]["EUR"]["credit"]=view
                d["macro"]["EUR"][i]=out
                rows.append({"currency":"EUR","site_index":i,"label":p["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if delta or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0,"revised":0})
    return rows,{"verified":sum(r["status"].startswith("VERIFIED") for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
