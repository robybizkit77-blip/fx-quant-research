"""Three ESRI confidence and MLIT national residential property histories with prior editions preserved."""
import base64,copy,csv,io,json,re,zipfile,xml.etree.ElementTree as ET
from datetime import date,timedelta
from decimal import Decimal,ROUND_HALF_UP
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period,period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[{\"currency\":\"JPY\",\"i\":42,\"source\":\"https://www.esri.cao.go.jp/en/stat/shouhi/shouhi2.xlsx\",\"source_sha\":\"1e6d1a5abfa3bbde97d6f3b78156a684ea67a23639367df3287cec6578d3ebd2\",\"linked\":false,\"n\":94,\"overlap\":94,\"missing\":0,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0.0\",\"examples\":[],\"tail\":[[\"2026-11\",\"34.5\"]],\"added\":1,\"old\":\"1dff315f987a0e4ef85a2e1d3c0af8ade5c1071d835c462ef0281424b2fadd50\",\"current\":\"8fc903924a11d7d3d2087c1b367ed54592cab2e8f819f2890a56a73435e6c3ef\",\"label\":\"Fiducia consumatori — ESRI\",\"unit\":\"Punti indice\",\"id\":\"ESRI_CI_L6_CONSUMER_CONFIDENCE\",\"provenance\":{\"status\":\"OFFICIAL_ARCHIVE_USER_SUPPLIED_NOT_PIT\",\"as_of\":\"2026-11-30\",\"source_url\":\"https://www.esri.cao.go.jp/en/stat/shouhi/shouhi2.xlsx\",\"filename\":\"shouhi2.xlsx\",\"sha256\":\"96e9c83cf0e5321fde40303721e02245706173e102f3dc17c587ffc43de55986\",\"method\":\"Table 2, colonna E: famiglie di almeno due persone, indice destagionalizzato\"}},{\"currency\":\"JPY\",\"i\":67,\"source\":\"https://www.mlit.go.jp/totikensangyo/content/001473668.xlsx\",\"source_sha\":\"ec2d9ba87d645e769548d4e397767d16c355104edbc7fdeab798a7ed46d80a94\",\"linked\":false,\"n\":217,\"overlap\":217,\"missing\":0,\"extra\":0,\"different\":138,\"max_abs_difference\":\"0.3058\",\"examples\":[[\"2026-01\",\"147.1966\",\"147.0272\"],[\"2026-02\",\"147.5637\",\"147.4671\"],[\"2026-03\",\"147.7348\",\"147.5466\"],[\"2026-04\",\"149.1345\",\"148.9623\"]],\"tail\":[[\"2026-05\",\"149.7954\"],[\"2026-06\",\"149.5229\"],[\"2026-07\",\"151.3793\"],[\"2026-08\",\"148.5858\"]],\"added\":4,\"old\":\"5da46dd21c8f29750661f65c7be76f7c4d1eab62e17b8eb554de53d2f9f98614\",\"current\":\"622bca0ec873c2b43f32263babc7f0df9caee4f87e828414fa28136b18efc2d6\",\"label\":\"Prezzi immobili residenziali · indice MLIT SA\",\"unit\":\"Index 2010=100, SA\",\"id\":\"MLIT_JP_RPP_SA\",\"provenance\":{\"source_file\":\"001473668.xlsx\",\"sha256\":\"c9e579bcb91ad4ff328f3212923defc0741ee4b820281e11e23b5e99e3e8d7c1\",\"sheet\":\"全国Japan季節調整\",\"column\":\"B\",\"definition\":\"Nationwide residential property price index, seasonally adjusted\",\"source_url\":\"https://www.mlit.go.jp/totikensangyo/content/001473668.xlsx\",\"as_of\":\"2026-12-01\",\"first_date\":\"2008-04-01\",\"last_date\":\"2026-04-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"last_month_sample_count\":5854,\"latest_observation_may_be_revised\":true}},{\"currency\":\"JPY\",\"i\":68,\"source\":\"https://www.mlit.go.jp/totikensangyo/content/001473668.xlsx\",\"source_sha\":\"ec2d9ba87d645e769548d4e397767d16c355104edbc7fdeab798a7ed46d80a94\",\"linked\":false,\"n\":205,\"overlap\":205,\"missing\":0,\"extra\":0,\"different\":3,\"max_abs_difference\":\"0.40\",\"examples\":[[\"2026-02\",\"3.09\",\"2.98\"],[\"2026-03\",\"1.03\",\"0.79\"],[\"2026-04\",\"5.17\",\"4.77\"]],\"tail\":[[\"2026-05\",\"4.75\"],[\"2026-06\",\"3.66\"],[\"2026-07\",\"5.06\"],[\"2026-08\",\"2.34\"]],\"added\":4,\"old\":\"64ed738c20d9ffb8e6d4d2bb20f5f4d4869894cfdcb8217e7df414b8ccf5077f\",\"current\":\"46c6de010be6a50dfba86108a8496803d32cce41fa5b986bc0a921da80772489\",\"label\":\"Prezzi immobili residenziali · MLIT YoY\",\"unit\":\"% YoY, NSA\",\"id\":\"MLIT_JP_RPP_YOY\",\"provenance\":{\"source_file\":\"001473668.xlsx\",\"sha256\":\"c9e579bcb91ad4ff328f3212923defc0741ee4b820281e11e23b5e99e3e8d7c1\",\"sheet\":\"全国Japan原系列\",\"column\":\"C\",\"definition\":\"Nationwide residential property price index, official year-on-year change, not seasonally adjusted\",\"source_url\":\"https://www.mlit.go.jp/totikensangyo/content/001473668.xlsx\",\"as_of\":\"2026-12-01\",\"first_date\":\"2009-04-01\",\"last_date\":\"2026-04-01\",\"status\":\"CURRENT_ARCHIVE_NOT_POINT_IN_TIME\",\"automatic_sync_approved\":false,\"last_month_sample_count\":5854,\"latest_observation_may_be_revised\":true}}]")
SPECS.append({"i":26,"source":"https://www.e-stat.go.jp/stat-search/file-download?fileKind=1&statInfId=000040270648","label":"Consumi reali famiglie · variazione annua","unit":"% a/a reale"})
UNEMP_FRED="https://fred.stlouisfed.org/graph/fredgraph.csv?id=LRUNTTTTJPM156S"
UNEMP_RELEASE="https://www.stat.go.jp/data/roudou/sokuhou/tsuki/index.html"
STATUS="JP_ACTIVITY_HOUSING_REVIEWED_VERIFIED"
NS={"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
def acquire(d,cutoff):
    rows={}
    for u in sorted({p["source"] for p in SPECS}|{UNEMP_FRED,UNEMP_RELEASE}):
        try:
            raw,h=get(u);need(0<len(raw)<=16000000 and sha(raw)==h,"source digest")
            rows[u]={"status":"ACQUIRED","sha":h,"b64":base64.b64encode(raw).decode()}
        except Exception as e:rows[u]={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def cells(raw,sheet):
    z=zipfile.ZipFile(io.BytesIO(raw));need(sum(x.file_size for x in z.infolist())<=120000000,"workbook size");ss=[]
    if "xl/sharedStrings.xml" in z.namelist():ss=["".join(x.itertext()) for x in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si",NS)]
    root=ET.fromstring(z.read("xl/worksheets/sheet"+str(sheet)+".xml"));out={}
    for cell in root.findall(".//m:sheetData/m:row/m:c",NS):
        v=cell.find("m:v",NS);x=v.text if v is not None else "".join(cell.find("m:is",NS).itertext()) if cell.find("m:is",NS) is not None else ""
        if cell.get("t")=="s":x=ss[int(x)]
        k=cell.get("r");need(k not in out,"unique cell");out[k]=x
    return out
def parse(raw,i,cutoff):
    if i==26:
        r=list(csv.reader(io.StringIO(raw.decode("cp932"))))
        need(r[0][0]=="二人以上の世帯_実質増減率[％]","FIES real growth definition")
        rows=[x for x in r if len(x)>6 and x[0]=="11" and x[5]=="消費支出"]
        need(len(rows)==1 and len(rows[0])==len(r[1])==len(r[3]),"unique consumption row")
        z={};y=None
        for j,q in enumerate(rows[0][6:],6):
            if r[1][j].strip():y=int(re.fullmatch(r"(\d{4})年",r[1][j].strip())[1])
            m=int(re.fullmatch(r"(\d{1,2})月",r[3][j].strip())[1]);k=f"{y:04d}-{m:02d}"
            if q.strip() in ("","-","..."):continue
            v=Decimal(q);need(k not in z and v.is_finite(),"unique FIES month")
            if ending(k,"M")<=cutoff:z[k]=v
        return z
    sheet,col,precision={42:(1,"E","0.1"),67:(1,"B","0.0001"),68:(18,"C","0.01")}[i]
    x=cells(raw,sheet);v={}
    if i==42:need("Households of two or more persons, seasonally adjusted series" in x["A3"] and x["E6"]=="Consumer Confidence Index","survey definition")
    else:
        need(x["L2"]=="Nation Wide(Japan)" and x["B6"]=="Residential Property","MLIT geography and definition")
        need(("earlier month" if i==67 else "year-earlier month") in x["C9"],"MLIT definition")
    for addr,y in x.items():
        if not re.fullmatch(r"A\d+",addr):continue
        if i==42:
            if not re.fullmatch(r"\d{10}",y) or not 1<=int(y[-2:])<=12:continue
            k=y[:4]+f"-{int(y[-2:]):02d}"
        else:
            if not re.fullmatch(r"\d{5}",y):continue
            k=(date(1899,12,30)+timedelta(days=int(y))).strftime("%Y-%m")
        q=x.get(col+addr[1:],"")
        if q in ("","***","-","－"):continue
        q=Decimal(q);need(k not in v and q.is_finite(),"unique finite month")
        if ending(k,"M")<=cutoff:v[k]=q.quantize(Decimal(precision),rounding=ROUND_HALF_UP)
    return v
def promote(d,current,receipt,linked):
    ev=receipt.get("jp_activity_housing_reviewed_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for p in SPECS:
        i=p["i"]
        try:
            s=current["macro"]["JPY"][i];need(d["macro"]["JPY"][i]==s and ("JPY",i) not in linked,"independent scope")
            if i==26:
                need((s["label"],s["unit"],s["frequency"],s["source_name"])==(p["label"],p["unit"],"monthly","Statistics Bureau of Japan · FIES"),"FIES identity")
                need(s.get("context_only") and not s.get("proxy"),"FIES context")
                r=ev["rows"][p["source"]];need(r["status"]=="ACQUIRED","source unavailable")
                raw=base64.b64decode(r["b64"],validate=True);need(0<len(raw)<=16000000 and sha(raw)==r["sha"],"source digest")
                a=history(s,"M");v=parse(raw,i,cutoff);need(len(a)>=309 and {k:q for k,q in v.items() if min(a)<=k<=max(a)}==a,"complete exact history")
                tail=sorted(k for k in v if k>max(a));ordinal=lambda k:int(k[:4])*12+int(k[-2:])
                need(all(ordinal(n)==ordinal(o)+1 for o,n in zip([max(a)]+tail,tail)),"month continuity")
                if tail:
                    out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"] += [float(v[k]) for k in tail]
                    out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                    need(history(out,"M")==a|{k:v[k] for k in tail},"FIES roundtrip")
                    out["staging_update_receipt"]={"status":"FIES_EXACT_APPEND","source_url":p["source"],"source_sha256":r["sha"],"added":len(tail),"first_release_PIT_certified":False,"prior_receipt":s.get("staging_update_receipt")}
                    d["macro"]["JPY"][i]=out;rows.append({"currency":"JPY","site_index":i,"label":p["label"],"state":"APPENDED","reason":"FIES_EXACT_APPEND","added":len(tail)})
                reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":0,"overlap":len(a),"latest":max(v)})
                continue
            need((s["label"],s["unit"],s["frequency"],s["source_series_id"],s["source_url"])==(p["label"],p["unit"],"monthly",p["id"],p["source"]),"site identity")
            need(s["current_vintage_provenance"]==p["provenance"],"pinned provenance")
            r=ev["rows"][p["source"]];need(r["status"]=="ACQUIRED","source unavailable")
            raw=base64.b64decode(r["b64"],validate=True);need(0<len(raw)<=16000000 and sha(raw)==r["sha"],"source digest")
            a=history(s,"M");v={k:q for k,q in parse(raw,i,cutoff).items() if k>=min(a)};b={k:q for k,q in v.items() if k<=max(a)};need(set(a)==set(b),"complete period coverage")
            delta=[k for k in a if a[k]!=b[k]];tail=sorted(k for k in v if k>max(a));prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
            if first:need(r["sha"]==p["source_sha"] and fingerprint(a)==p["old"] and fingerprint(v)==p["current"] and len(delta)==p["different"] and len(tail)==p["added"],"reviewed edition")
            else:need(fingerprint(history(prior["previous_site_history"],"M"))==p["old"] and not delta,"active revision requires review")
            if delta or tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"]=[float(v[period(k,"M")]) for k in out["dates"]]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,"M")==v,"roundtrip")
                rec=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":49023275752,"original_archive_bytes_verified":False,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
                rec.setdefault("events",[]).append({"as_of":cutoff.isoformat(),"source_url":p["source"],"source_sha256":r["sha"],"added":len(tail),"revised":len(delta)})
                out["staging_update_receipt"]=rec;d["macro"]["JPY"][i]=out
                rows.append({"currency":"JPY","site_index":i,"label":p["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(v)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]})
    try:
        from html.parser import HTMLParser
        s=current["macro"]["JPY"][4];need(d["macro"]["JPY"][4]==s and ("JPY",4) not in linked,"independent unemployment")
        need((s["label"],s["unit"],s["frequency"],s["source_series_id"],s["engine_series_id"])==("Disoccupazione","%","monthly","LRUNTTTTJPM156S","JP_UNEMP_RATE_history_value"),"unemployment identity")
        def unpack(u):
            e=ev["rows"][u];need(e["status"]=="ACQUIRED","source unavailable")
            b=base64.b64decode(e["b64"],validate=True);need(0<len(b)<=16000000 and sha(b)==e["sha"],"source digest");return b
        a=history(s,"M");z={}
        rr=list(csv.reader(io.StringIO(unpack(UNEMP_FRED).decode("utf-8-sig"))))
        need(rr[0][1]=="LRUNTTTTJPM156S","FRED column")
        for x in rr[1:]:
            if len(x)!=2 or x[1] in ("","."):continue
            k=x[0][:7];q=Decimal(x[1]);need(k not in z and q.is_finite(),"unique FRED period")
            if k>=min(a) and ending(k,"M")<=cutoff:z[k]=q
        class P(HTMLParser):
            def __init__(self):super().__init__();self.t=[]
            def handle_data(self,t):
                if t.strip():self.t.append(" ".join(t.split()))
        p=P();p.feed(unpack(UNEMP_RELEASE).decode("cp932"))
        head=[re.fullmatch(r"労働力調査（基本集計） (\d{4})年（令和\d+年）(\d{1,2})月分結果",x) for x in p.t];head=[x for x in head if x]
        vals=[re.match(r"完全失業率（季節調整値）は([0-9.]+)％",x) for x in p.t];vals=[x for x in vals if x]
        pub=[re.fullmatch(r"(\d{4})年(\d{1,2})月(\d{1,2})日公表",x) for x in p.t];pub=[x for x in pub if x]
        need(len(head)==len(vals)==len(pub)==1,"official latest unemployment definition")
        k=f"{int(head[0][1]):04d}-{int(head[0][2]):02d}";q=Decimal(vals[0][1]);released=date(*map(int,pub[0].groups()))
        need(ending(k,"M")<=released<=cutoff and (k not in z or z[k]==q),"official release chronology and cross-check")
        z[k]=q
        need(len(a)>=260 and a=={k:v for k,v in z.items() if min(a)<=k<=max(a)},"full exact unemployment overlap")
        tail=sorted(k for k in z if k>max(a));ordinal=lambda k:int(k[:4])*12+int(k[-2:])
        need(all(ordinal(n)==ordinal(o)+1 for o,n in zip([max(a)]+tail,tail)),"month continuity")
        if tail:
            out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"] += [float(z[k]) for k in tail]
            out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
            need(history(out,"M")==a|{k:z[k] for k in tail},"unemployment roundtrip")
            out["staging_update_receipt"]={"status":"JP_UNEMP_DUAL_VERIFIED","source_url":UNEMP_FRED,"source_sha256":ev["rows"][UNEMP_FRED]["sha"],"official_release_url":UNEMP_RELEASE,"official_release_sha256":ev["rows"][UNEMP_RELEASE]["sha"],"release_date":released.isoformat(),"added":len(tail),"first_release_PIT_certified":False}
            d["macro"]["JPY"][4]=out;rows.append({"currency":"JPY","site_index":4,"label":s["label"],"state":"APPENDED","reason":"JP_UNEMP_DUAL_VERIFIED","added":len(tail)})
        reports.append({"i":4,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":0,"overlap":len(a),"latest":max(z)})
    except Exception as e:reports.append({"i":4,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
