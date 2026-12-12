"""ESRI seven growth series: authenticated prior archive and reviewed second estimate; future revisions quarantined."""
import base64,copy,csv,io,json,re
from datetime import date
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urljoin
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,period,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[{\"i\":50,\"label\":\"PIL reale · crescita annua (ESRI, NSA)\",\"id\":\"ESRI_REAL_GDP_YOY_NSA\",\"engine\":null,\"unit\":\"% YoY, NSA\",\"frequency\":\"quarterly\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/ritu-jg2631.csv\",\"source_sha\":\"1e841674618125dabf39b2d3159790c9d13a7f4aab225025b4fde05977ff0ec8\",\"column\":1,\"header\":[\"\",\"GDP(Expenditure Approach)\",\"\"],\"overlap\":127,\"n\":127,\"exact\":true,\"old\":\"736f6b901418fc460979f8d61ab229ffdecf2de1a41238ab419595df4d2e2098\",\"current\":\"736f6b901418fc460979f8d61ab229ffdecf2de1a41238ab419595df4d2e2098\",\"review\":{\"i\":50,\"label\":\"PIL reale · crescita annua (ESRI, NSA)\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/tables/ritu-jg2632.csv\",\"source_sha\":\"f2fe935558db33ea38249eb2d0104a30f2c0328f1da50a42ec722d50e2395db9\",\"column\":1,\"header\":[\"\",\"GDP(Expenditure Approach)\",\"\"],\"overlap\":127,\"n\":127,\"missing\":0,\"extra\":0,\"different\":13,\"examples\":[[\"2025-Q4\",\"0.5\",\"0.8\"],[\"2026-Q1\",\"0.7\",\"1.2\"],[\"2026-Q2\",\"0.9\",\"1.1\"]],\"added\":0,\"old\":\"736f6b901418fc460979f8d61ab229ffdecf2de1a41238ab419595df4d2e2098\",\"current\":\"655ebe227df9e4dff038403ad0b6e739f4e564378c3f4d873afc76ac7a7b9e70\"}},{\"i\":51,\"label\":\"Consumi privati reali · crescita trimestrale\",\"id\":\"ESRI_REAL_PRIVATE_CONS_QOQ_SA\",\"engine\":null,\"unit\":\"% QoQ, SA\",\"frequency\":\"quarterly\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/ritu-jk2631.csv\",\"source_sha\":\"845855c9eddba137325931f1abfb8f3108f2ac68758cf0967d4a3f5e1b0aa91e\",\"column\":2,\"header\":[\"\",\"PrivateConsumption\",\"\"],\"overlap\":130,\"n\":130,\"exact\":true,\"old\":\"0e59b4dfbf2befb0d5c907c6aa1d7e6d6e3796a3382996c4894b54a8e8458266\",\"current\":\"0e59b4dfbf2befb0d5c907c6aa1d7e6d6e3796a3382996c4894b54a8e8458266\",\"review\":{\"i\":51,\"label\":\"Consumi privati reali · crescita trimestrale\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/tables/ritu-jk2632.csv\",\"source_sha\":\"46f93568c5686b1933c9bd33be77cfdf033ed22f64c22bc6a59b87cee572b505\",\"column\":2,\"header\":[\"\",\"PrivateConsumption\",\"\"],\"overlap\":130,\"n\":130,\"missing\":0,\"extra\":0,\"different\":41,\"examples\":[[\"2026-Q1\",\"0.4\",\"0.7\"],[\"2026-Q2\",\"-0.3\",\"-0.4\"],[\"2026-Q3\",\"-0.3\",\"-0.2\"]],\"added\":0,\"old\":\"0e59b4dfbf2befb0d5c907c6aa1d7e6d6e3796a3382996c4894b54a8e8458266\",\"current\":\"76b36b201f7a75e6ab1fd5a8a1673c8635125f1c6ea97265bb9e03b2a7393cdb\"}},{\"i\":52,\"label\":\"Investimenti privati non residenziali reali · crescita trimestrale\",\"id\":\"ESRI_REAL_PRIVATE_NONRES_QOQ_SA\",\"engine\":null,\"unit\":\"% QoQ, SA\",\"frequency\":\"quarterly\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/ritu-jk2631.csv\",\"source_sha\":\"845855c9eddba137325931f1abfb8f3108f2ac68758cf0967d4a3f5e1b0aa91e\",\"column\":6,\"header\":[\"\",\"Private Non-Resi.Investment\",\"\"],\"overlap\":130,\"n\":130,\"exact\":true,\"old\":\"6d50ef8d346bd78813758bdd819ba7051cd66e2dabaa7637b480f957ff3fb096\",\"current\":\"6d50ef8d346bd78813758bdd819ba7051cd66e2dabaa7637b480f957ff3fb096\",\"review\":{\"i\":52,\"label\":\"Investimenti privati non residenziali reali · crescita trimestrale\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/tables/ritu-jk2632.csv\",\"source_sha\":\"46f93568c5686b1933c9bd33be77cfdf033ed22f64c22bc6a59b87cee572b505\",\"column\":6,\"header\":[\"\",\"Private Non-Resi.Investment\",\"\"],\"overlap\":130,\"n\":130,\"missing\":0,\"extra\":0,\"different\":29,\"examples\":[[\"2025-Q4\",\"1.7\",\"1.8\"],[\"2026-Q2\",\"-0.4\",\"-0.3\"],[\"2026-Q3\",\"1.6\",\"1.8\"]],\"added\":0,\"old\":\"6d50ef8d346bd78813758bdd819ba7051cd66e2dabaa7637b480f957ff3fb096\",\"current\":\"2e8e688647c80bb94a02b3a877b017e411156dfdab9d28e58f9c6087de7e25b9\"}},{\"i\":53,\"label\":\"Esportazioni reali di beni e servizi · crescita trimestrale\",\"id\":\"ESRI_REAL_EXPORT_QOQ_SA\",\"engine\":null,\"unit\":\"% QoQ, SA\",\"frequency\":\"quarterly\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/ritu-jk2631.csv\",\"source_sha\":\"845855c9eddba137325931f1abfb8f3108f2ac68758cf0967d4a3f5e1b0aa91e\",\"column\":12,\"header\":[\"\",\"\",\"Exports\"],\"overlap\":130,\"n\":130,\"exact\":true,\"old\":\"85ddb62d9a1fb9204fc706813af60602f198cd6459ed949656f42c5a669af00e\",\"current\":\"85ddb62d9a1fb9204fc706813af60602f198cd6459ed949656f42c5a669af00e\",\"review\":{\"i\":53,\"label\":\"Esportazioni reali di beni e servizi · crescita trimestrale\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/tables/ritu-jk2632.csv\",\"source_sha\":\"46f93568c5686b1933c9bd33be77cfdf033ed22f64c22bc6a59b87cee572b505\",\"column\":12,\"header\":[\"\",\"\",\"Exports\"],\"overlap\":130,\"n\":130,\"missing\":0,\"extra\":0,\"different\":18,\"examples\":[[\"2026-Q1\",\"1.8\",\"1.6\"],[\"2026-Q2\",\"1.6\",\"2.4\"],[\"2026-Q3\",\"-0.2\",\"-0.9\"]],\"added\":0,\"old\":\"85ddb62d9a1fb9204fc706813af60602f198cd6459ed949656f42c5a669af00e\",\"current\":\"ed300695a11967ae9e1fc30bde24d239b2b3e3596d2abea3fed9c7e089d148ec\"}},{\"i\":54,\"label\":\"Importazioni reali di beni e servizi · crescita trimestrale\",\"id\":\"ESRI_REAL_IMPORT_QOQ_SA\",\"engine\":null,\"unit\":\"% QoQ, SA\",\"frequency\":\"quarterly\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/ritu-jk2631.csv\",\"source_sha\":\"845855c9eddba137325931f1abfb8f3108f2ac68758cf0967d4a3f5e1b0aa91e\",\"column\":13,\"header\":[\"\",\"\",\"Imports\"],\"overlap\":130,\"n\":130,\"exact\":true,\"old\":\"a3e5ffb5d3ee5a74b122db8325cad3210de87409c3c2f87324b79af5e7e1c28a\",\"current\":\"a3e5ffb5d3ee5a74b122db8325cad3210de87409c3c2f87324b79af5e7e1c28a\",\"review\":{\"i\":54,\"label\":\"Importazioni reali di beni e servizi · crescita trimestrale\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/tables/ritu-jk2632.csv\",\"source_sha\":\"46f93568c5686b1933c9bd33be77cfdf033ed22f64c22bc6a59b87cee572b505\",\"column\":13,\"header\":[\"\",\"\",\"Imports\"],\"overlap\":130,\"n\":130,\"missing\":0,\"extra\":0,\"different\":11,\"examples\":[[\"2025-Q2\",\"1.7\",\"1.6\"],[\"2025-Q3\",\"-1.2\",\"-1.3\"],[\"2026-Q2\",\"-1.3\",\"-1.4\"]],\"added\":0,\"old\":\"a3e5ffb5d3ee5a74b122db8325cad3210de87409c3c2f87324b79af5e7e1c28a\",\"current\":\"9f91444ab4588c726920f3bde44e866b7c89ebd7d34d700a9ab08649adcea77c\"}},{\"i\":55,\"label\":\"Domanda interna reale · crescita trimestrale\",\"id\":\"ESRI_REAL_DOMESTIC_DEMAND_QOQ_SA\",\"engine\":null,\"unit\":\"% QoQ, SA\",\"frequency\":\"quarterly\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/ritu-jk2631.csv\",\"source_sha\":\"845855c9eddba137325931f1abfb8f3108f2ac68758cf0967d4a3f5e1b0aa91e\",\"column\":22,\"header\":[\"\",\"DomesticDemand\",\"\"],\"overlap\":130,\"n\":130,\"exact\":true,\"old\":\"a994f7795ed70e753b7fec89a76d3695469b2b4bfadc3559a9d284ff644c6d81\",\"current\":\"a994f7795ed70e753b7fec89a76d3695469b2b4bfadc3559a9d284ff644c6d81\",\"review\":{\"i\":55,\"label\":\"Domanda interna reale · crescita trimestrale\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/tables/ritu-jk2632.csv\",\"source_sha\":\"46f93568c5686b1933c9bd33be77cfdf033ed22f64c22bc6a59b87cee572b505\",\"column\":22,\"header\":[\"\",\"DomesticDemand\",\"\"],\"overlap\":130,\"n\":130,\"missing\":0,\"extra\":0,\"different\":31,\"examples\":[[\"2025-Q3\",\"-0.3\",\"-0.1\"],[\"2026-Q1\",\"0.1\",\"0.2\"],[\"2026-Q2\",\"-0.2\",\"-0.3\"]],\"added\":0,\"old\":\"a994f7795ed70e753b7fec89a76d3695469b2b4bfadc3559a9d284ff644c6d81\",\"current\":\"eef81fec348a5cde3f198ce12f25d5b0add868ab0875f804c42a29e0e4671a5d\"}},{\"i\":66,\"label\":\"Investimenti residenziali privati reali · crescita trimestrale\",\"id\":\"ESRI_REAL_PRIVATE_RES_QOQ_SA\",\"engine\":null,\"unit\":\"% QoQ, SA\",\"frequency\":\"quarterly\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/ritu-jk2631.csv\",\"source_sha\":\"845855c9eddba137325931f1abfb8f3108f2ac68758cf0967d4a3f5e1b0aa91e\",\"column\":5,\"header\":[\"\",\"PrivateResidentialInvestment\",\"\"],\"overlap\":130,\"n\":130,\"exact\":true,\"old\":\"52e9d7194c3142d5a8dc6d38a710a5d918f4e8609add61cf19f712baa1e118cf\",\"current\":\"52e9d7194c3142d5a8dc6d38a710a5d918f4e8609add61cf19f712baa1e118cf\",\"review\":{\"i\":66,\"label\":\"Investimenti residenziali privati reali · crescita trimestrale\",\"url\":\"https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/tables/ritu-jk2632.csv\",\"source_sha\":\"46f93568c5686b1933c9bd33be77cfdf033ed22f64c22bc6a59b87cee572b505\",\"column\":5,\"header\":[\"\",\"PrivateResidentialInvestment\",\"\"],\"overlap\":130,\"n\":130,\"missing\":0,\"extra\":0,\"different\":28,\"examples\":[[\"2026-Q1\",\"0.7\",\"1.1\"],[\"2026-Q2\",\"-0.6\",\"-0.3\"],[\"2026-Q3\",\"-1.1\",\"-1.5\"]],\"added\":0,\"old\":\"52e9d7194c3142d5a8dc6d38a710a5d918f4e8609add61cf19f712baa1e118cf\",\"current\":\"de79cb6197b9357316f5a2a7d43aae92d8cac2c85d70c377e365943c7a2c4128\"}}]")
TOP="https://www.esri.cao.go.jp/jp/sna/sokuhou/sokuhou_top.html"
ROOT="https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/"
STATUS="ESRI_GROWTH_REVIEWED_VERIFIED"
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
    for kind in ("ritu-jg","ritu-jk"):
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
    t=list(csv.reader(io.StringIO(b.decode("cp932"))));j=p["column"]
    title="Real, Original Series (Year-over-Year Percent Change)" if p["i"]==50 else "Real, Seasonally Adjusted Series (Quarter-to-Quarter Percent Change)"
    need(t[1][0].strip()==title and [t[k][j] for k in (1,5,6)]==p["header"],"official definition")
    year=None;v={}
    for r in t[7:]:
        if not r:continue
        m=re.fullmatch(r"(?:(\d{4})/\s*)?(1|4|7|10)\s*-\s*(3|6|9|12)\.",r[0].strip())
        if not m:continue
        if m[1]:year=int(m[1])
        need(year is not None and int(m[3])==int(m[2])+2,"quarter")
        k=f"{year}-Q{(int(m[2])-1)//3+1}"
        if not r[j].strip() or r[j].strip()=="***":continue
        q=Decimal(r[j].strip());need(q.is_finite() and k not in v,"unique value");v[k]=q
    return v
def promote(d,current,receipt,linked):
    ev=receipt.get("esri_growth_reviewed_v1") or {};rows=[];reports=[]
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
            a=history(s,"Q");u=us["ritu-jg" if i==50 else "ritu-jk"];e=ev["tables"][u];v=parse(unpack(e),p)
            v={k:q for k,q in v.items() if k>=min(a) and ending(k,"Q")<=cutoff};b={k:q for k,q in v.items() if k<=max(a)}
            need(set(a)==set(b),"complete historical coverage")
            delta=[k for k in a if a[k]!=b[k]];tail=sorted(k for k in v if k>max(a));prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
            if first:
                orig=ev["tables"][p["url"]];need(orig["sha"]==p["source_sha"],"original authenticated archive")
                old=parse(unpack(orig),p);need(a=={k:q for k,q in old.items() if min(a)<=k<=max(a)},"original exact history")
                need(u==review["url"] and e["sha"]==review["source_sha"] and fingerprint(a)==p["old"] and fingerprint(v)==review["current"] and len(delta)==review["different"] and not tail,"reviewed edition")
            else:
                need(fingerprint(history(prior["previous_site_history"],"Q"))==p["old"] and not delta,"active revision requires review")
            if (first and delta) or tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"Q",s["last_date"]) for k in tail]
                out["values"]=[float(v[period(k,"Q")]) for k in out["dates"]]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,"Q")==v,"numeric roundtrip")
                r=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":48886684040,"original_archive_bytes_verified":True,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
                r.setdefault("events",[]).append({"as_of":cutoff.isoformat(),"source_url":u,"source_sha256":e["sha"],"menu_url":menu,"menu_sha256":ev["menu"]["sha"],"added":len(tail),"revised":len(delta)})
                out["staging_update_receipt"]=r;d["macro"]["JPY"][i]=out
                rows.append({"currency":"JPY","site_index":i,"label":p["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(v)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
