"""Four ESRI real GDP, consumption and investment series, official revised levels and exact documented transformations."""
import base64,copy,csv,io,json,re
from datetime import date
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urljoin
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,period,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[{\"i\":27,\"label\":\"PIL reale · crescita trimestrale\",\"unit\":\"% QoQ SA\",\"frequency\":\"quarterly\",\"id\":\"ESRI_REAL_GDP_QOQ_SA\",\"engine\":null,\"site_url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"source\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"source_sha\":\"0e2733c14feaa653ae51afbeb4f310693b3ee907495f6bce8619426d5923ff9c\",\"linked\":false,\"n\":130,\"overlap\":130,\"missing\":0,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0E-10\",\"different_6dp\":0,\"examples\":[],\"added\":0,\"tail\":[],\"old\":\"01b4e383ea81eace2db62250d0afa2e155c53411dd58e5580268a33cf9536702\",\"current\":\"1b6746db2cee74f3ed033972bc6f9215a8b6b723a83fd523a8569941066fa9ef\",\"edition\":\"original\",\"columns\":[1],\"header\":[[\"GDP(Expenditure Approach)\",\"\"]],\"menu\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/gdemenuja.html\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"review\":{\"i\":27,\"label\":\"PIL reale · crescita trimestrale\",\"unit\":\"% QoQ SA\",\"frequency\":\"quarterly\",\"id\":\"ESRI_REAL_GDP_QOQ_SA\",\"engine\":null,\"site_url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"source\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/tables/gaku-jk2632.csv\",\"source_sha\":\"3043f2eec4a6007df05c593edb897bbe2e6a910cc7f71bfab2608ea0d6d791eb\",\"linked\":false,\"n\":130,\"overlap\":130,\"missing\":0,\"extra\":0,\"different\":130,\"max_abs_difference\":\"0.3884050884\",\"different_6dp\":130,\"examples\":[[\"2026-Q1\",\"0.471245794\",\"0.4961256609\"],[\"2026-Q2\",\"0.4332238325\",\"0.5510956989\"],[\"2026-Q3\",\"-0.0238326027\",\"-0.1936238710\"]],\"added\":0,\"tail\":[],\"old\":\"01b4e383ea81eace2db62250d0afa2e155c53411dd58e5580268a33cf9536702\",\"current\":\"596bd9e4700ac34ff5fd7fafdb4d40a5ecd1f575f876dd96d5cb11acf00d2460\",\"edition\":\"latest\",\"columns\":[1],\"header\":[[\"GDP(Expenditure Approach)\",\"\"]],\"menu\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/gdemenuja.html\"}},{\"i\":31,\"label\":\"PIL reale · livello\",\"unit\":\"Millions of domestic currency SA\",\"frequency\":\"quarterly\",\"id\":\"ESRI_REAL_GDP_Q_SA_2020\",\"engine\":null,\"site_url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"source\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"source_sha\":\"0e2733c14feaa653ae51afbeb4f310693b3ee907495f6bce8619426d5923ff9c\",\"linked\":false,\"n\":131,\"overlap\":131,\"missing\":0,\"extra\":0,\"different\":5,\"max_abs_difference\":\"1E-8\",\"different_6dp\":0,\"examples\":[[\"2011-Q1\",\"131209950.00000001\",\"131209950.0\"],[\"2011-Q4\",\"133555075.00000001\",\"133555075.0\"],[\"2012-Q4\",\"133729450.00000001\",\"133729450.0\"]],\"added\":0,\"tail\":[],\"old\":\"bd57aa83dedee4d3697067d740e9298aabb74a8e8adfb918f0b33bec3ed2f54b\",\"current\":\"48a8ce85231a8c4f9cc0533bd01edcee93fbbdc12b501d023ae9fe11fd2a00d0\",\"edition\":\"original\",\"columns\":[1],\"header\":[[\"GDP(Expenditure Approach)\",\"\"]],\"menu\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/gdemenuja.html\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"review\":{\"i\":31,\"label\":\"PIL reale · livello\",\"unit\":\"Millions of domestic currency SA\",\"frequency\":\"quarterly\",\"id\":\"ESRI_REAL_GDP_Q_SA_2020\",\"engine\":null,\"site_url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"source\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/tables/gaku-jk2632.csv\",\"source_sha\":\"3043f2eec4a6007df05c593edb897bbe2e6a910cc7f71bfab2608ea0d6d791eb\",\"linked\":false,\"n\":131,\"overlap\":131,\"missing\":0,\"extra\":0,\"different\":131,\"max_abs_difference\":\"1489175.0\",\"different_6dp\":131,\"examples\":[[\"2026-Q1\",\"149253100.0\",\"150559150.0\"],[\"2026-Q2\",\"149899700.0\",\"151388875.0\"],[\"2026-Q3\",\"149863975.0\",\"151095750.0\"]],\"added\":0,\"tail\":[],\"old\":\"bd57aa83dedee4d3697067d740e9298aabb74a8e8adfb918f0b33bec3ed2f54b\",\"current\":\"1f6d440b7aa0b4994a6ec4cdb85e10bff4956ad13b6eff888d2730bfa5059c5f\",\"edition\":\"latest\",\"columns\":[1],\"header\":[[\"GDP(Expenditure Approach)\",\"\"]],\"menu\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/gdemenuja.html\"}},{\"i\":33,\"label\":\"Consumi privati reali · crescita annua (conti nazionali)\",\"unit\":\"% YoY, SA\",\"frequency\":\"quarterly\",\"id\":\"ESRI_REAL_PRIVATE_CONS_YOY_SA\",\"engine\":null,\"site_url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"source\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"source_sha\":\"0e2733c14feaa653ae51afbeb4f310693b3ee907495f6bce8619426d5923ff9c\",\"linked\":false,\"n\":127,\"overlap\":127,\"missing\":0,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0E-10\",\"different_6dp\":0,\"examples\":[],\"added\":0,\"tail\":[],\"old\":\"559cf8daf0fe0017ee025a13e9b0e25d58b40c35c13a7d994c6916c7d8e655b1\",\"current\":\"ca04fbfb69396fb33e0276acae2a186920b52b984aa40c8518c0e47812859e05\",\"edition\":\"original\",\"columns\":[2],\"header\":[[\"PrivateConsumption\",\"\"]],\"menu\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/gdemenuja.html\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"review\":{\"i\":33,\"label\":\"Consumi privati reali · crescita annua (conti nazionali)\",\"unit\":\"% YoY, SA\",\"frequency\":\"quarterly\",\"id\":\"ESRI_REAL_PRIVATE_CONS_YOY_SA\",\"engine\":null,\"site_url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"source\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/tables/gaku-jk2632.csv\",\"source_sha\":\"3043f2eec4a6007df05c593edb897bbe2e6a910cc7f71bfab2608ea0d6d791eb\",\"linked\":false,\"n\":127,\"overlap\":127,\"missing\":0,\"extra\":0,\"different\":127,\"max_abs_difference\":\"0.7927527239\",\"different_6dp\":127,\"examples\":[[\"2026-Q1\",\"1.2782180648\",\"1.8354874782\"],[\"2026-Q2\",\"0.8621251141\",\"1.2857274998\"],[\"2026-Q3\",\"-0.1016212174\",\"0.1955866619\"]],\"added\":0,\"tail\":[],\"old\":\"559cf8daf0fe0017ee025a13e9b0e25d58b40c35c13a7d994c6916c7d8e655b1\",\"current\":\"585a77b4c69e4a9be3d139b7c97efa31a2ac78fadd697b498e90a59462335c87\",\"edition\":\"latest\",\"columns\":[2],\"header\":[[\"PrivateConsumption\",\"\"]],\"menu\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/gdemenuja.html\"}},{\"i\":34,\"label\":\"Investimenti fissi lordi reali · crescita trimestrale\",\"unit\":\"% QoQ, SA\",\"frequency\":\"quarterly\",\"id\":\"ESRI_REAL_GFCF_QOQ_SA\",\"engine\":null,\"site_url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"source\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"source_sha\":\"0e2733c14feaa653ae51afbeb4f310693b3ee907495f6bce8619426d5923ff9c\",\"linked\":false,\"n\":130,\"overlap\":130,\"missing\":0,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0.000000\",\"different_6dp\":0,\"examples\":[],\"added\":0,\"tail\":[],\"old\":\"fb3b936f65a17abed924a035bed8411de9397e5b8ad5a1506a6d0ba73a4aff26\",\"current\":\"35cafb1d1f0488ef23cfd7877776355ad0f12b9c340fe95e173f0f2b4a762743\",\"edition\":\"original\",\"columns\":[27],\"header\":[[\"Gross Fixed CapitalFormation\",\"\"]],\"menu\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/gdemenuja.html\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"review\":{\"i\":34,\"label\":\"Investimenti fissi lordi reali · crescita trimestrale\",\"unit\":\"% QoQ, SA\",\"frequency\":\"quarterly\",\"id\":\"ESRI_REAL_GFCF_QOQ_SA\",\"engine\":null,\"site_url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/gaku-jk2631.csv\",\"source\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/tables/gaku-jk2632.csv\",\"source_sha\":\"3043f2eec4a6007df05c593edb897bbe2e6a910cc7f71bfab2608ea0d6d791eb\",\"linked\":false,\"n\":130,\"overlap\":130,\"missing\":0,\"extra\":0,\"different\":130,\"max_abs_difference\":\"0.575768\",\"different_6dp\":130,\"examples\":[[\"2026-Q1\",\"-0.399903\",\"-0.434121\"],[\"2026-Q2\",\"-0.454951\",\"-0.390794\"],[\"2026-Q3\",\"0.759253\",\"0.691751\"]],\"added\":0,\"tail\":[],\"old\":\"fb3b936f65a17abed924a035bed8411de9397e5b8ad5a1506a6d0ba73a4aff26\",\"current\":\"5cb25e13dfa48e25350fd86b55ea20b8407a16fe4605ef233dd5cf7cfc1c587f\",\"edition\":\"latest\",\"columns\":[27],\"header\":[[\"Gross Fixed CapitalFormation\",\"\"]],\"menu\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/gdemenuja.html\"}}]")
TOP="https://www.esri.cao.go.jp/jp/sna/sokuhou/sokuhou_top.html"
ROOT="https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/"
STATUS="ESRI_LEVELS_REVIEWED_VERIFIED"
class Links(HTMLParser):
    def __init__(self):super().__init__();self.urls=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a" and dict(attrs).get("href"):self.urls.append(dict(attrs)["href"])
def links(u,raw):
    p=Links();p.feed(raw.decode("utf-8",errors="replace"));return [urljoin(u,x) for x in p.urls]
def menu_url(raw):
    a=sorted(set(u for u in links(TOP,raw) if re.fullmatch(re.escape(ROOT)+r"\d{4}/qe\d+(?:_2)?/gdemenuja.html",u)))
    need(len(a)==1,"unique latest official release");return a[0]
def files(menu,raw):
    a=links(menu,raw);out={}
    for kind in ("gaku-jk",):
        v=sorted(set(u for u in a if re.fullmatch(re.escape(menu.rsplit("/",1)[0]+"/tables/"+kind)+r"\d+\.csv",u)))
        need(len(v)==1,"unique official table");out[kind]=v[0]
    return out
def pack(u):
    b,h=get(u);need(0<len(b)<=4_000_000 and sha(b)==h,"source digest");return {"sha":h,"b64":base64.b64encode(b).decode()}
def unpack(p):
    b=base64.b64decode(p["b64"],validate=True);need(0<len(b)<=4_000_000 and sha(b)==p["sha"],"source digest");return b
def acquire(d,cutoff):
    try:
        top=pack(TOP);menu=menu_url(unpack(top));m=pack(menu);us=files(menu,unpack(m));urls=set(us.values())
        for p in SPECS:
            s=d["macro"]["JPY"][p["i"]]
            if (s.get("staging_update_receipt") or {}).get("status")!=STATUS:urls.add(p["url"])
        return {"status":"ACQUIRED","cutoff":cutoff.isoformat(),"top":top,"menu_url":menu,"menu":m,"tables":{u:pack(u) for u in sorted(urls)}}
    except Exception as e:return {"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
def parse(b,p):
    t=list(csv.reader(io.StringIO(b.decode("cp932"))));j=p["columns"][0]
    title="Real, Seasonally Adjusted Series"
    need(t[1][0].strip()==title and [[t[k][j] for k in (5,6)]]==p["header"],"official definition")
    year=None;v={}
    for r in t[7:]:
        if not r:continue
        m=re.fullmatch(r"(?:(\d{4})/\s*)?(1|4|7|10)\s*-\s*(3|6|9|12)\.",r[0].strip())
        if not m:continue
        if m[1]:year=int(m[1])
        need(year is not None and int(m[3])==int(m[2])+2,"quarter")
        k=f"{year}-Q{(int(m[2])-1)//3+1}"
        if not r[j].strip() or r[j].strip()=="***":continue
        q=Decimal(r[j].strip().replace(",",""));need(q.is_finite() and k not in v,"unique value");v[k]=q
    if p["i"]==31:return {k:q*250 for k,q in v.items()}
    n=4 if p["i"]==33 else 1
    def lag(k):
        q=int(k[:4])*4+int(k[-1])-1-n;return f"{q//4}-Q{q%4+1}"
    return {k:round(100*(q/v[lag(k)]-1),6 if p["i"]==34 else 10) for k,q in v.items() if lag(k) in v}
def promote(d,current,receipt,linked):
    ev=receipt.get("esri_levels_reviewed_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    try:
        need(ev["status"]=="ACQUIRED","source unavailable");cutoff=date.fromisoformat(ev["cutoff"])
        menu=menu_url(unpack(ev["top"]));need(menu==ev["menu_url"],"published menu")
        us=files(menu,unpack(ev["menu"]))
    except Exception as e:return [],{"verified":0,"added":0,"revised":0,"rows":[{"i":p["i"],"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]} for p in SPECS]}
    for p in SPECS:
        i=p["i"];review=p["review"]
        try:
            s=current["macro"]["JPY"][i];need(d["macro"]["JPY"][i]==s and ("JPY",i) not in linked,"independent scope")
            need((s["label"],s["unit"],s["frequency"],s.get("source_series_id"),s.get("engine_series_id"),s["source_url"])==(p["label"],p["unit"],p["frequency"],p["id"],p["engine"],p["url"]),"site identity")
            a=history(s,"Q");u=us["gaku-jk"];e=ev["tables"][u];v=parse(unpack(e),p)
            v={k:q for k,q in v.items() if k>=min(a) and ending(k,"Q")<=cutoff};b={k:q for k,q in v.items() if k<=max(a)}
            need(set(a)==set(b),"complete historical coverage")
            delta=[k for k in a if a[k]!=b[k]];tail=sorted(k for k in v if k>max(a));prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
            if first:
                orig=ev["tables"][p["url"]];need(orig["sha"]==p["source_sha"],"original authenticated archive")
                old=parse(unpack(orig),p);old={k:q for k,q in old.items() if min(a)<=k<=max(a)}
                need(set(a)==set(old) and all(abs(a[k]-old[k])<= (Decimal("0.00000001") if i==31 else Decimal(0)) for k in a),"original history; only documented float representation tolerance for level")
                need(u==review["source"] and e["sha"]==review["source_sha"] and fingerprint(a)==p["old"] and fingerprint(v)==review["current"] and len(delta)==review["different"] and not tail,"reviewed edition")
            else:
                need(fingerprint(history(prior["previous_site_history"],"Q"))==p["old"] and not delta,"active revision requires review")
            if (first and delta) or tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"Q",s["last_date"]) for k in tail]
                out["values"]=[float(v[period(k,"Q")]) for k in out["dates"]]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,"Q")==v,"numeric roundtrip")
                r=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":49005836109,"original_archive_bytes_verified":True,"original_level_float_tolerance":"0.00000001" if i==31 else "0","first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
                r.setdefault("events",[]).append({"as_of":cutoff.isoformat(),"source_url":u,"source_sha256":e["sha"],"menu_url":menu,"menu_sha256":ev["menu"]["sha"],"added":len(tail),"revised":len(delta)})
                out["staging_update_receipt"]=r;d["macro"]["JPY"][i]=out
                rows.append({"currency":"JPY","site_index":i,"label":p["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(v)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
