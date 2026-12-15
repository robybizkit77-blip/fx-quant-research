"""SECO registered unemployment, non-seasonally adjusted, table 17."""
import base64, copy, io, re
from datetime import date
from validation.visual28_continuity_v1 import need, sha
from validation.visual28_liquidity_batch_v1 import get

ROOT = "https://www.arbeit.swiss"
INDEX = ROOT + "/de/informationszentrum/arbeitsmarktstatistik-schweiz"
PATH = r"/api/media/fileservice/sdweb-docs-prod-arbeitswiss-files/files/\d{4}/\d{2}/\d{2}/[0-9a-f-]{36}\.pdf"

def acquire(day):
    try:
        index, digest = get(INDEX)
        files = re.findall(r'href="('+PATH+r')"[^>]*download="(\d{4}-\d{2})_Die_Lage_auf_dem_Arbeitsmarkt_DE.pdf"', index.decode())
        month = max(k for _, k in files)
        path, = [p for p, k in files if k == month]
        raw, h = get(ROOT+path)
        need(0 < len(raw) < 12000000 and sha(raw)==h, "SECO document")
        return dict(month=month, path=path, cutoff=day.isoformat(), sha=h, index_sha=digest,
                    pdf=base64.b64encode(raw).decode())
    except Exception as exc:
        return dict(error=str(exc)[:160])

def extract(ev):
    from pypdf import PdfReader
    need(re.fullmatch(PATH,ev["path"]), "SECO document path")
    raw=base64.b64decode(ev["pdf"],validate=True)
    need(sha(raw)==ev["sha"] and raw.startswith(b"%PDF"), "SECO digest")
    month=ev["month"]
    y,m=map(int,month.split("-"))
    need(date.fromisoformat(month+"-01").strftime("%Y-%m")==month<date.fromisoformat(ev["cutoff"]).strftime("%Y-%m"), "SECO period")
    doc=PdfReader(io.BytesIO(raw))
    table=doc.pages[17].extract_text()
    heading="Tabelle17: Arbeitslosenquote seit 2004"
    need(table.count(heading)==1 and "SECO" in table, "SECO table")
    lines=table.split(heading)[1].strip().splitlines()
    need(lines[0].split()=="Jan Feb Mrz Apr Mai Jun Jul Aug Sep Okt Nov Dez ø".split(), "SECO months")
    values=[]
    for year in range(2004,y+1):
        a=lines[year-2003].split()
        n=12 if year<y else m
        need(a[0]==str(year) and len(a)==1+n+int(n==12), "SECO year")
        need(all(re.fullmatch(r"\d,\d",x) for x in a[1:]),"SECO precision")
        values.extend(float(x.replace(",",".")) for x in a[1:1+n])
    rate=re.search(r"Arbeitslosenquote1\s+(\d,\d)\s+(\d,\d)",doc.pages[5].extract_text())
    need(rate and values[-2:]==[float(x.replace(",",".")) for x in reversed(rate.groups())],"SECO table 1")
    return values

def promote(data,current,receipt,linked):
    try:
        ev=receipt["seco_nsa_v1"]
        x=current["macro"]["CHF"][26]
        need(("CHF",26) not in linked and data["macro"]["CHF"][26]==x,"SECO scope")
        need((x["source_series_id"],x["unit"],x["frequency"])==("SECO tabella 17","% NSA","monthly"),"SECO identity")
        values=extract(ev)
        dates=[f"{2004+i//12}-{i%12+1:02d}-01" for i in range(len(values))]
        n=x["observation_count"]
        need(len(values)>=n>=274 and x["dates"]==dates[:n] and x["values"]==values[:n] and x["last_date"]==dates[n-1] and x["last_value"]==values[n-1],"SECO full history")
        added=len(values)-n
        rows=[]
        if added:
            out=copy.deepcopy(x)
            out.update(values=values,dates=dates,last_date=dates[-1],last_value=values[-1],observation_count=len(values))
            out["staging_update_receipt"]=dict(status="SECO_NSA_VERIFIED",source_url=ROOT+ev["path"],source_sha256=ev["sha"],prior_receipt=x.get("staging_update_receipt"),added=added,first_release_PIT_certified=False)
            rows.append(dict(currency="CHF",site_index=26,label=x["label"],state="APPENDED",reason="SECO_NSA_VERIFIED",added=added,revised=0))
            data["macro"]["CHF"][26]=out
        return rows,dict(verified=1,added=added,rows=[dict(currency="CHF",site_index=26,status="VERIFIED",added=added,overlap=n,latest=dates[-1],source=ROOT+ev["path"],sha=ev["sha"])])
    except Exception as exc:
        return [],dict(verified=0,added=0,rows=[dict(currency="CHF",site_index=26,status="BLOCKED_REVIEW",added=0,reason=str(exc)[:160])])
