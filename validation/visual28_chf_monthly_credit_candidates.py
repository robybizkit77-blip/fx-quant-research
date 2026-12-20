"""Read-only comparison of official monthly SNB credit candidates.
No replacement, ranking, seasonal adjustment, interpolation, or deployment.
Current revised history is not point-in-time. All sources are SNB.
"""
import csv, hashlib, io, json, math, pathlib, re, statistics, sys, urllib.parse, urllib.request
from decimal import Decimal as D

BASE="https://data.snb.ch/api/cube/"
CUTOFF="2026-11"
VINTAGE={"2026-03":[2.9,3.1],"2026-04":[2.9,3.1],"2026-06":[3.0,3.1],"2026-07":[3.0,3.1],"2026-08":[3.3,3.1],"2026-09":[3.5,3.1],"2026-10":[3.2,3.1]}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"FXQuantResearch-official-source-audit/1.0"}),timeout=30) as r:
        assert urllib.parse.urlparse(r.url).hostname=="data.snb.ch", "redirect outside SNB"
        raw=r.read(8_000_001)
    assert len(raw)<=8_000_000
    return raw

def source(cube,dims,cutoff=CUTOFF):
    query=urllib.parse.urlencode({"dimSel":",".join(k+"("+v+")" for k,v in dims.items()),"fromDate":"2015-01","toDate":cutoff})
    root=BASE+cube+"/data/"
    urls={f:root+f+"/en?"+query for f in ("csv","json")}
    js=get(urls["json"]); rb=get(urls["csv"])
    rows=json.loads(js,parse_float=D,parse_int=D)["timeseries"]
    assert len(rows)==1
    row=rows[0];meta=row["metadata"]
    key="EPB@SNB."+cube+"{"+",".join(dims.values())+"}"
    assert (meta["key"],meta["frequency"],meta["scale"],meta["unit"])==(key,"P1M","","In CHF millions"),meta
    x={}
    for v in row["values"]:
        if v.get("value") is None:continue
        d,q=v["date"],v["value"]
        assert re.fullmatch(r"\d{4}-\d{2}",d) and d<=cutoff and d not in x and q.is_finite() and q>0
        x[d]=q
    table=list(csv.reader(io.StringIO(rb.decode("utf-8-sig")),delimiter=";"))
    heads=[i for i,t in enumerate(table) if set(dims)|{"Date","Value"}<=set(t)]
    assert len(heads)==1
    j=heads[0];y={}
    for cells in table[j+1:]:
        if not cells or not any(cells):continue
        f=dict(zip(table[j],cells))
        assert all(f[k]==v for k,v in dims.items())
        d,q=f["Date"],f["Value"]
        if not q:continue
        assert d not in y
        y[d]=D(q)
    assert x and set(x)==set(y) and all(abs(x[d]-y[d])<=D("0.000001") for d in x)
    return x,{"key":key,"metadata":meta,"dimensions":row["header"],"urls":urls,
              "hashes":{"csv":hashlib.sha256(rb).hexdigest(),"json":hashlib.sha256(js).hexdigest()},"two_format_observations":len(x),
              "publishing_date":next((t[1] for t in table if t and t[0]=="PublishingDate"),None)}

def shift(s,n):
    y,m=map(int,s.split("-"));q=y*12+m-1+n
    return f"{q//12:04}-{q%12+1:02}"

def growth(s,period):
    return {d:float((v/s[shift(d,-period)]-1)*100) for d,v in s.items() if shift(d,-period) in s}

def report(s,ref,definition):
    a=sorted(s);expect=[shift(a[0],i) for i in range((int(a[-1][:4])-int(a[0][:4]))*12+int(a[-1][5:])-int(a[0][5:])+1)]
    yy=growth(s,12);mm=growth(s,1);comp={d:{"raw_yoy":round(yy[d],4),"official_adjusted_yoy":v,"difference_pp":round(yy[d]-v,4)} for d,v in ref.items() if d in yy}
    means={m:round(statistics.mean(v for d,v in mm.items() if d[5:]==m),5) for m in sorted(set(d[5:] for d in mm))}
    return {"definition":definition,"first":a[0],"last":a[-1],"count":len(a),"missing_months":sorted(set(expect)-set(a)),
            "monthly_growth_means_by_calendar_month":means,"monthly_growth_sd":round(statistics.stdev(mm.values()),5),
            "comparison":comp,"mae_pp":round(statistics.mean(abs(v["difference_pp"]) for v in comp.values()),4) if comp else None,
            "eligible_for_original_model":False,"observations":{d:str(s[d]) for d in a}}

def survey_specs():
    # Discover exact published series and select only by official English headers.
    q=urllib.parse.urlencode({"dimSel":"D0(AV1),D1(I)","fromDate":"2026-09","toDate":"2026-09"})
    raw=get(BASE+"bakredinausbm/data/json/en?"+q)
    found={}
    catalogue=[]
    for row in json.loads(raw)["timeseries"]:
        m=row["metadata"]; h={x["dim"]:x["dimItem"] for x in row["header"]}
        catalogue.append({"key":m["key"],"headers":h})
        if h.get("Bank category")!="Banks in Switzerland" or h.get("Domestic and foreign")!="Domestic":continue
        if h.get("Utilisation and credit lines","").casefold()!="utilisation":continue
        label=h.get("Type of loan","").casefold()
        code={"total loans":"survey_total","mortgage loans":"survey_mortgage","other loans":"survey_other"}.get(label)
        if not code:continue
        k=re.fullmatch(r"EPB@SNB\.bakredinausbm\{([^}]+)\}",m["key"])
        assert k and code not in found
        found[code]=("bakredinausbm",dict(zip(("D0","D1","D2","D3"),k.group(1).split(","))))
    return found,catalogue

def main(out):
    evidence={};series={};errors={}
    specs=[
        ("balance_mortgages","babilpobm",{"D0":"HYP","INLANDAUSLAND":"I","WAEHRUNG":"T","BANKENGRUPPE":"A40"}),
        ("balance_customer_claims","babilpobm",{"D0":"FKU","INLANDAUSLAND":"I","WAEHRUNG":"T","BANKENGRUPPE":"A40"}),
    ]
    catalogue=[]
    try:
        found,catalogue=survey_specs()
        specs.extend((name,*spec) for name,spec in found.items())
        for name in ("survey_total","survey_mortgage","survey_other"):
            if name not in found:errors[name]="No exact utilisation series found by official metadata"
    except Exception as e:
        errors["survey_catalogue"]=str(e)
    for name,cube,dims in specs:
        try:
            s,m=source(cube,dims);series[name]=s;evidence[name]=m
        except Exception as e:
            errors[name]=str(e)
    target={d:v[0] for d,v in VINTAGE.items()};mort={d:v[1] for d,v in VINTAGE.items()}
    candidates={}
    if "balance_mortgages" in series and "balance_customer_claims" in series:
        a,b=series["balance_mortgages"],series["balance_customer_claims"];assert set(a)==set(b)
        candidates["balance_domestic_sum"]=report({d:a[d]+b[d] for d in a},target,"All-bank domestic mortgage assets plus domestic customer claims; not adjusted for classification, not necessarily total bank lending.")
        candidates["balance_mortgages"]=report(a,mort,"Raw domestic mortgage balance-sheet stock, not classification-adjusted.")
    for name,ref in [("survey_total",target),("survey_mortgage",mort)]:
        if name in series:
            candidates[name]=report(series[name],ref,"SNB KRED sample survey, utilisation. Definition must be confirmed from official headers; not all-bank aggregate and not proven adjusted.")
    identities={}
    if all(k in series for k in ("survey_total","survey_mortgage","survey_other")):
        a,b,c=(series[k] for k in ("survey_total","survey_mortgage","survey_other"))
        common=set(a)&set(b)&set(c)
        identities["survey_total_vs_components"]={"overlap":len(common),"max_absolute_difference_million":str(max(abs(a[d]-b[d]-c[d]) for d in common)) if common else None}
    result={"status":"RESEARCH_ONLY_HOLD","model_changed":False,"published":False,"first_release_pit_certified":False,
            "source_evidence":evidence,"survey_catalogue":catalogue,"errors":errors,"candidates":candidates,"component_check":identities,
            "note":"Published SNB quarterly bulletin comparison uses actual monthly cells, with missing months omitted. Raw YoY proximity is not equivalence or seasonal-adjustment certification."}
    out.write_text(json.dumps(result,indent=2,ensure_ascii=False,default=str))
    print(json.dumps({"errors":errors,"candidate_summary":{k:{j:v for j,v in x.items() if j!="observations"} for k,x in candidates.items()},"component_check":identities,
                      "source_headers":{k:v["dimensions"] for k,v in evidence.items()},"survey_catalogue":catalogue},indent=2,ensure_ascii=False))
    if "balance_domestic_sum" not in candidates:raise SystemExit("Required balance sheet source failed")

if __name__=="__main__":
    main(pathlib.Path(sys.argv[1]))
