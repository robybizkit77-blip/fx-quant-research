"""Research-only SNB bulletin history. No write to production, no forward fill.
Extract actual monthly columns from table 5.1; keep PDFs' hashes and vintages.
Quarterly publication cadence is not monthly availability.
"""
import argparse, datetime as dt, hashlib, json, pathlib, re, subprocess, tempfile
import urllib.request
from urllib.parse import urlparse

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
MONTH_RE = re.compile(r"\b(" + "|".join(MONTHS) + r")\b")
NUM = re.compile(r"(?<![\d.])[−–-]?\d+\.\d+(?!\d)")
KNOWN = {
    (2026, 2): {"2026-03": [2.7,3.2], "2026-04": [2.9,3.1], "2026-05":[2.9,3.1]},
    (2026, 3): {"2026-06": [3.0,3.0], "2026-07": [3.0,3.1], "2026-08":[3.0,3.1]},
    (2026, 4): {"2026-08": [3.3,3.1], "2026-09": [3.5,3.1], "2026-10":[3.2,3.1]},
}

def pdf_urls(year, quarter):
    name = f"quartbul_{year}_{quarter}_komplett"
    base = "https://www.snb.ch/public/"
    for kind, suffix in (("asset", "publications0_en"), ("publication", "0_en")):
        yield f"{base}{kind}/en/www-snb-ch/publications/quarterly-bulletin/{year}/{name}/{suffix}/{name}.en.pdf"

def download(year, quarter):
    errors = []
    for url in pdf_urls(year, quarter):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent":"FXQuantResearch-SNB-publication-audit/1.0"}),timeout=20) as res:
                if urlparse(res.url).hostname not in ("www.snb.ch","snb.ch"):
                    raise ValueError("unexpected redirect host")
                raw = res.read(15_000_001)
                if not raw.startswith(b"%PDF-") or len(raw)>15_000_000:
                    raise ValueError("not a bounded PDF")
                return url, raw
        except Exception as e:
            errors.append(str(e))
    raise RuntimeError("; ".join(errors))

def parse(raw, year, quarter):
    with tempfile.TemporaryDirectory() as d:
        pdf = pathlib.Path(d)/"bulletin.pdf"
        pdf.write_bytes(raw)
        txt = subprocess.check_output(["pdftotext","-layout",str(pdf),"-"], timeout=30).decode()
    pages = [p for p in txt.split("\f") if "MONETARY AGGREGATES AND BANK LOANS" in p.upper()
             and "Bank loans, total" in p and "Mortgage claims" in p]
    assert len(pages)==1, "unique table 5.1 not found"
    p=pages[0]
    assert "classification practices" in p and "domestic non-banks" in p, "definition footnotes absent"
    lines=p.splitlines()
    def unique(term):
        matches=[(i,l) for i,l in enumerate(lines) if term in l]
        assert len(matches)==1, term
        return matches[0]
    bi,b=unique("Bank loans, total")
    mi,m=unique("Mortgage claims")
    assert 0<mi-bi<4
    m1=[(i,l) for i,l in enumerate(lines[max(0,bi-12):bi],max(0,bi-12)) if re.search(r"\bM1\s",l)]
    assert len(m1)==1, "M1 column alignment"
    i,ref=m1[0]
    header=[l for l in lines[max(0,i-10):i] if len(list(MONTH_RE.finditer(l)))==3]
    assert len(header)==1, "three month labels not found"
    header=header[0]
    matches=list(MONTH_RE.finditer(header))
    # M1 has values in all monthly cells, establishes their right edges.
    anchors=[v.end() for v in NUM.finditer(ref)][-3:]
    assert len(anchors)==3 and min(b-a for a,b in zip(anchors, anchors[1:]))>=4
    for hit,anchor in zip(matches,anchors):
        assert abs(hit.end()-anchor)<=6, "month/column alignment"
    def cell(line, anchor):
        hits=[v for v in NUM.finditer(line) if abs(v.end()-anchor)<=2]
        assert len(hits)<=1, "ambiguous cell"
        if not hits:
            return None
        return float(hits[0].group().replace("−","-").replace("–","-"))
    rows={}
    prev=-1
    for hit,anchor in zip(matches,anchors):
        month=MONTHS.index(hit.group())+1
        # Latest reference month cannot be later than quarter publication month.
        y=year-1 if month>quarter*3 else year
        seq=y*12+month
        assert seq>prev and (year*12+quarter*3)-seq<=5, "invalid header chronology"
        prev=seq
        rows[f"{y:04}-{month:02}"]=[cell(b,anchor),cell(m,anchor)]
    actual={k:v for k,v in rows.items() if None not in v}
    if (year,quarter) in KNOWN:
        assert actual==KNOWN[year,quarter], (year,quarter,"official manual check mismatch",actual)
    return rows, "\n".join([header,ref,b,m])

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--start",type=int,default=2024)
    parser.add_argument("--end",type=int,default=2026)
    parser.add_argument("--output",type=pathlib.Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    vintages, latest, revisions, errors = {}, {}, [], {}
    for year in range(args.start,args.end+1):
        for quarter in range(1,5):
            ident=f"{year}-Q{quarter}"
            try:
                url,raw=download(year,quarter)
                rows,evidence=parse(raw,year,quarter)
                vintages[ident]={"source":url,"sha256":hashlib.sha256(raw).hexdigest(),"monthly_cells":rows,"table_rows":evidence}
                for month,row in rows.items():
                    if None in row:
                        continue
                    if month in latest and latest[month]["values"]!=row:
                        revisions.append({"month":month,"before":latest[month],"after":{"vintage":ident,"values":row}})
                    latest[month]={"vintage":ident,"values":row}
            except Exception as e:
                errors[ident]=str(e)
    expected=[f"{y:04}-{m:02}" for y in range(args.start,args.end+1) for m in range(1,13) if (y,m)<=(args.end,10)]
    gaps=[m for m in expected if m not in latest]
    report={"status":"RESEARCH_ONLY_HOLD","publication_authorized":False,"model_changed":False,
            "units":"adjusted YoY percent, domestic total bank loans and mortgage claims", "vintages":vintages,
            "latest":latest,"revisions":revisions,"errors":errors,"missing_months":gaps,
            "verified_bulletins":len(vintages),"complete_months":len(latest),
            "coverage_in_target":{"present":len(expected)-len(gaps),"expected":len(expected)},
            "note":"Quarterly publication. No fill; no substitution for monthly stock-growth model. Historical vintage date bounds need separate validation."}
    (args.output/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False))
    print(json.dumps({k:v for k,v in report.items() if k not in ("vintages","latest","revisions")},indent=2))
    if not all(f"{y}-Q{q}" in vintages for y,q in KNOWN):
        raise SystemExit("Required 2026 cross-checks failed; inspect report.")

if __name__=="__main__":
    main()
