"""Six reviewed monthly BoE series. Exact historical overlap, explicit catalogue identity."""
import base64,copy,csv,io,json,re
from datetime import date,datetime
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urlencode
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[{\"i\":28,\"label\":\"Sterlina · cambio effettivo nominale\",\"code\":\"XUMLBK67\",\"unit\":\"Index Jan 2005=100\",\"n\":69,\"provenance\":\"Indice cambio effettivo di fine mese; date rappresentate come periodo mensile; misura un canale delle condizioni finanziarie, non un indice composito.\",\"route\":{\"checked_as_of\":\"2026-11-30\",\"automatic_sync_approved\":false,\"policy\":\"stored history checked against official table; automatic acquisition not tested; revisions withheld\",\"status\":\"other_source_stored_history_verified\",\"source_url\":\"https://www.bankofengland.co.uk/boeapps/database/fromshowcolumns.asp?CSVF=TT&DAT=RNG&FD=1&FM=Jan&FNY=Y&FY=2021&Filter=N&FromSeries=1&SeriesCodes=XUMLBK67&TD=1&TM=Oct&TY=2026&ToSeries=50&UsingCodes=Y&VPD=Y&html.x=66&html.y=26&title=XUMLBK67\",\"source_series_id\":\"XUMLBK67\",\"provider\":\"BoE\",\"stored_history_validation\":{\"checked_as_of\":\"2026-11-30\",\"method\":\"independent manually transcribed official BoE table; numeric and date comparison\",\"count\":69,\"discrepancies\":0,\"first_date\":\"2021-01-01\",\"last_date\":\"2026-09-01\",\"absolute_tolerance\":1e-8,\"source_values_sha256\":\"5db3c449b10b3b9a0fc1b59267c3821e87b621284d7aed506b941bf650599b25\",\"homogeneous_latest_vintage_verified\":true},\"official_series_id\":\"XUMLBK67\",\"official_table_url\":\"https://www.bankofengland.co.uk/boeapps/database/fromshowcolumns.asp?CSVF=TT&DAT=RNG&FD=1&FM=Jan&FNY=Y&FY=2021&Filter=N&FromSeries=1&SeriesCodes=XUMLBK67&TD=10&TM=Oct&TY=2026&ToSeries=50&Travel=NIxAZxSUx&UsingCodes=Y&html.x=66&html.y=26&title=XUMLBK67\"},\"tokens\":[\"end month\",\"effective exchange rate index\",\"sterling\",\"jan 2005 = 100\"],\"meta_url\":\"https://www.bankofengland.co.uk/boeapps/database/FromShowColumns.asp?CategId=6&FromCategoryList=Yes&HighlightCatValueDisplay=Exchange+rate+%28effective%29+-+sterling&NewMeaningId=RSTEZ&Travel=NIxAZxI1x\",\"stock\":false},{\"i\":222,\"label\":\"Tasso effettivo nuovi mutui\",\"code\":\"CFMZ6JM\",\"unit\":\"Percent\",\"n\":130,\"provenance\":{\"status\":\"OFFICIAL_ARCHIVE_OVERLAP_VERIFIED_NOT_PIT\",\"release_date\":\"2026-11-30\",\"automatic_sync_approved\":false,\"archive_filename\":\"results.csv\",\"archive_locator\":\"CFMZ6JM\",\"archive_url\":\"https://www.bankofengland.co.uk/boeapps/database/\",\"checked_as_of\":\"2026-12-02\",\"overlap_count\":4,\"overlap_discrepancies\":0},\"route\":{\"status\":\"official_archive_manual_import_verified\",\"automatic_sync_approved\":false,\"source_url\":\"https://www.bankofengland.co.uk/boeapps/database/\",\"checked_as_of\":\"2026-12-02\"},\"tokens\":[\"monthly average\",\"loans secured on dwellings\",\"new advances\",\"individuals and individual trusts\",\"in percent\",\"not seasonally adjusted\"],\"meta_url\":\"https://www.bankofengland.co.uk/boeapps/database/FromShowColumns.asp?CategId=6&FromCategoryList=Yes&HighlightCatValueDisplay=Weighted+average+interest+rate+-+loans+secured+on+dwellings&NewMeaningId=WLAHFR%2CWLAHF1%2CWLAHF2%2CWLAHF3%2CWLAHF4%2CWLNHFR%2CWLNHF1%2CWLNHF2%2CWLNHF3%2CWLNHF4%2CWOLANP%2CWLNHFF%2CWOLAHP%2CWLAHF6%2CWLASF6%2CWLASF1%2CWLNSF2%2CWLNSFF%2CWLASF2%2CWLNSF6%2CWLNSF1%2CWLNSFR%2CWOLSNP%2CWLNHF5%2CWLASFR&Travel=NIxAZxI4x\",\"stock\":false},{\"i\":223,\"label\":\"Tasso effettivo mutui in essere\",\"code\":\"CFMZ6K6\",\"unit\":\"Percent\",\"n\":130,\"provenance\":{\"status\":\"OFFICIAL_ARCHIVE_OVERLAP_VERIFIED_NOT_PIT\",\"release_date\":\"2026-11-30\",\"automatic_sync_approved\":false,\"archive_filename\":\"results.csv\",\"archive_locator\":\"CFMZ6K6\",\"archive_url\":\"https://www.bankofengland.co.uk/boeapps/database/\",\"checked_as_of\":\"2026-12-02\",\"overlap_count\":4,\"overlap_discrepancies\":0},\"route\":{\"status\":\"official_archive_manual_import_verified\",\"automatic_sync_approved\":false,\"source_url\":\"https://www.bankofengland.co.uk/boeapps/database/\",\"checked_as_of\":\"2026-12-02\"},\"tokens\":[\"monthly average\",\"loans secured on dwellings\",\"individuals and individual trusts\",\"in percent\",\"not seasonally adjusted\"],\"meta_url\":\"https://www.bankofengland.co.uk/boeapps/database/FromShowColumns.asp?CategId=6&FromCategoryList=Yes&HighlightCatValueDisplay=Weighted+average+interest+rate+-+loans+secured+on+dwellings&NewMeaningId=WLAHFR%2CWLAHF1%2CWLAHF2%2CWLAHF3%2CWLAHF4%2CWLNHFR%2CWLNHF1%2CWLNHF2%2CWLNHF3%2CWLNHF4%2CWOLANP%2CWLNHFF%2CWOLAHP%2CWLAHF6%2CWLASF6%2CWLASF1%2CWLNSF2%2CWLNSFF%2CWLASF2%2CWLNSF6%2CWLNSF1%2CWLNSFR%2CWOLSNP%2CWLNHF5%2CWLASFR&Travel=NIxAZxI4x\",\"stock\":true},{\"i\":224,\"label\":\"Tasso effettivo nuovi prestiti personali\",\"code\":\"CFMZ6K5\",\"unit\":\"Percent\",\"n\":130,\"provenance\":{\"status\":\"OFFICIAL_ARCHIVE_OVERLAP_VERIFIED_NOT_PIT\",\"release_date\":\"2026-11-30\",\"automatic_sync_approved\":false,\"archive_filename\":\"results.csv\",\"archive_locator\":\"CFMZ6K5\",\"archive_url\":\"https://www.bankofengland.co.uk/boeapps/database/\",\"checked_as_of\":\"2026-12-02\",\"overlap_count\":4,\"overlap_discrepancies\":0},\"route\":{\"status\":\"official_archive_manual_import_verified\",\"automatic_sync_approved\":false,\"source_url\":\"https://www.bankofengland.co.uk/boeapps/database/\",\"checked_as_of\":\"2026-12-02\"},\"tokens\":[\"monthly average\",\"other loans\",\"new advances\",\"individuals and individual trusts\",\"in percent\",\"not seasonally adjusted\"],\"meta_url\":\"https://www.bankofengland.co.uk/boeapps/database/FromShowColumns.asp?CategId=6&FromCategoryList=Yes&HighlightCatValueDisplay=Weighted+average+interest+rate+-+other+loans&NewMeaningId=WLANF%2CWLNAFR%2CWLNF2%2CWLNF3%2CWLAFF%2CWLNOA%2CWLANFF%2CWL1%2CWL2%2CWL3%2CWLNF1%2CWLANF1%2CWLOA%2CWOLAOT%2CWLOAFT%2CWLAF1%2CWLAF2%2CWLAF3&Travel=NIxAZxI1x\",\"stock\":false},{\"i\":225,\"label\":\"Tasso effettivo nuovi prestiti imprese non finanziarie\",\"code\":\"CFMBJ82\",\"unit\":\"Percent\",\"n\":274,\"provenance\":{\"status\":\"OFFICIAL_ARCHIVE_OVERLAP_VERIFIED_NOT_PIT\",\"release_date\":\"2026-11-30\",\"automatic_sync_approved\":false,\"archive_filename\":\"results.csv\",\"archive_locator\":\"CFMBJ82\",\"archive_url\":\"https://www.bankofengland.co.uk/boeapps/database/\",\"checked_as_of\":\"2026-12-02\",\"overlap_count\":4,\"overlap_discrepancies\":0},\"route\":{\"status\":\"official_archive_manual_import_verified\",\"automatic_sync_approved\":false,\"source_url\":\"https://www.bankofengland.co.uk/boeapps/database/\",\"checked_as_of\":\"2026-12-02\"},\"tokens\":[\"monthly average\",\"other loans\",\"new advances\",\"private non-financial corporations\",\"in percent\",\"not seasonally adjusted\"],\"meta_url\":\"https://www.bankofengland.co.uk/boeapps/database/FromShowColumns.asp?CategId=6&FromCategoryList=Yes&HighlightCatValueDisplay=Weighted+average+interest+rate+-+other+loans&NewMeaningId=WLANF%2CWLNAFR%2CWLNF2%2CWLNF3%2CWLAFF%2CWLNOA%2CWLANFF%2CWL1%2CWL2%2CWL3%2CWLNF1%2CWLANF1%2CWLOA%2CWOLAOT%2CWLOAFT%2CWLAF1%2CWLAF2%2CWLAF3&Travel=NIxAZxI1x\",\"stock\":false},{\"i\":226,\"label\":\"Tasso effettivo prestiti imprese in essere\",\"code\":\"CFMHSDC\",\"unit\":\"Percent\",\"n\":274,\"provenance\":{\"status\":\"OFFICIAL_ARCHIVE_OVERLAP_VERIFIED_NOT_PIT\",\"release_date\":\"2026-11-30\",\"automatic_sync_approved\":false,\"archive_filename\":\"results.csv\",\"archive_locator\":\"CFMHSDC\",\"archive_url\":\"https://www.bankofengland.co.uk/boeapps/database/\",\"checked_as_of\":\"2026-12-02\",\"overlap_count\":4,\"overlap_discrepancies\":0},\"route\":{\"status\":\"official_archive_manual_import_verified\",\"automatic_sync_approved\":false,\"source_url\":\"https://www.bankofengland.co.uk/boeapps/database/\",\"checked_as_of\":\"2026-12-02\"},\"tokens\":[\"monthly average\",\"other loans\",\"private non-financial corporations\",\"in percent\",\"not seasonally adjusted\"],\"meta_url\":\"https://www.bankofengland.co.uk/boeapps/database/FromShowColumns.asp?CategId=6&FromCategoryList=Yes&HighlightCatValueDisplay=Weighted+average+interest+rate+-+other+loans&NewMeaningId=WLANF%2CWLNAFR%2CWLNF2%2CWLNF3%2CWLAFF%2CWLNOA%2CWLANFF%2CWL1%2CWL2%2CWL3%2CWLNF1%2CWLANF1%2CWLOA%2CWOLAOT%2CWLOAFT%2CWLAF1%2CWLAF2%2CWLAF3&Travel=NIxAZxI1x\",\"stock\":true}]")
LIMIT=4_000_000
class TableRows(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.stack=[];self.rows=[]
    def handle_starttag(self,tag,attrs):
        if tag=="tr":self.stack.append([])
        if tag=="input" and self.stack:
            a=dict(attrs)
            for k in ("value","name","id"):
                if a.get(k):self.stack[-1].append(a[k])
    def handle_data(self,data):
        if self.stack:self.stack[-1].append(data)
    def handle_endtag(self,tag):
        if tag=="tr" and self.stack:self.rows.append(" ".join(self.stack.pop()))
def normalized(s):return " ".join(s.casefold().split())
def metadata(raw,s):
    p=TableRows();p.feed(raw.decode("utf-8",errors="replace"))
    rows=[normalized(r) for r in p.rows if re.search(r"\b"+s["code"]+r"\b",r,re.I)]
    hits=[r for r in rows if all(t in r for t in s["tokens"]) and (not s["stock"] or "new advances" not in r)]
    need(len(hits)==1,"exact BoE catalogue definition")
    return hits[0]
def url(s,a,cutoff):
    return "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?"+urlencode({"csv.x":"yes","Datefrom":"01/Jan/"+min(a)[:4],"Dateto":cutoff.strftime("%d/%b/%Y"),"SeriesCodes":s["code"],"CSVF":"TN","UsingCodes":"Y","VPD":"Y","VFD":"N"})
def pack(u):
    raw,h=get(u);need(0<len(raw)<=LIMIT and sha(raw)==h,"source bytes")
    return {"sha":h,"b64":base64.b64encode(raw).decode()}
def unpack(p):
    raw=base64.b64decode(p["b64"],validate=True)
    need(0<len(raw)<=LIMIT and sha(raw)==p["sha"],"source digest")
    return raw
def acquire(data,cutoff):
    rows={};cache={}
    for s in SPECS:
        try:
            a=history(data["macro"]["GBP"][s["i"]],"M");u=url(s,a,cutoff)
            for k in (s["meta_url"],u):
                if k not in cache:cache[k]=pack(k)
            rows[str(s["i"])]={"status":"ACQUIRED","url":u}
        except Exception as e:rows[str(s["i"])]={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows,"sources":cache}
def parse(raw,s,cutoff):
    rd=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")));h=rd.fieldnames
    need(h and len(h)==2 and h[0].strip().lower()=="date" and h[1].strip()==s["code"],"BoE CSV identity")
    b={}
    for x in rd:
        if x[h[1]] in ("",None,".."):continue
        d=datetime.strptime(x[h[0]].strip(),"%d %b %Y").strftime("%Y-%m");q=Decimal(x[h[1]])
        need(d not in b and q.is_finite() and ending(d,"M")<=cutoff,"BoE period/value")
        b[d]=q
    return b
def promote(data,current,receipt,linked):
    ev=receipt.get("boe_credit_residual_v1") or {}
    if not ev:return [],{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"]);rows=[];reports=[]
    for p in SPECS:
        i=p["i"]
        try:
            s=current["macro"]["GBP"][i]
            need(data["macro"]["GBP"][i]==s and ("GBP",i) not in linked and not s.get("engine_series_id"),"independent row")
            need((s["label"],s["source_series_id"],s["unit"],s["frequency"])==(p["label"],p["code"],p["unit"],"monthly") and s["current_vintage_provenance"]==p["provenance"] and s["external_sync_route"]==p["route"],"pinned provenance")
            a=history(s,"M");u=url(p,a,cutoff);r=ev["rows"][str(i)]
            need(r["status"]=="ACQUIRED" and r["url"]==u,"source route")
            src=ev["sources"];desc=metadata(unpack(src[p["meta_url"]]),p);b=parse(unpack(src[u]),p,cutoff)
            need(len(a)>=p["n"] and a=={k:q for k,q in b.items() if min(a)<=k<=max(a)},"full exact overlap")
            tail=sorted((k,q) for k,q in b.items() if k>max(a))
            if tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k,q in tail];out["values"] += [float(q) for k,q in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,"M")==a|dict(tail),"append precision")
                out["staging_update_receipt"]={"status":"BOE_CREDIT_RESIDUAL_VERIFIED","source_url":u,"source_sha256":src[u]["sha"],"catalogue_url":p["meta_url"],"catalogue_sha256":src[p["meta_url"]]["sha"],"as_of":cutoff.isoformat(),"first_release_PIT_certified":False,"added":len(tail)}
                data["macro"]["GBP"][i]=out
                rows.append({"currency":"GBP","site_index":i,"label":s["label"],"state":"APPENDED","reason":"BOE_CREDIT_RESIDUAL_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"last_source_date":max(b),"metadata_verified":True})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
