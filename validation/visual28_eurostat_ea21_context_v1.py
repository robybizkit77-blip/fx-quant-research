"""Reviewed EA21 consumption growth and participation. Retain the previous third-party history; use official current vintage, not PIT."""
import base64,copy,csv,io,json,re
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
SPECS=[
 {"i":37,"label":"Consumi reali famiglie e NPISH · crescita trimestrale","unit":"% QoQ, SA","id":"OECD.CONSUMPTION.HOUSEHOLD.QOQ.Q/EA","n":106,"revised":19,"max":"0.03","old":"09f2e2eedf07870d7a33e45b4f3ba383c442df7f0a01eb2f12f2cc194c92f583","current":"b05060e3effffee181584a67effea4a90cb7b2ba1357779307d4b34ff70ebc62","url":"https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/NAMQ_10_GDP/Q.CLV20_MEUR.SCA.P31_S14_S15.EA19+EA20+EA21?format=TSV&startPeriod=1999-Q4"},
 {"i":38,"label":"Partecipazione al lavoro · 15–64 anni","unit":"%, SA","id":"EA.ACTRATE.Q.SA","n":24,"revised":1,"max":"0.1","old":"255eaebbcedf75fdd21e6d7c020618f7b2b92aff9bf7e15fbc794a9bc96671e9","current":"5c5dc6101189bcc7e3bdece5f2caff112e35cc82a80e06617eaa4f241c70abda","url":"https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/lfsi_emp_q?lang=EN&freq=Q&indic_em=ACT&s_adj=SA&sex=T&age=Y15-64&unit=PC_POP&geo=EA21&sinceTimePeriod=2020-Q3"}]
STATUS="EUROSTAT_EA21_CONTEXT_REVIEWED"
def acquire(cutoff):
    rows={}
    for p in SPECS:
        try:
            b,h=get(p["url"]);need(0<len(b)<=4_000_000 and sha(b)==h,"source digest")
            rows[str(p["i"])]={"sha":h,"b64":base64.b64encode(b).decode()}
        except Exception as e:rows[str(p["i"])]={"error":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def extract(p,b):
    if p["i"]==37:
        rr=list(csv.reader(io.StringIO(b.decode("utf-8-sig")),delimiter="\t"))
        need(rr[0][0].split("\\")[0]=="freq,unit,s_adj,na_item,geo","dimensions")
        times=[v.strip() for v in rr[0][1:]];need(len(times)==len(set(times)),"unique times")
        hits=[r for r in rr[1:] if r and r[0]=="Q,CLV20_MEUR,SCA,P31_S14_S15,EA21"]
        need(len(hits)==1 and len(hits[0])==len(rr[0]),"publisher identity")
        levels={}
        for k,v in zip(times,hits[0][1:]):
            m=re.fullmatch(r"\s*([-+]?\d+(?:\.\d+)?)\s*[a-z ]*",v)
            if m:
                q=Decimal(m[1]);need(q.is_finite() and q>0,"positive level");levels[k]=q
        z={}
        for k,v in levels.items():
            y,q=int(k[:4]),int(k[-1]);prev=f"{y-1 if q==1 else y}-Q{4 if q==1 else q-1}"
            if prev in levels:z[k]=(100*(v/levels[prev]-1)).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
        return z
    x=json.loads(b,parse_float=Decimal);dims=x["dimension"];need(x["id"][-1]=="time" and all(n==1 for n in x["size"][:-1]),"unique dimension contract")
    need(all(list(dims[k]["category"]["index"])==[v] for k,v in {"freq":"Q","indic_em":"ACT","s_adj":"SA","sex":"T","age":"Y15-64","unit":"PC_POP","geo":"EA21"}.items()),"publisher identity")
    z={k:Decimal(str(x["value"][str(j)])) for k,j in dims["time"]["category"]["index"].items() if str(j) in x["value"]}
    need(all(v.is_finite() and 0<=v<=100 for v in z.values()),"valid participation rate")
    return z
def promote(d,current,receipt,linked):
    ev=receipt.get("eurostat_ea21_context_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for p in SPECS:
        i=p["i"]
        try:
            s=current["macro"]["EUR"][i];need(d["macro"]["EUR"][i]==s and ("EUR",i) not in linked,"independent scope")
            need((s["label"],s["unit"],s["frequency"],s["source_series_id"])==(p["label"],p["unit"],"quarterly",p["id"]),"site identity")
            r=ev["rows"][str(i)];need("error" not in r,"source unavailable: "+str(r.get("error",""))[:200]);b=base64.b64decode(r["b64"],validate=True);need(0<len(b)<=4_000_000 and sha(b)==r["sha"],"receipt digest")
            a=history(s,"Q");z={k:v for k,v in extract(p,b).items() if min(a)<=k and ending(k,"Q")<=cutoff}
            overlap={k:v for k,v in z.items() if k<=max(a)};need(set(a)==set(overlap),"complete coverage")
            delta=[k for k in a if a[k]!=overlap[k]];tail=sorted(k for k in z if k>max(a));ordinal=lambda k:int(k[:4])*4+int(k[-1])
            need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"quarter continuity")
            prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
            if first:need(len(a)==p["n"] and fingerprint(a)==p["old"] and fingerprint(z)==p["current"] and len(delta)==p["revised"] and max(abs(a[k]-overlap[k]) for k in delta)<=Decimal(p["max"]) and tail==["2026-Q3"],"reviewed edition")
            else:need(fingerprint(history(prior["previous_site_history"],"Q"))==p["old"] and not delta,"active revision requires review")
            if delta or tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"Q",s["last_date"]) for k in tail];out["values"]=[float(z[k]) for k in list(a)+tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,"Q")==z,"precision roundtrip")
                rec=copy.deepcopy(prior) if not first else {"status":STATUS,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","last_date","last_value","observation_count")},"prior_staging_update_receipt":s.get("staging_update_receipt"),"first_release_PIT_certified":False,"geography":"EA21","method":"growth from official chain-linked levels, two decimal places" if i==37 else "official seasonally adjusted participation rate","prior_source":s["source_url"]}
                rec.setdefault("events",[]).append({"as_of":ev["cutoff"],"source_url":p["url"],"source_sha256":r["sha"],"added":len(tail),"revised":len(delta),"fingerprint":fingerprint(z)})
                out["staging_update_receipt"]=rec;d["macro"]["EUR"][i]=out
                rows.append({"currency":"EUR","site_index":i,"label":p["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0,"revised":0})
    return rows,{"verified":sum(r["status"].startswith("VERIFIED") for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
