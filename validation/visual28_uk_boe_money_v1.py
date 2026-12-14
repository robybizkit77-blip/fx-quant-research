"""Reviewed Bank of England monthly money and mortgage approval histories."""
import copy,base64,json,csv,io,concurrent.futures
from datetime import date,datetime
from decimal import Decimal
from urllib.parse import urlencode
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import ending,period,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
SPECS={
7:("LPMVTVX","UK_MORTGAGE_APPROVALS_HOUSE_PURCHASE_SA_history_value","Number","1978332d059fb394261c01b3dd9601a3c3e00fea01d7b9e348974096dc3fe14e","b308f9976ae4e139fadfb8cca1db835fa1752c91ba52df69944fdc9767260409",82),
13:("LPMAUYN","UK_M4_SA_history_value","GBP millions","46ce8b234cb16fb73f02391e1284ae7b4a435f18483f969be84db7bd0af482f8","1c324a661976a2b4dc37d066e1229c9b7267b90036bbf5560b38e5ddbe491c3c",84)}
STATUS="UK_BOE_MONEY_REVIEWED_VERIFIED"
def hist(s):
    out={}
    for k,v in zip(s["dates"],s["values"]):
        try:p=period(k,"M")
        except Exception:p=datetime.strptime(k,"%d %b %Y").strftime("%Y-%m")
        q=Decimal(str(v));need(p not in out and q.is_finite(),"unique finite period");out[p]=q
    need(len(out)==len(s["dates"])==len(s["values"])==s["observation_count"] and list(out)==sorted(out),"complete history")
    return out
def fmt(k,old):
    if " " in old:return ending(k,"M").strftime("%d %b %Y")
    return format_period(k,"M",old)
def url(code,a,cutoff):
    return "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?"+urlencode({"csv.x":"yes","Datefrom":"01/Jan/"+min(a)[:4],"Dateto":cutoff.strftime("%d/%b/%Y"),"SeriesCodes":code,"CSVF":"TN","UsingCodes":"Y","VPD":"Y","VFD":"N"})
def acquire(d,cutoff):
    def one(i):
        try:
            u=url(SPECS[i][0],hist(d["macro"]["GBP"][i]),cutoff);b,h=get(u);need(sha(b)==h and 0<len(b)<=4000000,"digest")
            return str(i),{"url":u,"sha":h,"b64":base64.b64encode(b).decode()}
        except Exception as e:return str(i),{"error":str(e)[:250]}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:r=dict(pool.map(one,SPECS))
    return {"cutoff":cutoff.isoformat(),"rows":r}
def promote(d,current,receipt,linked):
    ev=receipt.get("uk_boe_money_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for i,(code,engine,unit,oldfp,newfp,nrev) in SPECS.items():
        try:
            s=current["macro"]["GBP"][i];need(d["macro"]["GBP"][i]==s and ("GBP",i) not in linked,"independent scope")
            need(s["engine_series_id"]==engine and s["unit"]==unit and s["frequency"]=="monthly","site identity")
            a=hist(s);r=ev["rows"][str(i)];b=base64.b64decode(r["b64"],validate=True)
            need(r["url"]==url(code,a,cutoff) and sha(b)==r["sha"] and 0<len(b)<=4000000,"source evidence")
            rd=csv.DictReader(io.StringIO(b.decode("utf-8-sig")));need(len(rd.fieldnames)==2 and rd.fieldnames[0].lower()=="date" and rd.fieldnames[1]==code,"BoE series header")
            z={}
            for x in rd:
                if x[code] in ("",None,".."):continue
                k=datetime.strptime(x[rd.fieldnames[0]].strip(),"%d %b %Y").strftime("%Y-%m");q=Decimal(x[code])
                need(k not in z and q.is_finite(),"unique source period")
                if k>=min(a) and ending(k,"M")<=cutoff:z[k]=q
            old={k:v for k,v in z.items() if k<=max(a)};need(set(old)==set(a),"complete overlap")
            delta=[k for k in a if a[k]!=old[k]];tail=sorted(k for k in z if k>max(a));prior=s.get("staging_update_receipt") or {}
            first=prior.get("status")!=STATUS
            if first:need(fingerprint(a)==oldfp and fingerprint(z)==newfp and len(delta)==nrev and len(tail)==1,"reviewed numerical edition")
            else:need(fingerprint(hist(prior["previous_site_history"]))==oldfp and not delta,"new revision requires review")
            ordinal=lambda k:int(k[:4])*12+int(k[-2:]);need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"monthly continuity")
            if delta or tail:
                out=copy.deepcopy(s);out["dates"] += [fmt(k,s["last_date"]) for k in tail];out["values"]=[float(z[k]) for k in sorted(z)]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(hist(out)==z,"numeric roundtrip")
                rec=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":49312432605,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
                rec.setdefault("events",[]).append({"as_of":ev["cutoff"],"source_url":r["url"],"source_sha256":r["sha"],"added":len(tail),"revised":len(delta),"revisions":[[k,str(a[k]),str(z[k])] for k in delta]})
                out["staging_update_receipt"]=rec;d["macro"]["GBP"][i]=out
                rows.append({"currency":"GBP","site_index":i,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
