"""Reviewed ECB current editions, retain complete previous archive and reference-period convention."""
import base64,copy,csv,io
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
SPECS=[
 dict(i=7,f="Q",label="Salari negoziati",unit="Percent YoY",engine="EA_NEGOTIATED_WAGES_YOY_history_value",key="INW.Q.U2.N.INWR.000000.4F0.GY.IX",title="Negotiated wages",description="Indicator of negotiated wage rates, Total; Annual rate of change",mult="0",n=42,delta=36,tail=["2026-Q3"],old="17ce54ee00e858732d5fa8f8906055490bb51627fe37e758ebfafd7d70216932",new="2be0350e79a2def6763973143467b06346ca9b88717bc8686df2e50f30b503b1",digest="8582cab6d042bc4b4b33b6256dc2d69f91ed781756ba99b31ec3a1a97b894fbe"),
 dict(i=10,f="M",label="Prestiti famiglie",unit="",engine="EA_HH_LOANS_history_value",key="BSI.M.U2.N.U.A20.A.1.U2.2250.Z01.E",title="Loans to euro area households granted by MFIs, Stocks",description="Outstanding amounts at the end of the period (stocks)",mult="6",n=85,delta=85,tail=[],old="a397fe9fee0aec07f8b94dd7b93cea1c68c8a5fe2e07e693c11579cf3be69b98",new="5316f6a827f8e9f5de39acaf7db20cdc5d69e4e834b48546386e1c344ab0ab2f",digest="e87c9cf0275575ba36c78f6e49219d30141f1e2f07cb2769c9eb6dca5f267be2"),
 dict(i=31,f="Q",label="BLS · domanda di mutui",unit="Net percentage",engine=None,key="BLS.Q.U2.ALL.Z.H.H.B3.ZZ.D.WFNET",title="Loan demand-Household",description="motivation Loans for house purchase - Backward looking three months Loan demand",mult="0",n=31,delta=9,tail=[],old="668ca11c092b89c1e6f4a5c118e18eb75df109848ff9154e387cfa1ca7420da0",new="cfe6e01b2f352bdc2edfd001fe83f4f670d743f0d7b87abfb681e9d122c72e73",digest="f506317ae4a42cdf9ab952b4cfc64b54b6e905997ee4cd804a68022ff7998f2c")
]
STATUS="ECB_FINAL_CURRENT_EDITION_REVIEWED"
def url(p,start):return "https://data-api.ecb.europa.eu/service/data/"+p["key"].replace(".","/",1)+"?format=csvdata&startPeriod="+start
def acquire(cutoff,starts):
    rows={}
    for p in SPECS:
        i=p["i"]
        try:
            u=url(p,starts[i]);raw,h=get(u);need(0<len(raw)<=4_000_000 and sha(raw)==h,"source digest")
            rows[str(i)]={"url":u,"sha":h,"b64":base64.b64encode(raw).decode()}
        except Exception as e:rows[str(i)]={"error":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def prior_q(k):
    t=int(k[:4])*4+int(k[-1])-2
    return f"{t//4}-Q{t%4+1}"
def promote(d,current,receipt,linked):
    ev=receipt.get("ecb_final_reviewed_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for p in SPECS:
        i,f=p["i"],p["f"]
        try:
            s=current["macro"]["EUR"][i]
            need(d["macro"]["EUR"][i]==s and ("EUR",i) not in linked,"independent scope")
            need((s["label"],s["unit"],s.get("engine_series_id"),s["frequency"])==(p["label"],p["unit"],p["engine"],"monthly" if f=="M" else "quarterly"),"canonical identity")
            a=history(s,f);r=ev["rows"][str(i)];b=base64.b64decode(r["b64"],validate=True)
            need(r["url"]==url(p,min(a)) and sha(b)==r["sha"] and 0<len(b)<=4_000_000,"receipt integrity")
            raw={}
            for x in csv.DictReader(io.StringIO(b.decode("utf-8-sig"))):
                need(x["KEY"]==p["key"] and x["TITLE"]==p["title"] and p["description"] in x["TITLE_COMPL"] and x["UNIT_MULT"]==p["mult"] and x["FREQ"]==f,"publisher identity")
                if i==10:need(x["UNIT"]=="EUR" and "Neither seasonally nor working day adjusted" in x["TITLE_COMPL"],"loan definition")
                if i==31:need(x["UNIT"]=="PC","survey unit")
                if not x["OBS_VALUE"]:continue
                k=x["TIME_PERIOD"];v=Decimal(x["OBS_VALUE"]);need(k not in raw and v.is_finite(),"unique source observation")
                if i==31:
                    if date(int(k[:4]),(int(k[-1])-1)*3+1,1)>cutoff:continue
                elif ending(k,f)>cutoff:continue
                raw[k]=v
            z={prior_q(k) if i==31 else k:(v.quantize(Decimal("1"),rounding=ROUND_HALF_UP) if i==31 else Decimal(str(float(v)))) for k,v in raw.items()}
            z={k:v for k,v in z.items() if k>=min(a)}
            overlap={k:v for k,v in z.items() if k<=max(a)};need(set(a)==set(overlap),"complete historical coverage")
            delta=[k for k in a if a[k]!=overlap[k]];tail=sorted(k for k in z if k>max(a))
            ordinal=lambda k:int(k[:4])*(12 if f=="M" else 4)+int(k[-2:] if f=="M" else k[-1])
            need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"period continuity")
            prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
            if first:need(len(a)==p["n"] and fingerprint(a)==p["old"] and fingerprint(raw)==p["new"] and r["sha"]==p["digest"] and len(delta)==p["delta"] and tail==p["tail"],"reviewed edition")
            else:need(fingerprint(history(prior["previous_site_history"],f))==p["old"] and not delta,"new historical discrepancy requires review")
            if delta or tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,f,s["last_date"]) for k in tail];out["values"]=[float(z[k]) for k in list(a)+tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,f)==z,"roundtrip")
                rec=copy.deepcopy(prior) if not first else {"status":STATUS,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt"),"first_release_PIT_certified":False,"original_publisher_archive_verified":False,"method":"explicit current official edition reconciliation, previous archive retained; not proof of publisher revision","period_convention":"reference quarter = ECB survey publication quarter minus one" if i==31 else "original site convention"}
                rec.setdefault("events",[]).append({"as_of":ev["cutoff"],"source_url":r["url"],"source_sha256":r["sha"],"raw_fingerprint":fingerprint(raw),"added":len(tail),"revised":len(delta)})
                out["staging_update_receipt"]=rec;d["macro"]["EUR"][i]=out
                rows.append({"currency":"EUR","site_index":i,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"c":"EUR","i":i,"status":"VERIFIED" if delta or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(z)})
        except Exception as e:reports.append({"c":"EUR","i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0,"revised":0})
    return rows,{"verified":sum(r["status"].startswith("VERIFIED") for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
