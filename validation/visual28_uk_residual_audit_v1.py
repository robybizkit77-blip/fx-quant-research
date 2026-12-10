import json,os,zipfile
from pathlib import Path
from validation.visual28_continuity_v1 import read,sha,links
from validation.visual28_ons_direct_bulk_v1 import fetch,FILES
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from datetime import datetime
SPECS=json.loads("[[0,\"Produzione\",\"ECY4\",\"UK_PRODUCTION_history_value\",\"Index\",\"monthly\",\"ONS\"],[3,\"CPI headline\",\"D7G7\",\"UK_CPI_HEADLINE_YOY_history_value\",\"% YoY\",\"monthly\",\"ONS\"],[20,\"DMP — alta incertezza\",\"UK_BOE_DMP_LEAD_INDICATORS_history_HighVeryHighUncertainty\",\"UK_BOE_DMP_LEAD_INDICATORS_history_HighVeryHighUncertainty\",\"\",\"monthly\",\"BOE\"],[21,\"DMP — occupazione attesa\",\"UK_BOE_DMP_LEAD_INDICATORS_history_EmploymentExpected\",\"UK_BOE_DMP_LEAD_INDICATORS_history_EmploymentExpected\",\"\",\"monthly\",\"BOE\"],[22,\"DMP — occupazione realizzata\",\"UK_BOE_DMP_LEAD_INDICATORS_history_EmploymentRealised\",\"UK_BOE_DMP_LEAD_INDICATORS_history_EmploymentRealised\",\"\",\"monthly\",\"BOE\"],[23,\"DMP — prezzi attesi\",\"UK_BOE_DMP_LEAD_INDICATORS_history_PriceExpected\",\"UK_BOE_DMP_LEAD_INDICATORS_history_PriceExpected\",\"\",\"monthly\",\"BOE\"],[24,\"DMP — prezzi realizzati\",\"UK_BOE_DMP_LEAD_INDICATORS_history_PriceRealised\",\"UK_BOE_DMP_LEAD_INDICATORS_history_PriceRealised\",\"\",\"monthly\",\"BOE\"],[25,\"DMP — vendite attese\",\"UK_BOE_DMP_LEAD_INDICATORS_history_SalesExpected\",\"UK_BOE_DMP_LEAD_INDICATORS_history_SalesExpected\",\"\",\"monthly\",\"BOE\"],[26,\"DMP — vendite realizzate\",\"UK_BOE_DMP_LEAD_INDICATORS_history_SalesRealised\",\"UK_BOE_DMP_LEAD_INDICATORS_history_SalesRealised\",\"\",\"monthly\",\"BOE\"],[28,\"Sterlina · cambio effettivo nominale\",\"XUMLBK67\",null,\"Index Jan 2005=100\",\"monthly\",\"BOE\"],[30,\"PIL reale · crescita trimestrale\",\"IHYQ\",null,\"% QoQ SA\",\"quarterly\",\"ONS\"],[31,\"PIL reale · livello\",\"ABMI\",null,\"Millions of GBP, chained volumes SA\",\"quarterly\",\"ONS\"],[38,\"Costruzioni — nuovi ordini QoQ\",\"ONS_GB_CONSTRUCTION_NEW_ORDERS_QOQ\",null,\"% QoQ\",\"quarterly\",\"ONS\"],[43,\"BoE Savanta · inflazione attesa 1Y\",\"UK_BOE_SAVANTA_IAS_INFL_1Y_MEDIAN\",null,\"% a/a\",\"quarterly\",\"BOE\"],[44,\"BoE Savanta · inflazione attesa 2Y\",\"UK_BOE_SAVANTA_IAS_INFL_2Y_MEDIAN\",null,\"% a/a\",\"quarterly\",\"BOE\"],[45,\"BoE Savanta · inflazione attesa 5Y\",\"UK_BOE_SAVANTA_IAS_INFL_5Y_MEDIAN\",null,\"% a/a\",\"quarterly\",\"BOE\"],[46,\"BoE Ipsos · inflazione attesa 1Y (archivio)\",\"UK_BOE_IPSOS_IAS_INFL_1Y_ARCHIVE\",null,\"% a/a\",\"quarterly\",\"BOE\"],[47,\"BoE DMP · CPI atteso imprese 1Y\",\"UK_BOE_DMP_CPI_EXPECT_1Y_3M_AVG\",null,\"% a/a\",\"monthly\",\"BOE\"],[48,\"BoE DMP · CPI atteso imprese 3Y\",\"UK_BOE_DMP_CPI_EXPECT_3Y_3M_AVG\",null,\"% a/a\",\"monthly\",\"BOE\"],[50,\"PPI input MoM\",\"ONS_UK_GHIP_MOM\",null,\"% MoM\",\"monthly\",\"ONS\"],[51,\"PPI input YoY\",\"ONS_UK_GHIP_YOY\",null,\"% YoY\",\"monthly\",\"ONS\"],[53,\"PPI output MoM\",\"ONS_UK_GB7S_MOM\",null,\"% MoM\",\"monthly\",\"ONS\"],[54,\"PPI output YoY\",\"ONS_UK_GB7S_YOY\",null,\"% YoY\",\"monthly\",\"ONS\"],[56,\"Prezzi importazioni manifattura MoM\",\"ONS_UK_GD74_MOM\",null,\"% MoM\",\"monthly\",\"ONS\"],[57,\"Prezzi importazioni manifattura YoY\",\"ONS_UK_GD74_YOY\",null,\"% YoY\",\"monthly\",\"ONS\"],[140,\"PPI input core YoY (calcolato)\",\"GHIO_YOY_DERIVED\",null,\"% YoY\",\"monthly\",\"ONS\"],[211,\"CCS · disponibilità mutui famiglie\",\"BOE_CCS_SECURED_AVAIL\",null,\"Saldo netto percentuale\",\"quarterly\",\"BOE\"],[212,\"CCS · disponibilità credito non garantito famiglie\",\"BOE_CCS_UNSECURED_AVAIL\",null,\"Saldo netto percentuale\",\"quarterly\",\"BOE\"],[213,\"CCS · domanda mutui acquisto casa\",\"BOE_CCS_SECURED_PURCHASE_DEMAND\",null,\"Saldo netto percentuale\",\"quarterly\",\"BOE\"],[214,\"CCS · domanda credito non garantito famiglie\",\"BOE_CCS_UNSECURED_DEMAND\",null,\"Saldo netto percentuale\",\"quarterly\",\"BOE\"],[215,\"CCS · domanda credito piccole imprese\",\"BOE_CCS_SMALL_DEMAND\",null,\"Saldo netto percentuale\",\"quarterly\",\"BOE\"],[216,\"CCS · domanda credito medie imprese\",\"BOE_CCS_MEDIUM_DEMAND\",null,\"Saldo netto percentuale\",\"quarterly\",\"BOE\"],[217,\"CCS · domanda credito grandi imprese\",\"BOE_CCS_LARGE_DEMAND\",null,\"Saldo netto percentuale\",\"quarterly\",\"BOE\"],[218,\"CCS · disponibilità credito piccole imprese\",\"BOE_CCS_SMALL_AVAIL\",null,\"Saldo netto percentuale\",\"quarterly\",\"BOE\"],[219,\"CCS · disponibilità credito medie imprese\",\"BOE_CCS_MEDIUM_AVAIL\",null,\"Saldo netto percentuale\",\"quarterly\",\"BOE\"],[220,\"CCS · default credito non garantito famiglie\",\"BOE_CCS_UNSECURED_DEFAULT\",null,\"Saldo netto percentuale\",\"quarterly\",\"BOE\"],[221,\"CCS · default mutui famiglie\",\"BOE_CCS_SECURED_DEFAULT\",null,\"Saldo netto percentuale\",\"quarterly\",\"BOE\"],[222,\"Tasso effettivo nuovi mutui\",\"CFMZ6JM\",null,\"Percent\",\"monthly\",\"BOE\"],[223,\"Tasso effettivo mutui in essere\",\"CFMZ6K6\",null,\"Percent\",\"monthly\",\"BOE\"],[224,\"Tasso effettivo nuovi prestiti personali\",\"CFMZ6K5\",null,\"Percent\",\"monthly\",\"BOE\"],[225,\"Tasso effettivo nuovi prestiti imprese non finanziarie\",\"CFMBJ82\",null,\"Percent\",\"monthly\",\"BOE\"],[226,\"Tasso effettivo prestiti imprese in essere\",\"CFMHSDC\",null,\"Percent\",\"monthly\",\"BOE\"]]")
ONS={0:("mgdp.csv","ECY4","M"),3:("mm23.csv","D7G7","M"),30:("ukea.csv","IHYQ","Q"),31:("ukea.csv","ABMI","Q"),50:("ppi.csv","GHIP","M"),51:("ppi.csv","GHIP","M"),53:("ppi.csv","GB7S","M"),54:("ppi.csv","GB7S","M"),56:("ppi.csv","GD74","M"),57:("ppi.csv","GD74","M"),140:("ppi.csv","GHIO","M")}
from validation.visual28_liquidity_batch_v1 import get
import csv,io,urllib.parse
def history(s):
    out={}
    for d,v in zip(s["dates"],s["values"]):
        if s["frequency"]=="monthly":
            try:k=datetime.fromisoformat(d+"-01" if len(d)==7 else d).strftime("%Y-%m")
            except ValueError:k=datetime.strptime(d,"%b-%y").strftime("%Y-%m")
        else:
            if "-Q" in d:k=d
            else:
                x=datetime.fromisoformat(d+"-01" if len(d)==7 else d);k=f"{x.year}-Q{(x.month-1)//3+1}"
        assert k not in out
        out[k]=Decimal(str(v))
    return out
def compare(a,b):
    common=sorted(set(a)&set(b));diff=[d for d in common if a[d]!=b[d]]
    return {"overlap":len(common),"missing":len(set(a)-set(b)),"different":len(diff),"max_abs":str(max((abs(a[d]-b[d]) for d in diff),default=Decimal(0))),"examples":[[d,str(a[d]),str(b[d])] for d in diff[-3:]],"tail":[[d,str(v)] for d,v in sorted(b.items()) if d>max(a)][-8:]}
def iadb(code):
    try:
        url="https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?"+urllib.parse.urlencode({"csv.x":"yes","Datefrom":"01/Jan/1900","Dateto":"now","SeriesCodes":code,"CSVF":"TN","UsingCodes":"Y","VPD":"Y","VFD":"N"})
        raw,h=get(url);r=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")));assert len(r.fieldnames)==2 and r.fieldnames[0].strip().lower()=="date" and r.fieldnames[1].strip()==code
        b={}
        for x in r:
            v=x[r.fieldnames[1]]
            if v in ("",None,".."):continue
            k=datetime.strptime(x[r.fieldnames[0]].strip(),"%d %b %Y").strftime("%Y-%m");assert k not in b;b[k]=Decimal(v)
        return code,(h,b),None
    except Exception as e:return code,None,str(e)[:250]
if __name__=="__main__":
    with zipfile.ZipFile(Path(os.environ["RUNNER_TEMP"])/"visual28-verified-shadow-48644647381.zip") as z:raw=z.read("visual28.html")
    assert sha(raw)=="e000b41b4e3cbd88a490d5fc2c084031d38db2a1a254137b915f182c8a84978a"
    d=read(raw);linked=links(raw,d)
    groups={}
    for name,code,f in ONS.values():groups.setdefault(name,set()).add((code,f))
    with ThreadPoolExecutor(max_workers=4) as pool:
        got={n:(v,e) for n,v,e in pool.map(fetch,[(n,FILES[n],sorted(codes)) for n,codes in groups.items()])}
        boe={c:(v,e) for c,v,e in pool.map(iadb,["XUMLBK67","CFMZ6JM","CFMZ6K6","CFMZ6K5","CFMBJ82","CFMHSDC"])}
    reports=[]
    for i,label,sid,engine,unit,f,family in SPECS:
        s=d["macro"]["GBP"][i];assert (s["label"],s["unit"],s["frequency"])==(label,unit,f)
        rec={"i":i,"label":label,"source_id":sid,"engine":engine,"source":s.get("source_url"),"route":s.get("external_sync_route"),"provenance":s.get("current_vintage_provenance"),"receipt":{k:v for k,v in (s.get("staging_update_receipt") or {}).items() if k in ("status","source_series_id","source_url")},"n":len(s["dates"]),"last":s["last_date"],"unit":unit,"f":f,"linked":("GBP",i) in linked}
        try:
            a=history(s)
            if i in ONS:
                name,code,fr=ONS[i];res,e=got[name];assert res is not None,e
                src,h,ph,rd,out=res;title,b=out[(code,fr)]
                rec.update(title=title,source_sha=h,source_url=src,release=str(rd))
                if i in (50,51,53,54,56,57,140):
                    lag=1 if i in (50,53,56) else 12;ds=sorted(b);b={k:(b[k]/b[ds[j-lag]]-1)*100 for j,k in enumerate(ds) if j>=lag and b[ds[j-lag]]!=0}
                rec.update(compare(a,b))
            elif sid in boe:
                res,e=boe[sid];assert res is not None,e
                h,b=res;rec.update(source_sha=h,**compare(a,b))
        except Exception as e:rec["error"]=str(e)[:250]
        reports.append(rec)
    print("UK_RESIDUAL_AUDIT",json.dumps(reports,ensure_ascii=False),flush=True)
    Path("uk-residual-audit.json").write_text(json.dumps(reports,ensure_ascii=False,indent=2))
