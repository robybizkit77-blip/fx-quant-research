import csv,io,json,os,zipfile
from pathlib import Path
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_continuity_v1 import read,sha,links
from validation.visual28_fred_direct_bulk_v1 import fetch,site_history
from validation.visual28_liquidity_batch_v1 import get
SPECS=[("USD",45,"QUSHAM770A"),("EUR",39,"QXMHAM770A"),("GBP",36,"QGBHAM770A"),("CHF",32,"QCHHAM770A"),("AUD",30,"QAUHAM770A"),("NZD",40,"QNZHAM770A")]
def parse(raw,code):
    rd=csv.reader(io.StringIO(raw.decode("utf-8-sig")));header=next(rd)
    assert len(header)==2 and header[0].lower() in ("date","observation_date") and header[1].startswith(code),str(header)
    return {d:Decimal(v) for d,v in rd if v not in ("",".","NA","N/A")}
def audit(spec):
    c,i,code=spec;r=data["macro"][c][i];a=site_history(r)
    result={"c":c,"i":i,"code":code,"n":len(a),"linked":(c,i) in linked,"label":r["label"],"unit":r["unit"],"route":r.get("external_sync_route")}
    try:
        m,t,h,url=fetch(code)
        u="https://fred.stlouisfed.org/graph/fredgraph.csv?id="+code+"&cosd=1900-01-01"
        raw,hs=get(u);b=parse(raw,code)
        assert all(b.get(k)==v for k,v in t.items()),"current CSV/table mismatch"
        result.update(meta=m,current_sha=hs,table_sha=h,overlap=len(set(a)&set(b)),revisions=sum(a[k]!=b[k] for k in set(a)&set(b)),missing=len(set(a)-set(b)),tail=[(k,str(b[k])) for k in sorted(b) if k>max(a)])
        for vintage in ("2026-11-30","2026-11-16"):
            try:
                u="https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="+code+"&cosd=1900-01-01&vintage_date="+vintage
                raw,hs=get(u);old=parse(raw,code)
                result.setdefault("prior",[]).append({"vintage":vintage,"sha":hs,"n":len(old),"overlap":len(set(a)&set(old)),"missing":len(set(a)-set(old)),"different":sum(a[k]!=old[k] for k in set(a)&set(old))})
            except Exception as e:result.setdefault("prior",[]).append({"vintage":vintage,"error":str(e)[:250]})
    except Exception as e:result["error"]=str(e)[:250]
    return result
if __name__=="__main__":
    with zipfile.ZipFile(Path(os.environ["RUNNER_TEMP"])/"visual28-verified-shadow-48640208300.zip") as z:raw=z.read("visual28.html")
    assert sha(raw)=="5b2a1ff6dc9511a3a12c049537c8865f0ba7bfe31570648bc0ce0b5b810b327e"
    data=read(raw);linked=links(raw,data)
    with ThreadPoolExecutor(max_workers=4) as pool:r=list(pool.map(audit,SPECS))
    print("BIS_VINTAGE_AUDIT",json.dumps(r,ensure_ascii=False),flush=True)
    Path("bis-vintage-audit.json").write_text(json.dumps(r,indent=2,ensure_ascii=False))
