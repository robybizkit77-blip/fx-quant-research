"""SNB company survey: original quarterly reports, two distinct horizons."""
import base64,copy,io,re
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,format_period
SPECS=[{"i":45,"id":"CH_SNB_COMPANY_TALKS_INFL_6_12M","label":"BNS imprese · inflazione attesa 6–12 mesi"},{"i":46,"id":"CH_SNB_COMPANY_TALKS_INFL_3_5Y","label":"BNS imprese · inflazione attesa 3–5 anni"}]
def url(y,q):
    stem=f"quartbul_{y}_{q}_konj"
    return f"https://www.snb.ch/public/asset/en/www-snb-ch/publications/business-cycle-signals/{y}/{stem}/publications0_en/{stem}.en.pdf"
def acquire(cutoff):
    periods=[(y,q) for y in range(2021,cutoff.year+1) for q in range(1,5) if (y,q)>=(2021,4) and date(y,q*3,1)<=cutoff]
    def fetch(t):
        y,q=t;key=f"{y}-Q{q}"
        try:
            b,h=get(url(y,q));need(b.startswith(b"%PDF-") and len(b)<=8_000_000 and sha(b)==h,"PDF identity")
            return key,{"b64":base64.b64encode(b).decode(),"sha":h}
        except Exception as e:return key,{"error":str(e)[:250]}
    with ThreadPoolExecutor(max_workers=6) as ex:rows=dict(ex.map(fetch,periods))
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def extract(b):
    from pypdf import PdfReader
    pdf=PdfReader(io.BytesIO(b));need(0<len(pdf.pages)<=40,"page bound")
    for page in pdf.pages:
        t=" ".join((page.extract_text() or "").replace("\u00ad","").split())
        t=re.sub(r"infl\s+ation","inflation",t,flags=re.I)
        m=re.search(r"INFLATION EXPECTATIONS",t)
        if not m:continue
        s=t[m.start():m.start()+4000]
        if not re.search(r"company representatives",s,re.I):continue
        a=re.search(r"average for the next (?:six|6) to (?:twelve|12) months(?:\s*\([^)]*\))?\s*(?:is(?: now)?|remains unchanged at)\s+(\d+(?:\.\d+)?)%",s,re.I)
        h=re.search(r"inflation expectations over a (?:three|3) to (?:five|5)-\s*year horizon",s,re.I)
        need(a and h,"two survey horizons")
        z=s[h.end():h.end()+160]
        c=re.match(r"\s*have thus risen from \d+(?:\.\d+)?% to (\d+(?:\.\d+)?)%",z,re.I)
        if not c:c=re.match(r"\s*(?:are(?: stable at)?|remain(?: virtually)? (?:stable|unchanged)(?:, likewise)? at|have also declined(?: slightly)?, now averaging|have declined marginally, now averaging|now average)\s+(\d+(?:\.\d+)?)%",z,re.I)
        need(c,"long horizon value")
        return Decimal(a[1]),Decimal(c[1])
    raise ValueError("company expectations paragraph not located")
def promote(d,current,receipt,linked):
    ev=receipt.get("snb_expectations_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    z=[{},{}];errors={}
    for k,r in ev["rows"].items():
        try:
            b=base64.b64decode(r["b64"],validate=True);need(b.startswith(b"%PDF-") and len(b)<=8_000_000 and sha(b)==r["sha"],"receipt digest")
            for j,v in enumerate(extract(b)):z[j][k]=v
        except Exception as e:errors[k]=r.get("error",str(e))[:250]
    for j,p in enumerate(SPECS):
        try:
            i=p["i"];s=current["macro"]["CHF"][i];need(d["macro"]["CHF"][i]==s and ("CHF",i) not in linked,"independent scope")
            need((s["source_series_id"],s["label"],s["frequency"],s["unit"])==(p["id"],p["label"],"quarterly","% a/a"),"identity")
            a=history(s,"Q");need(all(k in z[j] and a[k]==z[j][k] for k in a),"complete exact overlap: "+str([(k,str(a[k]),str(z[j].get(k)),errors.get(k)) for k in a if a[k]!=z[j].get(k)])[:200])
            tail=sorted(k for k in z[j] if k>max(a));ordinal=lambda k:int(k[:4])*4+int(k[-1])
            need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"quarter continuity")
            if tail:
                out=copy.deepcopy(s);out["dates"] += [f"{k[:4]}-{1+3*(int(k[-1])-1):02d}" for k in tail];out["values"] += [float(z[j][k]) for k in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,"Q")==a|{k:z[j][k] for k in tail},"roundtrip")
                out["staging_update_receipt"]={"status":"SNB_ORIGINAL_BULLETIN","as_of":ev["cutoff"],"source_sha256":{k:ev["rows"][k]["sha"] for k in tail}}
                d["macro"]["CHF"][i]=out;rows.append({"currency":"CHF","site_index":i,"label":p["label"],"state":"APPENDED","reason":"SNB_ORIGINAL_BULLETIN","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(a|z[j])})
        except Exception as e:reports.append({"i":p["i"],"status":"BLOCKED_REVIEW","reason":str(e)[:350],"added":0})
    return rows,{"verified":sum(r["status"].startswith("VERIFIED") for r in reports),"added":sum(r["added"] for r in reports),"rows":reports,"source_errors":errors}
