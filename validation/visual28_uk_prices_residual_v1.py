"""UK derived PPI and official HPI. Preserve published overlays and reject new historical revisions."""
import copy,json,csv,io,base64,urllib.error
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_ons_direct_bulk_v1 import FILES,download_archive,archive_period
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_statcan_derived_v1 import prior
from validation.visual28_liquidity_batch_v1 import get
from urllib.parse import urlencode,urlparse
PPI={50:("GHIP",1,513),51:("GHIP",12,502),53:("GB7S",1,837),54:("GB7S",12,826),56:("GD74",1,214),57:("GD74",12,203),140:("GHIO",12,358)}
HPI={27:("Annual_Change","Percent YoY"),208:("Average_Price","GBP NSA"),209:("Average_Price_SA","GBP SA"),210:("Monthly_Change","% MoM NSA")}
SPECS=tuple(PPI)+tuple(HPI)
TITLES={"GHIP":"PPI INDEX INPUT - C Inputs into production of Manufactured products, excluding Climate Change Levy 2015=100","GB7S":"PPI INDEX OUTPUT DOMESTIC - C Manufactured products, excluding Duty 2015=100","GD74":"PPI INDEX IMPORT - ATC Total 2015=100","GHIO":"PPI INDEX INPUT - C_X_FBTP Inputs into production of Core manufactured products, excluding Climate Change Levy 2015=100"}
PPI_SHA="5310ddca2446eea5b4676910c8877885348247440ba60f464e982375831286c9"
HPI_SHA="802e3db6822b08551fed907de37d2265732a9e4af35399aa5a0bd0464199fce9"
PPI_URL="https://www.ons.gov.uk/file?"+urlencode({"uri":urlparse(FILES["ppi.csv"]).path+"/ppi.csv"})
HPI_BASE="https://publicdata.landregistry.gov.uk/market-trend-data/house-price-index-data/Average-prices-"
STATUS="UK_PRICES_RESIDUAL_VERIFIED"
from validation.visual28_eurostat_full_revision_v1 import fingerprint
# Reviewed 16 December release, Actions run 49800207060. Preserve the prior vintage.
PUBLISHED_WORKBOOK_SHA="ded65ca0eaad438e7d7631f79460f44319ae08bb467644fad222f7fc979f9c82"
REVIEWED_EDITION={
    50:("62b57ba2738635cbbba30fa6deeff82b49e5b8b662f11bdb49aee1a19cb894de","3bd2744b05d708d483e04044da0d5e75561d0b720959896cefc650fae3c63dca","8dc11fcdfa0d04b1fac9963308f739f1c68f8bbd49c0039fd7aba37618e178ba",5),
    51:("08c5eded187cddb072060cfd40458c1246cbf220756b3bcc4a973c2004187617","e8ae08450ed2da451874479baa64c45d07a3bd4bdb7fd91d71bb34d2c0e5f9f5","8dc11fcdfa0d04b1fac9963308f739f1c68f8bbd49c0039fd7aba37618e178ba",5),
    53:("f8045bbff5bbcb0652971b5747b5c6bdd67efbd8e682a87b2ae515abf5a0ead0","c6386f8ae7d9bd9636fc15c448a88a64725543f4bc91d3acdc05ca4d6274b4f0","8dc11fcdfa0d04b1fac9963308f739f1c68f8bbd49c0039fd7aba37618e178ba",2),
    54:("931fd5405579dd026995ee0492f0d8982523e251d3b6b29abacd8e9d0031be1e","9f3b29b0ab4cf1569cd161adf83be0cdd6db62658277395714e1f150b6e6bda4","8dc11fcdfa0d04b1fac9963308f739f1c68f8bbd49c0039fd7aba37618e178ba",0),
    56:("ff829d0db161e7d41524f80ccce6cd776972376ef8540b89bc522682bb5c24c2","f00574ace86b2cab3243c415eb3f1bbca088b53b29146a2334e866cfa037f38b","8dc11fcdfa0d04b1fac9963308f739f1c68f8bbd49c0039fd7aba37618e178ba",6),
    57:("618d51731eb611ee9e6994a5a8076471f28751a97a059fc955d69e48cd262536","6d92dd0c7569e5d35a207e0f0f64d5ea2a6e363c03163efa0707ec3248812495","8dc11fcdfa0d04b1fac9963308f739f1c68f8bbd49c0039fd7aba37618e178ba",8),
    140:("69aed63256ada97b9a9b1966df33a4c06173815b35c2d5cc306487bc15b79320","fca94d30ca2b3399565a91b41393296b7e8c90b2470f5e60cf66f5ed29323575","8dc11fcdfa0d04b1fac9963308f739f1c68f8bbd49c0039fd7aba37618e178ba",8),
    27:("0a00d8063eefb451dfab315d29771383e1dad400ba4d53d22a4ad2a436cafa59","2d6f01aa392fd2a1b9926224244e304db5ae92e1402e9a0d6a3a3cee45104d06","a486db05dc85411c0b26a18ae0aeb71a9afc704ae6400d2020d1df88968fcc9f",7),
    208:("d4285921e9da881d1abb56aeceb2a27ab1d33254245b52b79ccfb8eb85d1131f","638e5ca7a407c596da13873b2d10fedb8e9db7d5f96f208ff85446863c619b9e","a486db05dc85411c0b26a18ae0aeb71a9afc704ae6400d2020d1df88968fcc9f",12),
    209:("27c1068c9bd849553576e3e077eb8b14bc6c64cd6c11983eae7d77c2deb73b2f","0228d299e96197c2775b542d0d85c9d1d429d5460bcbb452c6e1c33f4295490c","a486db05dc85411c0b26a18ae0aeb71a9afc704ae6400d2020d1df88968fcc9f",12),
    210:("4a516cd1ce866efaf831d5c3eee42d37dc1398e97ae40dadea04c643a1718871","c8ca62bd50c4ac4a30aeb39d3bbff096d1aef437eb25dd5801666aa41f873d53","a486db05dc85411c0b26a18ae0aeb71a9afc704ae6400d2020d1df88968fcc9f",8),
}
def hpi_months(cutoff):
    for n in range(1,5):
        y,m=divmod(cutoff.year*12+cutoff.month-1-n,12)
        yield f"{y}-{m+1:02d}"
def evidence(raw,h,url):
    need(sha(raw)==h and 0<len(raw)<=80_000_000,"official evidence digest")
    return {"url":url,"sha":h,"b64":base64.b64encode(raw).decode()}
def workbook_url(k):
    from calendar import month_name,month_abbr
    y,m=map(int,k.split("-"))
    return "https://www.ons.gov.uk/file?"+urlencode({"uri":f"/economy/inflationandpriceindices/datasets/producerpriceinflationstatistics/december2008to{month_name[m].lower()}{y}/ppistatistics{month_abbr[m].lower()}{y}.xlsx"})
def parse_workbook(r,k):
    from openpyxl import load_workbook
    need(r["url"]==workbook_url(k),"ONS workbook route")
    w=load_workbook(io.BytesIO(unpack(r)),read_only=True,data_only=True)
    rows=w["Index"].values
    need(tuple(next(rows))==("Bulletin Period","Data Period","CDID","Index Value","Inflation Rate (1-month)","Inflation Rate (12-month)","Provisional Marker","Revision Marker","Publication Marker"),"published workbook schema")
    out={}
    for v in rows:
        if v[2] not in ("GHIP","GB7S","GD74"):continue
        need(v[0]==k and isinstance(v[1],str) and v[1]<=k and v[1] not in out.setdefault(v[2],{}),"workbook edition and unique period")
        out[v[2]][v[1]]=v[3:6]
    w.close()
    need(set(out)=={"GHIP","GB7S","GD74"} and all(max(x)==k for x in out.values()),"published workbook scope")
    return out
def acquire(cutoff):
    r={"cutoff":cutoff.isoformat()}
    try:
        # Keep only exact selected source columns, retaining full source digest and
        # replaying the parser from the original CSV bytes.
        b,h=download_archive(PPI_URL);r["ppi"]=evidence(b,h,PPI_URL)
    except Exception as e:r["ppi"]={"error":str(e)[:250]}
    try:
        ppi,rd=parse_ppi(r["ppi"],cutoff);k=max(ppi["GHIP"])
        u=workbook_url(k);b,h=download_archive(u);r["published"]=evidence(b,h,u)
    except Exception as e:r["published"]={"error":str(e)[:250]}
    for month in hpi_months(cutoff):
        u=HPI_BASE+month+".csv"
        try:
            b,h=get(u);r["hpi"]=evidence(b,h,u);r["hpi"]["month"]=month;break
        except urllib.error.HTTPError as e:
            if e.code==404:continue
            r["hpi"]={"error":str(e)[:250]};break
        except Exception as e:r["hpi"]={"error":str(e)[:250]};break
    return r
def unpack(r):
    need("b64" in r,r.get("error","source unavailable"))
    b=base64.b64decode(r["b64"],validate=True);need(0<len(b)<=80_000_000 and sha(b)==r["sha"],"source digest")
    return b
def parse_ppi(r,cutoff):
    from datetime import datetime
    need(r["url"]==PPI_URL,"ONS route")
    table=list(csv.reader(io.StringIO(unpack(r).decode("utf-8-sig"))))
    heads=[x for x in table if x and x[0].strip().lower()=="cdid"]
    dates=[x[1] for x in table if len(x)>1 and x[0].strip().lower()=="release date"]
    need(len(heads)==len(dates)==1 and table[0][0].strip().lower()=="title","ONS header")
    rd=None
    for fmt in ("%d-%m-%Y","%d/%m/%Y","%d %B %Y","%d %b %Y"):
        try:rd=datetime.strptime(dates[0].strip(),fmt).date();break
        except ValueError:pass
    need(rd is not None and rd<=cutoff,"publisher release date")
    out={}
    for code,title in TITLES.items():
        hits=[i for i,v in enumerate(heads[0]) if v.strip()==code]
        need(len(hits)==1,"CDID identity")
        j=hits[0];need(" ".join(table[0][j].split())==" ".join(title.split()),"ONS publisher title")
        z={}
        for row in table:
            if len(row)<=j:continue
            k=archive_period(row[0],"M")
            if k is None or ending(k,"M")>cutoff:continue
            v=row[j].strip()
            if v in ("","..",":","-","[x]","[z]","[c]","[u]"):continue
            q=Decimal(v.replace(",",""));need(q.is_finite() and k not in z,"unique finite period");z[k]=q
        out[code]=z
    return out,rd.isoformat()
def parse_hpi(r,cutoff):
    need(r["month"] in set(hpi_months(cutoff)) and r["url"]==HPI_BASE+r["month"]+".csv","official HPI edition")
    rows=csv.DictReader(io.StringIO(unpack(r).decode("utf-8-sig")))
    need(set(rows.fieldnames or [])=={"Date","Region_Name","Area_Code","Average_Price","Monthly_Change","Annual_Change","Average_Price_SA"},"HPI columns")
    out={col:{} for col,_ in HPI.values()}
    for x in rows:
        if x["Area_Code"]!="K02000001":continue
        need(x["Region_Name"]=="United Kingdom","UK geography")
        k=x["Date"][:7];need(date.fromisoformat(x["Date"]).day==1 and k<=r["month"],"HPI date")
        for col in out:
            if not x[col]:continue
            q=Decimal(x[col]);need(q.is_finite() and k not in out[col],"HPI unique numeric period");out[col][k]=q
    need(all(max(z)==r["month"] for z in out.values()),"HPI edition latest")
    return out
def promote(d,current,receipt,linked):
    ev=receipt.get("uk_prices_residual_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    try:ppi,release=parse_ppi(ev["ppi"],cutoff);pe=None
    except Exception as e:pe=str(e)[:250]
    try:
        need(pe is None,"ONS index unavailable")
        workbook=parse_workbook(ev["published"],max(ppi["GHIP"]));we=None
    except Exception as e:we=str(e)[:250]
    try:hpi=parse_hpi(ev["hpi"],cutoff);he=None
    except Exception as e:he=str(e)[:250]
    for i in SPECS:
        try:
            s=current["macro"]["GBP"][i];need(d["macro"]["GBP"][i]==s and ("GBP",i) not in linked and not s.get("engine_series_id"),"independent input")
            need(s["frequency"]=="monthly","monthly identity");p=s["current_vintage_provenance"]
            need(p["status"]=="OFFICIAL_ARCHIVE_CURRENT_REVISED_NOT_PIT","archive provenance")
            a=history(s,"M")
            if i in PPI:
                need(pe is None,pe or "ONS unavailable");code,lag,n=PPI[i]
                sid="GHIO_YOY_DERIVED" if i==140 else "ONS_UK_"+code+("_MOM" if lag==1 else "_YOY")
                need(s["source_series_id"]==sid and s["source_url"]==FILES["ppi.csv"] and p["cdid"]==code and p["sha256"]==PPI_SHA and p["source_title"]==TITLES[code] and p["archive"]=="ppi.csv" and s["unit"]==("% MoM" if lag==1 else "% YoY") and len(a)>=n,"PPI provenance")
                z=ppi[code];b={k:Decimal(str(round((float(v)/float(z[prior(k,lag)])-1)*100,4))) for k,v in z.items() if prior(k,lag) in z and z[prior(k,lag)]}
                overlays={k:Decimal(str(v)) for k,v in p.get("published_overlap_values",{}).items()}
                need(len(overlays)==(0 if i==140 else 13),"reviewed overlays")
                checks={k:Decimal(str(v)) for k,v in overlays.items()}
                for k,printed,derived in p.get("overlap_audit",{}).get("differences",[]):
                    need(k in overlays and overlays[k]==Decimal(str(printed)),"overlay identity");checks[k]=Decimal(str(derived))
                published_keys=set()
                if i!=140 and we is None:
                    prev=s.get("staging_update_receipt") or {}
                    published={k:Decimal(str(v[1 if lag==1 else 2])) for k,v in workbook[code].items() if isinstance(v[1 if lag==1 else 2],(int,float))}
                    published_keys=set(overlays)|set(prev.get("published_rate_periods",[]))|{k for k in published if k>max(a)}
                    need(published_keys<=set(published) and all(Decimal(str(workbook[code][k][0]))==z[k] for k in published_keys),"official printed rate and index edition agreement")
                    b.update({k:published[k] for k in published_keys})
                    method="ONS index-derived historical growth and official published monthly/annual rates"
                else:
                    need(all(k in b and b[k]==v for k,v in checks.items()),"underlying published-overlay vintage changed")
                    b.update(overlays);method="ONS index-derived growth, four decimals; original published overlap retained"
                source=ev["ppi"]
            else:
                need(he is None,he or "HPI unavailable");col,unit=HPI[i]
                need(s["source_series_id"]=="UKHPI_K02000001_"+col and s["unit"]==unit and p["area_code"]=="K02000001" and p["column"]==col and p["sha256"]==HPI_SHA and s["source_url"]==HPI_BASE+"2026-09.csv" and len(a)>=261,"HPI archive identity")
                b=hpi[col];source=ev["hpi"];method="UK national official HPI archive"
            overlap={k:v for k,v in b.items() if min(a)<=k<=max(a)}
            need(set(overlap)==set(a),"incomplete historical coverage")
            revised=overlap!=a
            if revised:
                need(i in REVIEWED_EDITION,"unreviewed historical revision")
                old_pin,new_pin,source_pin,number=REVIEWED_EDITION[i]
                need(fingerprint(a)==old_pin and fingerprint({k:v for k,v in b.items() if k>=min(a)})==new_pin and source["sha"]==source_pin and sum(a[k]!=b[k] for k in a)==number,"unreviewed source edition")
                if i in PPI and i!=140:need(we is None and ev["published"]["sha"]==PUBLISHED_WORKBOOK_SHA,"reviewed published workbook edition")
            tail=sorted(k for k in b if k>max(a));ordinal=lambda k:int(k[:4])*12+int(k[-2:])
            need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"monthly continuity")
            if tail or revised:
                out=copy.deepcopy(s)
                if revised:out["values"]=[float(b[k]) for k in a]
                out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"] += [float(b[k]) for k in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,"M")==overlap|{k:b[k] for k in tail},"numeric roundtrip")
                out["staging_update_receipt"]={"status":STATUS,"source_url":source["url"],"source_sha256":source["sha"],"method":method,"first_release_PIT_certified":False,"observed_as_of":ev["cutoff"],"added":len(tail),"prior_staging_update_receipt":s.get("staging_update_receipt")}
                if i in PPI and i!=140 and we is None:
                    out["staging_update_receipt"].update(published_rate_periods=sorted(published_keys),published_workbook_sha256=ev["published"]["sha"],published_workbook_url=ev["published"]["url"])
                if revised:
                    out["staging_update_receipt"].update(previous_site_history={k:copy.deepcopy(s[k]) for k in ("dates","values","last_date","last_value","observation_count")},prior_staging_update_receipt=s.get("staging_update_receipt"),reviewed_run=49800207060,revised=sum(a[k]!=b[k] for k in a))
                d["macro"]["GBP"][i]=out;rows.append({"currency":"GBP","site_index":i,"label":s["label"],"state":"REVISED" if revised else "APPENDED","reason":STATUS,"added":len(tail),"revised":sum(a[k]!=b[k] for k in a)})
            reports.append({"i":i,"status":"REVISED_VERIFIED" if revised else ("APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD"),"added":len(tail),"overlap":len(a),"latest":max(b),"source_sha":source["sha"]})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
