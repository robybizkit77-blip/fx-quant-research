import csv,io,json,os,zipfile,calendar
from pathlib import Path
from datetime import date
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_continuity_v1 import read,sha,links
from validation.visual28_fred_direct_bulk_v1 import fetch
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[[\"EUR\",35,\"CLV10MNACB1GQSCAEA20Q\",\"PIL reale · crescita trimestrale\",\"% QoQ SA\",\"quarterly\"],[\"EUR\",36,\"CLV10MNACB1GQSCAEA20Q\",\"PIL reale · livello\",\"Millions of chained 2010 EUR SA / calendar adjusted\",\"quarterly\"],[\"GBP\",32,\"NAEXKP02GBQ657S\",\"Consumi privati reali · crescita trimestrale (conti nazionali)\",\"% QoQ, SA\",\"quarterly\"],[\"GBP\",33,\"NAEXKP04GBQ657S\",\"Investimenti fissi lordi reali · crescita trimestrale\",\"% QoQ, SA\",\"quarterly\"],[\"JPY\",3,\"CPALTT01JPM659N\",\"CPI headline\",\"Percent YoY\",\"monthly\"],[\"JPY\",4,\"LRUNTTTTJPM156S\",\"Disoccupazione\",\"%\",\"monthly\"],[\"JPY\",36,\"LCEAMN01JPQ659S\",\"Salari orari manifatturieri · crescita annua\",\"% YoY\",\"quarterly\"],[\"CAD\",6,\"LRUNTTTTCAM156S\",\"Disoccupazione\",\"%\",\"monthly\"],[\"CAD\",31,\"NAEXKP02CAQ657S\",\"Consumi privati reali · crescita trimestrale (conti nazionali)\",\"% QoQ, SA\",\"quarterly\"],[\"NZD\",2,\"CPALTT01NZQ659N\",\"CPI headline\",\"% YoY\",\"quarterly\"],[\"NZD\",8,\"LRUNTTTTNZQ156S\",\"Disoccupazione\",\"%\",\"quarterly\"],[\"NZD\",32,\"NAEXKP01NZQ657S\",\"PIL reale · indice di volume derivato\",\"Index 2005 Q1=100\",\"quarterly\"],[\"NZD\",36,\"NAEXKP04NZQ657S\",\"Investimenti fissi lordi reali · crescita trimestrale\",\"% QoQ, SA\",\"quarterly\"]]")
def csvparse(raw,code):
    rd=csv.reader(io.StringIO(raw.decode("utf-8-sig")));header=next(rd)
    assert len(header)==2 and header[0].lower() in ("date","observation_date") and header[1].startswith(code),str(header)
    out={}
    for d,v in rd:
        if v in ("",".","NA","N/A"):continue
        assert d not in out
        out[d]=Decimal(v)
    return out
def fetch_one(code):
    result={}
    try:
        m,t,h,u=fetch(code);result.update(meta=m,table_sha=h,table=t)
    except Exception as e:result["table_error"]=str(e)[:250]
    for key,url in [("csv","https://fred.stlouisfed.org/graph/fredgraph.csv?id="+code+"&cosd=1900-01-01"),("prior","https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="+code+"&cosd=1900-01-01&vintage_date=2026-11-30")]:
        try:
            raw,h=get(url);result[key]=csvparse(raw,code);result[key+"_sha"]=h
        except Exception as e:result[key+"_error"]=str(e)[:250]
    return code,result
def normalize(d,f):
    if len(d)==7:d+="-01"
    t=date.fromisoformat(d)
    if f=="quarterly":return date(t.year,((t.month-1)//3)*3+1,1).isoformat()
    return t.isoformat()
def compare(a,b):
    common=sorted(set(a)&set(b));diff=[(d,a[d],b[d]) for d in common if a[d]!=b[d]]
    return {"overlap":len(common),"missing":sorted(set(a)-set(b)),"different":len(diff),"max_abs":str(max((abs(x-y) for d,x,y in diff),default=Decimal(0))),"over_5e_7":sum(abs(x-y)>Decimal("0.00000051") for d,x,y in diff),"examples":[[d,str(x),str(y)] for d,x,y in diff[-3:]],"tail":[[d,str(v)] for d,v in sorted(b.items()) if d>max(a)]}
def transform(b,a,c,i):
    if (c,i)==("EUR",35):
        ds=sorted(b);return {d:(b[d]/b[ds[j-1]]-1)*100 for j,d in enumerate(ds) if j}
    if (c,i)==("NZD",32):
        out={min(a):Decimal(100)}
        for d in sorted(b):
            if d>min(a):out[d]=out[max(out)]*(1+b[d]/100)
        return out
    return b
if __name__=="__main__":
    with zipfile.ZipFile(Path(os.environ["RUNNER_TEMP"])/"visual28-verified-shadow-48642633728.zip") as z:raw=z.read("visual28.html")
    assert sha(raw)=="f28f4a377a5b0e4e5ecdd15d74fce26535a1fe3a197b00624a2584f0d2703a96"
    d=read(raw);linked=links(raw,d)
    with ThreadPoolExecutor(max_workers=4) as pool:got=dict(pool.map(fetch_one,sorted({s[2] for s in SPECS})))
    reports=[]
    for c,i,code,label,unit,f in SPECS:
        r=d["macro"][c][i];a={normalize(x,f):Decimal(str(v)) for x,v in zip(r["dates"],r["values"])}
        assert len(a)==len(r["dates"]) and (label,unit,f)==(r["label"],r["unit"],r["frequency"])
        z=got[code];rec={"c":c,"i":i,"code":code,"n":len(a),"linked":(c,i) in linked,"meta":z.get("meta"),"source":r["source_url"],"route":r.get("external_sync_route"),"date_examples":[r["dates"][0],r["dates"][-1]]}
        for k in ("table","csv","prior"):
            if k in z:rec[k]=compare(a,transform(z[k],a,c,i));rec[k+"_sha"]=z[k+"_sha"]
            else:rec[k+"_error"]=z.get(k+"_error")
        if "table" in z and "csv" in z:
            t=z["table"];v=z["csv"];rec["table_csv"]=compare(t,v)
        reports.append(rec)
    print("FRED_PRECISION_AUDIT",json.dumps(reports,ensure_ascii=False),flush=True)
    Path("fred-precision-audit.json").write_text(json.dumps(reports,ensure_ascii=False,indent=2))
