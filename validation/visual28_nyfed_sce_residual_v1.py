"""NY Fed SCE median inflation expectations, official workbook and established one-decimal release convention."""
import base64,copy,io,json,re,zipfile,xml.etree.ElementTree as ET
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[{\"currency\":\"USD\",\"i\":53,\"label\":\"NY Fed SCE · inflazione attesa 1Y\",\"unit\":\"% a/a\",\"frequency\":\"monthly\",\"id\":\"US_NYFED_SCE_INFL_1Y_MEDIAN\",\"engine\":null,\"site_url\":\"https://www.newyorkfed.org/medialibrary/interactives/sce/sce/downloads/data/frbny-sce-data.xlsx\",\"source\":\"https://www.newyorkfed.org/medialibrary/interactives/sce/sce/downloads/data/frbny-sce-data.xlsx\",\"source_sha\":\"d9ffce75c3d7e5bd8b1b2c5cd212f111a5a4c1e4f7b867f0734e15baa231fd74\",\"linked\":false,\"provenance\":{\"status\":\"OFFICIAL_SURVEY_ARCHIVE_ROUNDED_NOT_PIT\",\"as_of\":\"2026-12-01\",\"source_file\":\"FRBNY-SCE-Data.xlsx\",\"file_sha256\":\"7dddb0eb6d17cd77070c5cafad4c100aefe95dce3c585a9aa15ecdee0462bfa5\",\"worksheet\":\"Inflation expectations\",\"column\":\"Median one-year ahead expected inflation rate\",\"automatic_sync_approved\":false,\"attribution\":\"Source: Survey of Consumer Expectations, © 2013-2026 Federal Reserve Bank of New York (FRBNY). The SCE data are available without charge at http://www.newyorkfed.org/microeconomics/sce and may be used subject to license terms posted there. FRBNY disclaims any responsibility or legal liability for this analysis and interpretation of Survey of Consumer Expectations data.\",\"overlap_discrepancies\":[]},\"n\":161,\"overlap\":161,\"missing\":0,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0.0\",\"examples\":[],\"tail\":[[\"2026-11\",\"3.5\"]],\"added\":1,\"old\":\"08c70a22d843d928b04c4daca21a2559bf1f1452d4e2eb94475140896d53ac86\",\"current\":\"80043a71f8ec0827f5e680e4e5d6d2cf772e0e79b9fb360d7d94020becba8646\",\"column\":\"B\",\"title\":\"Median one-year ahead expected inflation rate\",\"sheet\":\"Inflation expectations\"},{\"currency\":\"USD\",\"i\":54,\"label\":\"NY Fed SCE · inflazione attesa 3Y\",\"unit\":\"% a/a\",\"frequency\":\"monthly\",\"id\":\"US_NYFED_SCE_INFL_3Y_MEDIAN\",\"engine\":null,\"site_url\":\"https://www.newyorkfed.org/medialibrary/interactives/sce/sce/downloads/data/frbny-sce-data.xlsx\",\"source\":\"https://www.newyorkfed.org/medialibrary/interactives/sce/sce/downloads/data/frbny-sce-data.xlsx\",\"source_sha\":\"d9ffce75c3d7e5bd8b1b2c5cd212f111a5a4c1e4f7b867f0734e15baa231fd74\",\"linked\":false,\"provenance\":{\"status\":\"OFFICIAL_SURVEY_ARCHIVE_ROUNDED_NOT_PIT\",\"as_of\":\"2026-12-01\",\"source_file\":\"FRBNY-SCE-Data.xlsx\",\"file_sha256\":\"7dddb0eb6d17cd77070c5cafad4c100aefe95dce3c585a9aa15ecdee0462bfa5\",\"worksheet\":\"Inflation expectations\",\"column\":\"Median three-year ahead expected inflation rate\",\"automatic_sync_approved\":false,\"attribution\":\"Source: Survey of Consumer Expectations, © 2013-2026 Federal Reserve Bank of New York (FRBNY). The SCE data are available without charge at http://www.newyorkfed.org/microeconomics/sce and may be used subject to license terms posted there. FRBNY disclaims any responsibility or legal liability for this analysis and interpretation of Survey of Consumer Expectations data.\",\"overlap_discrepancies\":[]},\"n\":161,\"overlap\":161,\"missing\":0,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0.0\",\"examples\":[],\"tail\":[[\"2026-11\",\"3.2\"]],\"added\":1,\"old\":\"0fdfb86ac449edae242837d5836cb4ccf16e06956455787ac674e20d8b7ad138\",\"current\":\"7b102a7b12b03e794c3f5736d7f8c188b90f17ba34b025818fa83e5acdf511f1\",\"column\":\"C\",\"title\":\"Median three-year ahead expected inflation rate\",\"sheet\":\"Inflation expectations\"},{\"currency\":\"USD\",\"i\":55,\"label\":\"NY Fed SCE · inflazione attesa 5Y\",\"unit\":\"% a/a\",\"frequency\":\"monthly\",\"id\":\"US_NYFED_SCE_INFL_5Y_MEDIAN\",\"engine\":null,\"site_url\":\"https://www.newyorkfed.org/medialibrary/interactives/sce/sce/downloads/data/frbny-sce-data.xlsx\",\"source\":\"https://www.newyorkfed.org/medialibrary/interactives/sce/sce/downloads/data/frbny-sce-data.xlsx\",\"source_sha\":\"d9ffce75c3d7e5bd8b1b2c5cd212f111a5a4c1e4f7b867f0734e15baa231fd74\",\"linked\":false,\"provenance\":{\"status\":\"OFFICIAL_SURVEY_ARCHIVE_ROUNDED_NOT_PIT\",\"as_of\":\"2026-12-01\",\"source_file\":\"FRBNY-SCE-Data.xlsx\",\"file_sha256\":\"7dddb0eb6d17cd77070c5cafad4c100aefe95dce3c585a9aa15ecdee0462bfa5\",\"worksheet\":\"Inflation expectations\",\"column\":\"Median five-year ahead expected inflation rate\",\"automatic_sync_approved\":false,\"attribution\":\"Source: Survey of Consumer Expectations, © 2013-2026 Federal Reserve Bank of New York (FRBNY). The SCE data are available without charge at http://www.newyorkfed.org/microeconomics/sce and may be used subject to license terms posted there. FRBNY disclaims any responsibility or legal liability for this analysis and interpretation of Survey of Consumer Expectations data.\",\"overlap_discrepancies\":[]},\"n\":58,\"overlap\":58,\"missing\":0,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0.0\",\"examples\":[],\"tail\":[[\"2026-11\",\"3.0\"]],\"added\":1,\"old\":\"8ff7c6d43f74c668056d01f2ba7ca97c96c11ed9bb90efc7fe1387b8bbab2e2e\",\"current\":\"f6f9b88c1a534569c574bef00c013851b27a19af54de296dc326605b95f5b42f\",\"column\":\"K\",\"title\":\"Median five-year ahead expected inflation rate\",\"sheet\":\"Inflation expectations\"}]")
URL=SPECS[0]["source"]
NS={"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
def acquire(d,cutoff):
    try:
        raw,h=get(URL);need(0<len(raw)<=16000000 and sha(raw)==h,"source digest")
        return {"cutoff":cutoff.isoformat(),"status":"ACQUIRED","url":URL,"sha":h,"b64":base64.b64encode(raw).decode()}
    except Exception as e:return {"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
def parse(ev):
    need(ev["status"]=="ACQUIRED" and ev["url"]==URL,"source route")
    b=base64.b64decode(ev["b64"],validate=True);need(0<len(b)<=16000000 and sha(b)==ev["sha"],"source digest")
    z=zipfile.ZipFile(io.BytesIO(b));need(sum(x.file_size for x in z.infolist())<=120000000,"workbook size")
    ss=[]
    if "xl/sharedStrings.xml" in z.namelist():ss=["".join(x.itertext()) for x in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si",NS)]
    root=ET.fromstring(z.read("xl/worksheets/sheet4.xml"));cells={}
    for cell in root.findall(".//m:sheetData/m:row/m:c",NS):
        v=cell.find("m:v",NS);x=v.text if v is not None else ""
        if cell.get("t")=="s":x=ss[int(x)]
        k=cell.get("r");need(k not in cells,"unique cell");cells[k]=x
    need(cells["A2"]=="Inflation expectations" and "FRBNY" in cells["A1"],"publisher identity")
    return cells
def promote(d,current,receipt,linked):
    ev=receipt.get("nyfed_sce_residual_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    try:cells=parse(ev);cutoff=date.fromisoformat(ev["cutoff"])
    except Exception as e:return rows,{"verified":0,"added":0,"rows":[{"i":p["i"],"status":"BLOCKED_REVIEW","reason":str(e)[:250]} for p in SPECS]}
    for p in SPECS:
        i=p["i"];col=p["column"]
        try:
            s=current["macro"]["USD"][i];need(d["macro"]["USD"][i]==s and ("USD",i) not in linked,"independent scope")
            need((s["label"],s["unit"],s["frequency"],s.get("source_series_id"),s.get("engine_series_id"),s["source_url"])==(p["label"],p["unit"],p["frequency"],p["id"],p["engine"],p["site_url"]),"site identity")
            need(s["current_vintage_provenance"]==p["provenance"] and cells[col+"4"]==p["title"],"pinned provenance and median definition")
            a=history(s,"M");v={}
            for addr,x in cells.items():
                if not re.fullmatch("A[0-9]+",addr) or not re.fullmatch(r"\d{6}",x):continue
                q=cells.get(col+addr[1:],"")
                if not q:continue
                k=x[:4]+"-"+x[4:];need(k not in v and 1<=int(x[4:])<=12,"unique month")
                value=Decimal(q);need(value.is_finite(),"finite observation")
                if ending(k,"M")<=cutoff:v[k]=value.quantize(Decimal("0.1"),rounding=ROUND_HALF_UP)
            need(len(a)>=p["n"] and a=={k:q for k,q in v.items() if min(a)<=k<=max(a)},"full exact rounded overlap")
            tail=sorted((k,q) for k,q in v.items() if k>max(a))
            if tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k,q in tail];out["values"] += [float(q) for k,q in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,"M")==a|dict(tail),"append precision")
                out["staging_update_receipt"]={"status":"NYFED_SCE_RESIDUAL_VERIFIED","source_url":URL,"source_sha256":ev["sha"],"as_of":cutoff.isoformat(),"column":p["title"],"rounding":"one decimal half up","attribution":cells["A1"],"first_release_PIT_certified":False,"added":len(tail)}
                d["macro"]["USD"][i]=out;rows.append({"currency":"USD","site_index":i,"label":p["label"],"state":"APPENDED","reason":"NYFED_SCE_RESIDUAL_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(v)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
