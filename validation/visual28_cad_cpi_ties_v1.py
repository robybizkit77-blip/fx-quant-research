"""Three Canadian CPI YoY derived histories. Retain reviewed exact decimal ties.
New periods use explicit decimal half-even, not a claim about publisher rounding.
"""
import base64,copy,json
from datetime import date
from decimal import Decimal,ROUND_HALF_EVEN,ROUND_HALF_UP,localcontext
from unittest.mock import patch
from validation import visual28_statcan_direct_bulk_v1 as wds
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_statcan_derived_v1 import prior
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
SPECS={
101:("v41691108","CPI · Abbigliamento e calzature YoY","Clothing and footwear","2.139.0.0.0.0.0.0.0.0",["1981-05"]),
104:("v41691153","CPI · Salute e cura personale YoY","Health and personal care","2.201.0.0.0.0.0.0.0.0",["1952-04"]),
105:("v41691170","CPI · Ricreazione, istruzione e lettura YoY","Recreation, education and reading","2.219.0.0.0.0.0.0.0.0",["1958-07","1958-08","1958-09","1958-10"])}
METHODS=("getDataFromVectorsAndLatestNPeriods","getSeriesInfoFromVector")
def requests():
    ids=[int(s[0][1:]) for s in SPECS.values()]
    return ([{"vectorId":v,"latestN":1200} for v in ids],[{"vectorId":v} for v in ids])
def acquire(cutoff):
    rows={}
    for method,body in zip(METHODS,requests()):
        captured={}
        def capture(raw):
            h=sha(raw);need(0<len(raw)<=20_000_000,"WDS bounded response");captured[h]=raw;return h
        try:
            with patch.object(wds,"sha",capture):
                _,h=wds.request(method,body)
            rows[method]={"sha":h,"b64":base64.b64encode(captured[h]).decode(),"body":body}
        except Exception as e:return {"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250],"cutoff":cutoff.isoformat()}
    return {"status":"ACQUIRED","cutoff":cutoff.isoformat(),"responses":rows}
def replay(p):
    need(p["status"]=="ACQUIRED",p.get("reason","source unavailable"))
    results=[]
    for method,body in zip(METHODS,requests()):
        ev=p["responses"][method];need(ev["body"]==body,"WDS request identity")
        raw=base64.b64decode(ev["b64"],validate=True)
        need(0<len(raw)<=20_000_000 and sha(raw)==ev["sha"],"WDS response fingerprint")
        r=wds.index(json.loads(raw,parse_float=Decimal))
        need(set(r)=={int(s[0][1:]) for s in SPECS.values()},"WDS exact vector set")
        results.append(r)
    return results
def promote(data,current,receipt,linked):
    p=receipt.get("cad_cpi_ties_v1") or {}
    if not p:return [],{"verified":0,"added":0,"rows":[]}
    reports=[];rows=[]
    try:obs,meta=replay(p);cutoff=date.fromisoformat(p["cutoff"]);err=None
    except Exception as e:err=str(e)[:250]
    for i,(sid,label,title,coordinate,ties) in SPECS.items():
        try:
            need(err is None,err or "source unavailable")
            s=current["macro"]["CAD"][i];need(data["macro"]["CAD"][i]==s and ("CAD",i) not in linked,"independent source")
            need((s["source_series_id"],s["label"],s["unit"],s["frequency"],s["source_url"])==(sid,label,"% YoY","monthly","https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401"),"site identity")
            pr=s["current_vintage_provenance"];dim=pr["dimensions"];v=int(sid[1:])
            need(pr["transformation"]=="yoy" and pr["dimension_key"]==sid and wds.digest(pr["file_sha256"]) and wds.coord(dim["COORDINATE"])==wds.coord(coordinate),"archived identity")
            aobj,mobj=obs[v],meta[v]
            for x in (aobj,mobj):need(int(x["vectorId"])==v and int(x["productId"])==18100004 and wds.coord(x["coordinate"])==wds.coord(coordinate),"publisher identity")
            need(int(mobj["frequencyCode"])==6 and int(mobj["memberUomCode"])==17 and int(mobj["scalarFactorCode"])==0 and int(mobj["terminated"])==0 and (mobj.get("SeriesTitleEn") or mobj.get("seriesTitleEn"))=="Canada;"+title,"publisher definition")
            b={};flags={}
            for x in aobj["vectorDataPoint"]:
                if x.get("value") is None:continue
                d=x["refPer"][:7];q=Decimal(str(x["value"]))
                need(q.is_finite() and d not in b and int(x["frequencyCode"])==6 and int(x["scalarFactorCode"])==0 and int(x.get("securityLevelCode",0))==0,"publisher observation")
                if ending(d,"M")<=cutoff:
                    b[d]=q;flags[d]=x
            a=history(s,"M");values={};exact={}
            with localcontext() as ctx:
                ctx.prec=40
                for d,q in b.items():
                    k=prior(d,12)
                    if k not in b or not b[k]:continue
                    r=(q-b[k])*100/b[k]
                    values[d]=r.quantize(Decimal("0.1"),rounding=ROUND_HALF_EVEN)
                    if (q-b[k])*100==b[k]*Decimal("6.25"):exact[d]=True
            window={d:q for d,q in values.items() if min(a)<=d<=max(a)}
            need(len(a)>=922 and set(a)==set(window),"full historical coverage")
            changes=[d for d in a if a[d]!=window[d]]
            need(changes==ties and all(exact.get(d) and a[d]==Decimal("6.3") and window[d]==Decimal("6.2") for d in ties),"unreviewed historical differences")
            tail=sorted((d,q) for d,q in values.items() if d>max(a))
            for d,q in tail:
                for k in (d,prior(d,12)):
                    x=flags[k];need(x["statusCode"]==0 and x["symbolCode"] in (0,3,4,5,6) and isinstance(x["releaseTime"],str) and date.fromisoformat(x["releaseTime"][:10])<=cutoff,"publisher release/flag")
            out=copy.deepcopy(s)
            if tail:
                out["dates"] += [format_period(d,"M",s["last_date"]) for d,q in tail]
                out["values"] += [float(q) for d,q in tail]
                out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                need(history(out,"M")==a|dict(tail),"append precision")
                out["staging_update_receipt"]={"status":"CAD_CPI_TIES_VERIFIED","source_url":wds.BASE+METHODS[0],"source_sha256":p["responses"][METHODS[0]]["sha"],"metadata_sha256":p["responses"][METHODS[1]]["sha"],"historical_exact_ties_retained":ties,"new_rounding":"decimal ROUND_HALF_EVEN","first_release_PIT_certified":False,"observed_as_of":p["cutoff"],"added":len(tail)}
                data["macro"]["CAD"][i]=out
                rows.append({"currency":"CAD","site_index":i,"label":label,"state":"APPENDED","reason":"CAD_CPI_TIES_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"retained_ties":ties,"source_sha":p["responses"][METHODS[0]]["sha"]})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    r=json.loads(a.receipt.read_text());r["cad_cpi_ties_v1"]=acquire(date.today());a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2))
if __name__=="__main__":main()
