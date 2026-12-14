"""FSO exact recurring source chain and explicitly reviewed retail vintage.
Acquisition and replay are separated; replay never uses a network source.
"""
import base64,copy,json
from datetime import date
from decimal import Decimal
from unittest.mock import patch
from validation import visual28_fso_final_review_v1 as fso
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,format_period
CONTRACTS={**fso.CONTRACTS,1:("36970302","37063394",fso.ASSETS[1][1],"je-e-06.03.02.01.01","Monthly","XLSX")}
SPECS={0:("Produzione industriale","CH_PRODUCTION_history_value","Index 2021=100","monthly",85),1:("Retail reale","CH_RETAIL_REAL_history_value","Index 2021=100","monthly",84),23:("Salari nominali · crescita annua (indice UST)","CH_FSO_SWI_NOMINAL_YOY_ANNUAL","% YoY","annual",33)}
CONTRACTS[30]=CONTRACTS[23]
CONTRACTS[21]=("36841137","36841137",fso.ASSETS[21][1],"je-e-09.03.04.01","Annual","XLSX")
SPECS[21]=("Abitazioni vuote · quota del patrimonio",None,"% del patrimonio abitativo","annual",12)
SPECS[30]=("Salari reali · crescita annua (indice UST)","CH_FSO_SWI_REAL_YOY_ANNUAL","% YoY","annual",33)
PRIOR="https://dam-api.bfs.admin.ch/hub/api/dam/assets/36970302/master"
PRIOR_SHA="9fce5eaf9ed7c66363d29f2124cfc9bf29ddbb1d12649553b9997ef363126bf4"
REVIEWED_SHA="08425778b628ae6e4365398aab759734a871b7396b4308dd327bd2439ce51f08"
EPS=Decimal("1e-10")
def acquire(cutoff):
    rows={}
    for i in SPECS:
        evidence={}
        def capture(url):
            raw,h=get(url);need(sha(raw)==h and 0<len(raw)<=8_000_000,"source fingerprint and bound")
            evidence[url]={"sha":h,"b64":base64.b64encode(raw).decode()};return raw,h
        try:
            with patch.object(fso,"get",capture),patch.object(fso,"CONTRACTS",CONTRACTS):
                url,chain=fso.discover(i)
                capture(url)
                if i==1:capture(PRIOR)
            rows[str(i)]={"status":"ACQUIRED","url":url,"chain":chain,"evidence":evidence}
        except Exception as e:rows[str(i)]={"status":"BLOCKED_SOURCE","reason":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def replay(data,i,ev,cutoff):
    need(ev["status"]=="ACQUIRED",ev.get("reason","source unavailable"))
    def get_evidence(url):
        item=ev["evidence"][url];raw=base64.b64decode(item["b64"],validate=True)
        need(0<len(raw)<=8_000_000 and sha(raw)==item["sha"],"source replay digest")
        return raw,item["sha"]
    def collect(url):
        result=[]
        def capture(s,r,a,v):result.append((a,v))
        with patch.object(fso,"get",get_evidence):
            r=fso.wage(data,cutoff,url,capture,site_index=i) if i in (23,30) else fso.compare_all(data,cutoff,{i:(url.split("/")[-2],fso.ASSETS[i][1])},capture)[0]
        need(len(result)==1 and r["status"]!="BLOCKED_SOURCE_REVIEW",r.get("reason","source parser"))
        return r,*result[0]
    with patch.object(fso,"get",get_evidence),patch.object(fso,"CONTRACTS",CONTRACTS):
        url,chain=fso.discover(i)
    need(url==ev["url"] and chain==ev["chain"],"successor replay")
    r,a,v=collect(url);window={d:q for d,q in v.items() if min(a)<=d<=max(a)}
    need(set(window)==set(a),"full period coverage")
    changes=[d for d in sorted(a) if abs(a[d]-window[d])>EPS]
    if changes:
        need(i==1 and len(a)==84 and len(changes)==84 and r["source_sha256"]==REVIEWED_SHA,"unreviewed historical differences")
        old,original,prior=collect(PRIOR)
        need(old["source_sha256"]==PRIOR_SHA and set(a)=={d for d in prior if min(a)<=d<=max(a)} and all(abs(a[d]-prior[d])<=EPS for d in a),"prior retail vintage reconciliation")
    tail=sorted((d,q) for d,q in v.items() if d>max(a))
    if i in (21,30):need(all(int(v[:4])==int(u[:4])+1 for u,v in zip([max(a)]+[d for d,q in tail],[d for d,q in tail])),"annual continuity")
    if changes:need([d for d,q in tail]==["2026-10"],"reviewed new period")
    return r,a,window,changes,tail
def promote(data,current,receipt,linked):
    p=receipt.get("fso_residual_v1") or {}
    if not p:return [],{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(p["cutoff"]);rows=[];reports=[]
    for i,(label,sid,unit,freq,n) in SPECS.items():
        try:
            old=current["macro"]["CHF"][i]
            need(data["macro"]["CHF"][i]==old and ("CHF",i) not in linked,"independent source")
            need((old["label"],old.get("source_series_id"),old["unit"],old["frequency"])==(label,sid,unit,freq) and len(old["dates"])>=n,"site definition")
            ev=p["rows"][str(i)];r,a,window,changes,tail=replay(current,i,ev,cutoff)
            out=copy.deepcopy(old)
            if changes or tail:
                if changes:out["values"]=[float(window[d]) if d in changes else old["values"][j] for j,d in enumerate(sorted(a))]
                out["dates"] += [format_period(d,"M",old["last_date"]) if freq=="monthly" else d for d,q in tail]
                out["values"] += [float(q) for d,q in tail]
                out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                actual=history(out,"M") if freq=="monthly" else dict(zip(out["dates"],map(lambda x:Decimal(str(x)),out["values"])))
                expected={d:window[d] if d in changes else a[d] for d in a}|dict(tail)
                need(actual==expected,"numeric replay")
                out["staging_update_receipt"]={"status":"FSO_RESIDUAL_VERIFIED","source_url":r["source_url"],"source_sha256":r["source_sha256"],"release_chain":ev["chain"],"observed_as_of":p["cutoff"],"first_release_PIT_certified":False,"added":len(tail),"revised":len(changes),"previous_site_history":{"dates":old["dates"],"values":old["values"],"prior_staging_update_receipt":old.get("staging_update_receipt"),"publisher_archive_sha256":PRIOR_SHA} if changes else None}
                data["macro"]["CHF"][i]=out
                rows.append({"currency":"CHF","site_index":i,"label":label,"state":"APPENDED" if tail else "REVISED","reason":"FSO_RESIDUAL_VERIFIED","added":len(tail),"revised":len(changes)})
            reports.append({"i":i,"status":"VERIFIED" if changes or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(changes),"overlap":len(a),"source_sha":r["source_sha256"]})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0,"revised":0})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    r=json.loads(a.receipt.read_text());r["fso_residual_v1"]=acquire(date.today());a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2))
if __name__=="__main__":main()
