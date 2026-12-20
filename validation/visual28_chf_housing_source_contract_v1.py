"""Read-only housing source audit against authenticated 1240-series checkpoint."""
import argparse,csv,datetime as dt,hashlib,io,json,os,pathlib,re,urllib.request,urllib.parse
from decimal import Decimal as D
from openpyxl import load_workbook
from validation.visual28_checkpoint_v1 import load_lock,checkpoint,acquire
from validation.visual28_continuity_v1 import read
FSO="https://dam-api.bfs.admin.ch/hub/api/dam/assets/36929507/master"
FSO_YOY="https://dam-api.bfs.admin.ch/hub/api/dam/assets/36929506/master"
SECO="https://scheduler.swissdatas.ch/scheduled/ch-seco-gdp.csv"
META="https://scheduler.swissdatas.ch/scheduled/ch-seco-gdp.json"
def download(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"FXQuantResearch-official-housing-audit"}),timeout=45) as r:
        assert urllib.parse.urlparse(r.url).hostname==urllib.parse.urlparse(url).hostname
        raw=r.read(15_000_001)
    assert 0<len(raw)<=15_000_000
    return raw
def hash_(b):return hashlib.sha256(b).hexdigest()
def quarter(x):
    if isinstance(x,(dt.date,dt.datetime)):return f"{x.year:04}-Q{(x.month-1)//3+1}"
    s=str(x or "").strip()
    if m:=re.fullmatch(r"(\d{4})[- .]?Q?([1-4])",s,re.I):return f"{m[1]}-Q{m[2]}"
    if m:=re.fullmatch(r"(?:Q|T)?([1-4])[\s./-]+(\d{4})",s,re.I):return f"{m[2]}-Q{m[1]}"
    if m:=re.fullmatch(r"(\d{4})[-.]([01]\d)(?:[-.]([0-3]\d))?",s):
        month=int(m[2])
        if 1<=month<=12:return f"{m[1]}-Q{(month-1)//3+1}"
    return None
def shift(q,n):
    y,k=int(q[:4]),int(q[-1]);x=y*4+k-1+n;return f"{x//4:04}-Q{x%4+1}"
def val(x):
    try:
        v=D(str(x).strip().replace("'","").replace("\u00a0","").replace(",","."))
        return v if v.is_finite() else None
    except Exception:return None
def xlsx(raw,sheet='T2'):
    w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
    assert sheet in w.sheetnames,w.sheetnames
    t=w[sheet];rows=list(t.values)
    out={}
    for row in rows:
        k=quarter(row[0]);v=val(row[1]) if len(row)>1 else None
        if k and v is not None:
            assert k not in out
            out[k]=v
    return out,[[str(v)[:120] for v in r[:4]] for r in rows[:16]]
def seco(raw,meta):
    m=json.loads(meta)
    assert m["labels"]["type"]["real"]["en"]=="Real"
    assert "Investment in construction" in m["labels"]["structure"]["inv_constr"]["en"]
    assert "Construction" in m["labels"]["structure"]["constr"]["en"]
    labels=m["labels"]["seas_adj"]["csa"]["en"]
    assert "season" in labels.lower(),labels
    f=io.StringIO(raw.decode("utf-8-sig"))
    dialect=csv.Sniffer().sniff(f.read(4096),delimiters=",;\t");f.seek(0)
    reader=csv.DictReader(f,dialect=dialect);fields=reader.fieldnames
    assert fields and {"type","structure","seas_adj"}<=set(fields),fields
    series={"inv_constr":{},"constr":{}}
    date_cols=[k for k in fields if k.casefold() in ("time","date","period","time_period","quarter")]
    value_cols=[k for k in fields if k.casefold() in ("value","obs_value","values")]
    wide=[k for k in fields if quarter(k)]
    samples=[]
    for row in reader:
        key=row["structure"]
        if key not in series or row["type"]!="real" or row["seas_adj"]!="csa":continue
        samples.append({k:row[k] for k in fields[:8]}) if len(samples)<3 else None
        if len(date_cols)==len(value_cols)==1:
            seq=[(quarter(row[date_cols[0]]),val(row[value_cols[0]]))]
        elif wide:seq=[(quarter(k),val(row[k])) for k in wide]
        else:raise ValueError(f"Unknown CSV dates/values: {fields[:20]}")
        for q,v in seq:
            if q and v is not None:
                assert q not in series[key],q
                series[key][q]=v
    assert all(series.values()), {"fields":fields[:20],"samples":samples}
    return series,{"fields":fields[:20],"sample_rows":samples,"seasonal_definition":labels}
def growth(s,period):return {q:(v/s[shift(q,-period)]-1)*100 for q,v in s.items() if shift(q,-period) in s}
def compare(site,series,eps):
    old={quarter(t):D(str(v)) for t,v in zip(site["dates"],site["values"])}
    assert len(old)==site["observation_count"] and None not in old
    same=[q for q in old if q in series and abs(old[q]-series[q])<=eps]
    rev=[{"quarter":q,"old":str(old[q]),"official":str(series[q])} for q in old if q in series and q not in same]
    missing=sorted(set(old)-set(series))
    return {"label":site["label"],"count":len(old),"exact_or_tolerance":len(same),"revised":rev,"missing":missing,
            "official_first":min(series),"official_last":max(series),"official_last_value":str(series[max(series)]),
            "new_periods":sorted(q for q in series if q>max(old)),"eligible_for_append_only":len(same)==len(old),
            "source_observations":{q:str(v) for q,v in sorted(series.items())}}
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",type=pathlib.Path,required=True);a=p.parse_args()
    lock=load_lock(pathlib.Path("validation/visual28_checkpoint_lock_v1.json"))
    raw=acquire(lock["run"],lock["artifact"],lock["zip_sha256"],os.environ["GH_TOKEN"],lock["release_tag"],lock["asset_name"])
    h,_=checkpoint(raw,lock["zip_sha256"],lock["html_sha256"])
    data=read(h);rows={s["label"]:s for s in data["macro"]["CHF"]}
    sources={};results={};diagnostics={};errors={}
    impi=impi_yoy=seco_raw=meta=None
    for key,url in [("impi",FSO),("impi_yoy",FSO_YOY),("seco",SECO),("seco_meta",META)]:
        try:
            b=download(url);sources[key]={"url":url,"sha256":hash_(b),"bytes":len(b)}
            if key=="impi":impi=b
            elif key=="impi_yoy":impi_yoy=b
            elif key=="seco":seco_raw=b
            else:meta=b
        except Exception as e:errors[key]=str(e)
    try:
        assert impi is not None and impi_yoy is not None,"IMPI official downloads unavailable"
        levels,diag=xlsx(impi);diagnostics["impi"]=diag
        assert levels["2019-Q4"]==100 and abs(levels["2026-Q3"]-D("129.8226"))<=D(".0001")
        results["impi"]=compare(rows["Prezzi immobili residenziali · IMPI"],levels,D(".000001"))
        # Published YoY workbook and independent recomputation from the full index.
        pub,diag=xlsx(impi_yoy,'T4');diagnostics["impi_yoy"]=diag
        calc=growth(levels,4)
        assert abs(calc["2026-Q3"]-D("4.42237853359555"))<=D(".000001")
        common=set(pub)&set(calc);assert common
        diagnostics["impi_yoy_publisher_vs_calculated"]={"overlap":len(common),"max_difference_pp":str(max(abs(pub[q]-calc[q]) for q in common))}
        results["impi_yoy"]=compare(rows["Prezzi immobili residenziali · IMPI YoY"],calc,D(".000001"))
    except Exception as e:errors["impi_parse"]=repr(e)
    try:
        assert seco_raw is not None and meta is not None,"SECO official downloads unavailable"
        s,diag=seco(seco_raw,meta);diagnostics["seco"]=diag
        for key,label in [("inv_constr","Investimenti reali in costruzioni QoQ"),("constr","Valore aggiunto reale · Costruzioni QoQ")]:
            results[key]=compare(rows[label],growth(s[key],1),D(".000001"))
    except Exception as e:errors["seco_parse"]=repr(e)
    result={"research_only":True,"model_changed":False,"publication":False,"checkpoint":lock["run"],"sources":sources,"diagnostics":diagnostics,"results":results,"errors":errors}
    a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps({**result,"results":{k:{j:v for j,v in x.items() if j!="source_observations"} for k,x in results.items()}},ensure_ascii=False,indent=2))
    if len(results)!=4 or errors:raise SystemExit("Housing source contract incomplete")
if __name__=="__main__":main()
