"""StatCan official national CPI archive. Exact vector identity, append-only, reviewed historical rounding."""
import base64,copy,csv,io,zipfile,urllib.request
from urllib.parse import urlparse
from datetime import date
from decimal import Decimal,ROUND_HALF_EVEN,localcontext
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_statcan_derived_v1 import prior
URL="https://www150.statcan.gc.ca/n1/tbl/csv/18100004-eng.zip"
ORIGINAL_SHA="b54a2f1575a0e9f8f69b990453f22ebae6231444fcfd5f7f390103afdb41b144"
SPECS={
3:("v41690973","2.2","All-items",262,"CA_CPI_HEADLINE_YOY_history_value",()),
43:("v41691230","2.282","Services",778,"STATCAN_18100004_SERVICES_YOY",()),
101:("v41691108","2.139","Clothing and footwear",922,"v41691108",("1981-05",)),
104:("v41691153","2.201","Health and personal care",922,"v41691153",("1952-04",)),
105:("v41691170","2.219","Recreation, education and reading",922,"v41691170",("1958-07","1958-08","1958-09","1958-10"))}
def acquire(cutoff):
    try:
        req=urllib.request.Request(URL,headers={"User-Agent":"FX Quant Research validation/1.0"})
        with urllib.request.urlopen(req,timeout=60) as f:
            need(f.status==200 and urlparse(f.url).scheme=="https" and urlparse(f.url).hostname=="www150.statcan.gc.ca","official host")
            b=f.read(50_000_001)
        need(0<len(b)<=50_000_000,"bounded archive")
        return {"cutoff":cutoff.isoformat(),"url":URL,"sha":sha(b),"b64":base64.b64encode(b).decode()}
    except Exception as e:return {"cutoff":cutoff.isoformat(),"error":str(e)[:250]}
def parse(p,cutoff):
    need("b64" in p,p.get("error","source unavailable"))
    b=base64.b64decode(p["b64"],validate=True)
    need(p["url"]==URL and 0<len(b)<=50_000_000 and sha(b)==p["sha"],"archive identity")
    rows={i:{} for i in SPECS};flags={i:{} for i in SPECS};ids={s[0]:i for i,s in SPECS.items()}
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        members=[x for x in z.infolist() if x.filename=="18100004.csv"]
        need(len(members)==1 and members[0].file_size<900_000_000,"bounded member")
        with z.open(members[0]) as f:
            reader=csv.DictReader(io.TextIOWrapper(f,encoding="utf-8-sig"))
            need(set(reader.fieldnames or [])=={"REF_DATE","GEO","DGUID","Products and product groups","UOM","UOM_ID","SCALAR_FACTOR","SCALAR_ID","VECTOR","COORDINATE","VALUE","STATUS","SYMBOL","TERMINATED","DECIMALS"},"archive schema")
            for x in reader:
                i=ids.get(x["VECTOR"])
                if i is None:continue
                _,coord,title,*_=SPECS[i]
                need(x["GEO"]=="Canada" and x["DGUID"]=="2016A000011124" and x["COORDINATE"]==coord and x["Products and product groups"]==title and x["UOM"]=="2002=100" and x["UOM_ID"]=="17" and x["SCALAR_FACTOR"]=="units" and x["SCALAR_ID"]=="0","official dimensions")
                k=x["REF_DATE"]
                if not x["VALUE"] or ending(k,"M")>cutoff:continue
                q=Decimal(x["VALUE"]);need(q.is_finite() and q>0 and k not in rows[i],"unique positive index")
                rows[i][k]=q;flags[i][k]=(x["STATUS"],x["SYMBOL"],x["TERMINATED"])
    return rows,flags
def promote(d,current,receipt,linked):
    p=receipt.get("cad_cpi_archive_v1") or {};reports=[];rows=[]
    if not p:return rows,{"verified":0,"added":0,"rows":[]}
    try:cutoff=date.fromisoformat(p["cutoff"]);levels,flags=parse(p,cutoff);err=None
    except Exception as e:err=str(e)[:250]
    for i,(vid,coord,title,n,sid,ties) in SPECS.items():
        try:
            need(err is None,err or "source unavailable")
            s=current["macro"]["CAD"][i];need(d["macro"]["CAD"][i]==s and ("CAD",i) not in linked,"independent scope")
            need(s["source_series_id"]==sid and s["frequency"]=="monthly" and s["unit"]=="% YoY","site identity")
            pr=s.get("current_vintage_provenance") or {}
            if i>=101:
                need(pr["file_sha256"]==ORIGINAL_SHA and pr["dimension_key"]==vid and pr["dimensions"]["COORDINATE"]==coord and pr["transformation"]=="yoy","original archive identity")
            elif i==3:
                need(s["engine_series_id"]==sid and "base 2002=100" in s["history_note"] and "Statistics Canada" in s["history_note"],"headline provenance")
            else:
                need(pr["status"]=="OFFICIAL_PUBLISHED_HISTORY_NOT_PIT" and s["source_url"]=="https://www150.statcan.gc.ca/n1/daily-quotidien/261116/t001a-eng.htm","services provenance")
            a=history(s,"M");z=levels[i];b={};exact={}
            with localcontext() as ctx:
                ctx.prec=40
                for k,v in z.items():
                    q=prior(k,12)
                    if q not in z:continue
                    if i==3:b[k]=Decimal(str((float(v)/float(z[q])-1)*100))
                    elif i==43:b[k]=Decimal(str(round((float(v)-float(z[q]))/float(z[q])*100,1)))
                    else:
                        b[k]=((v-z[q])*100/z[q]).quantize(Decimal("0.1"),rounding=ROUND_HALF_EVEN)
                        exact[k]=(v-z[q])*100==z[q]*Decimal("6.25")
            window={k:v for k,v in b.items() if min(a)<=k<=max(a)}
            need(len(a)>=n and set(a)==set(window),"full historical coverage")
            delta=[k for k in sorted(a) if a[k]!=window[k]]
            if i==3:need(all(abs(a[k]-window[k])<=Decimal("0.000000000001") for k in delta),"headline numerical precision")
            elif i==43:need(not delta,"services historical revision")
            else:need(tuple(delta)==ties and all(exact[k] and a[k]==Decimal("6.3") and b[k]==Decimal("6.2") for k in ties),"unreviewed historical differences")
            tail=sorted(k for k in b if k>max(a));ordinal=lambda k:int(k[:4])*12+int(k[-2:])
            need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"monthly continuity")
            for k in tail:
                for q in (k,prior(k,12)):need(all(not x for x in flags[i][q]),"publisher quality or termination flag")
            if tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"] += [float(b[k]) for k in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,"M")==a|{k:b[k] for k in tail},"numeric roundtrip")
                out["staging_update_receipt"]={"status":"CAD_CPI_ARCHIVE_VERIFIED","source_url":URL,"source_sha256":p["sha"],"vector":vid,"historical_exact_ties_retained":list(ties),"first_release_PIT_certified":False,"observed_as_of":p["cutoff"],"added":len(tail)}
                d["macro"]["CAD"][i]=out;rows.append({"currency":"CAD","site_index":i,"label":s["label"],"state":"APPENDED","reason":"CAD_CPI_ARCHIVE_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"retained_ties":list(ties),"max_abs_difference":str(max((abs(a[k]-window[k]) for k in delta),default=0)),"latest":max(b),"source_sha":p["sha"]})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
