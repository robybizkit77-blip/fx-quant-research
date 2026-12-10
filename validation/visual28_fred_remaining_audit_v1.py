import json,csv,io,os,re,zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_continuity_v1 import read,links,sha,count
from validation.visual28_fred_direct_bulk_v1 import fetch,site_history,period,observed_by,route_matches
from validation.visual28_fred_metadata_contracts_v1 import reviewed
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[[\"USD\",0,\"PCEC96\",\"Consumi reali\",\"Billions of Chained 2017 Dollars SAAR\",\"monthly\"],[\"USD\",1,\"NEWORDER\",\"Ordini beni capitali core\",\"Millions of Dollars\",\"monthly\"],[\"USD\",3,\"DSPIC96\",\"Reddito disponibile reale\",\"Billions of Chained 2017 Dollars SAAR\",\"monthly\"],[\"USD\",11,\"ULCNFB\",\"Costo unitario del lavoro\",\"Index 2017=100, SA\",\"quarterly\"],[\"USD\",16,\"OPHNFB\",\"Produttività\",\"Index 2017=100, SA\",\"quarterly\"],[\"USD\",19,\"ICSA\",\"Sussidi disoccupazione iniziali\",\"Persons\",\"weekly\"],[\"USD\",25,\"DRTSCILM\",\"SLOOS — standard credito imprese\",\"Percent, not seasonally adjusted\",\"quarterly\"],[\"USD\",39,\"UNRATE\",\"Disoccupazione\",\"%\",\"monthly\"],[\"USD\",45,\"QUSHAM770A\",\"Credito famiglie e NPISH · quota PIL\",\"% del PIL\",\"quarterly\"],[\"USD\",46,\"AMTMNO\",\"Nuovi ordinativi manifatturieri totali\",\"Milioni USD (millions of dollars)\",\"monthly\"],[\"USD\",47,\"AMDMUO\",\"Ordinativi inevasi — beni durevoli\",\"Milioni USD (millions of dollars)\",\"monthly\"],[\"USD\",66,\"RRPONTSYD\",\"Fed · Overnight Reverse Repo\",\"Billions of U.S. Dollars\",\"daily\"],[\"USD\",71,\"ANXAVS\",\"Consegne beni capitali non difesa esclusi aeromobili\",\"Millions of Dollars, SA\",\"monthly\"],[\"USD\",74,\"DRTSCIS\",\"SLOOS — standard credito piccole imprese\",\"Net percent, NSA\",\"quarterly\"],[\"USD\",75,\"DRTSCLCC\",\"SLOOS — standard carte di credito\",\"Net percent, NSA\",\"quarterly\"],[\"USD\",76,\"DRSDCILM\",\"SLOOS — domanda credito grandi e medie imprese\",\"Net percent, NSA\",\"quarterly\"],[\"USD\",77,\"DRSDCIS\",\"SLOOS — domanda credito piccole imprese\",\"Net percent, NSA\",\"quarterly\"],[\"EUR\",35,\"CLV10MNACB1GQSCAEA20Q\",\"PIL reale · crescita trimestrale\",\"% QoQ SA\",\"quarterly\"],[\"EUR\",36,\"CLV10MNACB1GQSCAEA20Q\",\"PIL reale · livello\",\"Millions of chained 2010 EUR SA / calendar adjusted\",\"quarterly\"],[\"EUR\",39,\"QXMHAM770A\",\"Credito famiglie e NPISH · quota PIL\",\"% del PIL\",\"quarterly\"],[\"GBP\",32,\"NAEXKP02GBQ657S\",\"Consumi privati reali · crescita trimestrale (conti nazionali)\",\"% QoQ, SA\",\"quarterly\"],[\"GBP\",33,\"NAEXKP04GBQ657S\",\"Investimenti fissi lordi reali · crescita trimestrale\",\"% QoQ, SA\",\"quarterly\"],[\"GBP\",36,\"QGBHAM770A\",\"Credito famiglie e NPISH · quota PIL\",\"% del PIL\",\"quarterly\"],[\"JPY\",3,\"CPALTT01JPM659N\",\"CPI headline\",\"Percent YoY\",\"monthly\"],[\"JPY\",4,\"LRUNTTTTJPM156S\",\"Disoccupazione\",\"%\",\"monthly\"],[\"JPY\",36,\"LCEAMN01JPQ659S\",\"Salari orari manifatturieri · crescita annua\",\"% YoY\",\"quarterly\"],[\"CHF\",32,\"QCHHAM770A\",\"Credito famiglie e NPISH · quota PIL\",\"% del PIL\",\"quarterly\"],[\"CAD\",6,\"LRUNTTTTCAM156S\",\"Disoccupazione\",\"%\",\"monthly\"],[\"CAD\",31,\"NAEXKP02CAQ657S\",\"Consumi privati reali · crescita trimestrale (conti nazionali)\",\"% QoQ, SA\",\"quarterly\"],[\"AUD\",30,\"QAUHAM770A\",\"Credito famiglie e NPISH · quota PIL\",\"% del PIL\",\"quarterly\"],[\"NZD\",2,\"CPALTT01NZQ659N\",\"CPI headline\",\"% YoY\",\"quarterly\"],[\"NZD\",8,\"LRUNTTTTNZQ156S\",\"Disoccupazione\",\"%\",\"quarterly\"],[\"NZD\",32,\"NAEXKP01NZQ657S\",\"PIL reale · indice di volume derivato\",\"Index 2005 Q1=100\",\"quarterly\"],[\"NZD\",36,\"NAEXKP04NZQ657S\",\"Investimenti fissi lordi reali · crescita trimestrale\",\"% QoQ, SA\",\"quarterly\"],[\"NZD\",40,\"QNZHAM770A\",\"Credito famiglie e NPISH · quota PIL\",\"% del PIL\",\"quarterly\"]]")
def download(code):
    try:
        meta,table,h,url=fetch(code)
        csvurl="https://fred.stlouisfed.org/graph/fredgraph.csv?id="+code+"&cosd=1900-01-01"
        raw,hashcsv=get(csvurl);reader=csv.reader(io.StringIO(raw.decode("utf-8-sig")));header=next(reader)
        assert len(header)==2 and header[0].lower() in ("date","observation_date") and header[1]==code
        vals={}
        for d,v in reader:
            date.fromisoformat(d)
            if v in ("",".","NA","N/A"):continue
            n=Decimal(v);assert n.is_finite() and d not in vals;vals[d]=n
        assert vals and all(vals.get(d)==v for d,v in table.items()),"CSV/table mismatch"
        return code,(meta,vals,h,hashcsv,csvurl),None
    except Exception as e:return code,None,str(e)[:250]
def main():
    with zipfile.ZipFile(Path(os.environ["RUNNER_TEMP"])/"visual28-verified-shadow-48626038537.zip") as z:raw=z.read("visual28.html")
    assert sha(raw)=="b11718b7ff9db3c446159ea6411e51b2722620afb3ea4b8df2a2fb5d2a4b41f7"
    d=read(raw);linked=links(raw,d);assert len(linked)==46 and count(d)==565841
    ids=sorted({x[2] for x in SPECS})
    with ThreadPoolExecutor(max_workers=4) as pool:
        got={k:(v,e) for k,v,e in pool.map(download,ids)}
    reports=[]
    for c,i,code,label,unit,f in SPECS:
        r=d["macro"][c][i];assert (r["label"],r["unit"],r["frequency"])==(label,unit,f)
        rec={"currency":c,"i":i,"code":code,"label":label,"unit":unit,"frequency":f,"linked":(c,i) in linked,"engine":r.get("engine_series_id"),"source":r.get("source_url"),"source_id":r.get("source_series_id"),"last":r["last_date"],"n":len(r["dates"]),"route":r.get("external_sync_route"),"receipt":{k:v for k,v in (r.get("staging_update_receipt") or {}).items() if k in ("status","fred_id","source_series_id","source_sha256","added")}}
        res,e=got[code]
        if res is None:rec.update(status="SOURCE_FAILED",reason=e);reports.append(rec);continue
        m,v,h,ch,url=res
        rec.update(meta=m,source_sha256=ch,table_sha256=h,latest=max(v))
        try:
            a=site_history(r);b={period(x,f):y for x,y in v.items()};lo,hi=min(a),max(a);hist={x:y for x,y in b.items() if lo<=x<=hi}
            overlap=set(a)&set(hist);diff=[x for x in sorted(overlap) if a[x]!=hist[x]]
            tail=[(x,str(y)) for x,y in sorted(b.items()) if x>hi]
            rec.update(overlap=len(overlap),different=len(diff),missing=len(set(a)-set(hist)),extra=len(set(hist)-set(a)),tail=tail[-10:],tail_count=len(tail),examples=[[x,str(a[x]),str(hist[x])] for x in diff[-3:]])
            try:
                route_matches(r,code,m);contract="PRIOR_ROUTE"
            except Exception:
                try:contract="REVIEWED" if reviewed(r,c,i,code,m,len(overlap)) else "UNVERIFIED"
                except Exception:contract="UNVERIFIED"
            rec.update(contract=contract,status="EXACT" if a==hist else "HISTORY_REVIEW")
        except Exception as e:rec.update(status="DEFINITION_REVIEW",reason=str(e)[:250])
        reports.append(rec)
    print("FRED_REMAINING_AUDIT",json.dumps(reports,ensure_ascii=False),flush=True)
    Path("fred-remaining-audit.json").write_text(json.dumps(reports,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
