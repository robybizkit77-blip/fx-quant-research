import csv,io,json,os,zipfile
from pathlib import Path
from decimal import Decimal
from urllib.parse import urlencode,urlparse
from validation.visual28_continuity_v1 import read,sha
from validation.visual28_ons_direct_bulk_v1 import fetch,FILES,download_archive,archive_period
from validation.visual28_eurostat_direct_bulk_v1 import history
def compare(a,b):
    common=sorted(set(a)&set(b));diff=[d for d in common if a[d]!=b[d]]
    return {"overlap":len(common),"missing":sorted(set(a)-set(b)),"different":len(diff),"max_abs":str(max((abs(a[d]-b[d]) for d in diff),default=Decimal(0))),"examples":[[d,str(a[d]),str(b[d])] for d in diff[-3:]],"tail":[[d,str(v)] for d,v in sorted(b.items()) if d>max(a)]}
with zipfile.ZipFile(Path(os.environ["RUNNER_TEMP"])/"visual28-verified-shadow-48644647381.zip") as z:raw=z.read("visual28.html")
assert sha(raw)=="e000b41b4e3cbd88a490d5fc2c084031d38db2a1a254137b915f182c8a84978a"
data=read(raw)
for name in ("ukea.csv","qna.csv"):
    n,res,err=fetch((name,FILES[name],[("IHYQ","Q"),("ABMI","Q")]))
    for i,code in [(30,"IHYQ"),(31,"ABMI")]:
        a=history(data["macro"]["GBP"][i],"Q")
        if res and (code,"Q") in res[4]:
            title,b=res[4][(code,"Q")]
            print("ONS_GDP_AUDIT",json.dumps({"i":i,"archive":name,"release":str(res[3]),"sha":res[1],"title":title,"site_last":max(a),"source_last":max(b),"missing_values":{d:str(a[d]) for d in set(a)-set(b)},"comparison":compare(a,b)}),flush=True)
        else:print("ONS_GDP_ERROR",name,i,err,flush=True)
name="ppi.csv"
src="https://www.ons.gov.uk/file?"+urlencode({"uri":urlparse(FILES[name]).path.rstrip("/")+"/"+name})
raw,h=download_archive(src)
rows=list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
titles=rows[0];header=next(r for r in rows if r and r[0].strip().lower()=="cdid")
for i in [50,51,53,54,56,57]:
    s=data["macro"]["GBP"][i];a=history(s,"M")
    candidates=[]
    for j,title in enumerate(titles):
        t=title.lower()
        if not (("ppi" in t or "producer price" in t) and ("growth" in t or "rate" in t or "%" in t or "change" in t)):continue
        if not (("input" in t and i in (50,51)) or ("output" in t and i in (53,54)) or ("import" in t and i in (56,57))):continue
        b={}
        for r in rows:
            if len(r)<=j:continue
            d=archive_period(r[0],"M")
            if d is None:continue
            try:v=Decimal(r[j].strip().replace(",",""))
            except Exception:continue
            if v.is_finite():b[d]=v
        if len(set(a)&set(b))>=len(a)*0.8:
            c=compare(a,b)
            candidates.append({"code":header[j],"title":title,**c})
    candidates.sort(key=lambda c:(len(c["missing"])+c["different"],Decimal(c["max_abs"])))
    print("ONS_PPI_RATE_AUDIT",json.dumps({"i":i,"n":len(a),"source_sha":h,"provenance":s.get("current_vintage_provenance"),"candidates":candidates[:3]},ensure_ascii=False),flush=True)
