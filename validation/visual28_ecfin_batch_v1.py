"""ECFIN common official survey archive. Reviewed migration retains previous site history.
Subsequent editions append only on exact historical overlap; new revisions block for review."""
import base64,copy,hashlib,io,json,re,urllib.request,zipfile
from datetime import date,datetime
from decimal import Decimal
from urllib.parse import urljoin,urlsplit
from validation.visual28_guarded_append_v1 import need
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_fso_source_review_v1 import AssetPage
from validation.visual28_eurostat_direct_bulk_v1 import history,format_period
PAGE="https://economy-finance.ec.europa.eu/economic-forecast-and-surveys/business-and-consumer-surveys/download-business-and-consumer-survey-data/time-series_en"
PAT=r"https://ec\.europa\.eu/economy_finance/db_indicators/surveys/documents/series/nace2_ecfin_(\d{4})/all_surveys_total_sa_nace2\.zip"
ORIGINAL_SHA="c97ada973ef0b0a35fa85a336afe6155d0ee1a89daa91149e68bad56f0d89642"
REVIEWED_SHA="787537ac2250d507bf10718af93856a7678f6077c5da0d999ff69e959110680d"
REVIEWED_RUN=48631446440
SPECS={int(k):v for k,v in json.loads("{\"41\":[\"ECFIN_EA_INDU_002\",\"INDU.EA.TOT.2.BS.M\",\"Industria — livello portafoglio ordini\",\"Saldo %\",\"monthly\",22],\"42\":[\"ECFIN_EA_INDU_003\",\"INDU.EA.TOT.3.BS.M\",\"Industria — portafoglio ordini export\",\"Saldo %\",\"monthly\",22],\"43\":[\"ECFIN_EA_INDU_005\",\"INDU.EA.TOT.5.BS.M\",\"Industria — produzione attesa\",\"Saldo %\",\"monthly\",22],\"44\":[\"ECFIN_EA_BUIL_003\",\"BUIL.EA.TOT.3.BS.M\",\"Costruzioni — portafoglio ordini\",\"Saldo %\",\"monthly\",12],\"176\":[\"CONS.EA.TOT.2.BS.M\",\"CONS.EA.TOT.2.BS.M\",\"Famiglie — situazione finanziaria attesa · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"177\":[\"CONS.EA.TOT.4.BS.M\",\"CONS.EA.TOT.4.BS.M\",\"Famiglie — situazione economica attesa · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"178\":[\"CONS.EA.TOT.5.BS.M\",\"CONS.EA.TOT.5.BS.M\",\"Famiglie — prezzi percepiti · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"179\":[\"CONS.EA.TOT.6.BS.M\",\"CONS.EA.TOT.6.BS.M\",\"Famiglie — prezzi attesi · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"180\":[\"CONS.EA.TOT.7.BS.M\",\"CONS.EA.TOT.7.BS.M\",\"Famiglie — disoccupazione attesa · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"181\":[\"CONS.EA.TOT.8.BS.M\",\"CONS.EA.TOT.8.BS.M\",\"Famiglie — acquisti importanti correnti · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"182\":[\"CONS.EA.TOT.9.BS.M\",\"CONS.EA.TOT.9.BS.M\",\"Famiglie — acquisti importanti attesi · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"183\":[\"CONS.EA.TOT.11.BS.M\",\"CONS.EA.TOT.11.BS.M\",\"Famiglie — risparmio atteso · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"184\":[\"CONS.EA.TOT.12.BS.M\",\"CONS.EA.TOT.12.BS.M\",\"Famiglie — situazione finanziaria corrente · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"185\":[\"CONS.EA.TOT.14.BS.Q\",\"CONS.EA.TOT.14.BS.Q\",\"Famiglie — acquisto/costruzione abitazione attesi · archivio ECFIN set 2026\",\"Saldo %\",\"quarterly\",147],\"186\":[\"CONS.EA.TOT.15.BS.Q\",\"CONS.EA.TOT.15.BS.Q\",\"Famiglie — migliorie abitazione attese · archivio ECFIN set 2026\",\"Saldo %\",\"quarterly\",147],\"187\":[\"INDU.EA.TOT.1.BS.M\",\"INDU.EA.TOT.1.BS.M\",\"Industria — produzione osservata · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"188\":[\"INDU.EA.TOT.4.BS.M\",\"INDU.EA.TOT.4.BS.M\",\"Industria — scorte prodotti finiti · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"189\":[\"INDU.EA.TOT.6.BS.M\",\"INDU.EA.TOT.6.BS.M\",\"Industria — prezzi di vendita attesi · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"190\":[\"INDU.EA.TOT.7.BS.M\",\"INDU.EA.TOT.7.BS.M\",\"Industria — occupazione attesa · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"191\":[\"INDU.EA.TOT.9.BS.Q\",\"INDU.EA.TOT.9.BS.Q\",\"Industria — capacità produttiva corrente · archivio ECFIN set 2026\",\"Saldo %\",\"quarterly\",167],\"192\":[\"INDU.EA.TOT.11.BS.Q\",\"INDU.EA.TOT.11.BS.Q\",\"Industria — nuovi ordini osservati · archivio ECFIN set 2026\",\"Saldo %\",\"quarterly\",167],\"193\":[\"INDU.EA.TOT.13.QPS.Q\",\"INDU.EA.TOT.13.QPS.Q\",\"Industria — utilizzo capacità produttiva · archivio ECFIN set 2026\",\"% capacità utilizzata\",\"quarterly\",167],\"194\":[\"INDU.EA.TOT.15.BS.Q\",\"INDU.EA.TOT.15.BS.Q\",\"Industria — competitività intra UE · archivio ECFIN set 2026\",\"Saldo %\",\"quarterly\",121],\"195\":[\"INDU.EA.TOT.16.BS.Q\",\"INDU.EA.TOT.16.BS.Q\",\"Industria — competitività extra UE · archivio ECFIN set 2026\",\"Saldo %\",\"quarterly\",120],\"196\":[\"BUIL.EA.TOT.1.BS.M\",\"BUIL.EA.TOT.1.BS.M\",\"Costruzioni — attività osservata · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"197\":[\"BUIL.EA.TOT.4.BS.M\",\"BUIL.EA.TOT.4.BS.M\",\"Costruzioni — occupazione attesa · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"198\":[\"BUIL.EA.TOT.5.BS.M\",\"BUIL.EA.TOT.5.BS.M\",\"Costruzioni — prezzi attesi · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"199\":[\"RETA.EA.TOT.1.BS.M\",\"RETA.EA.TOT.1.BS.M\",\"Retail — vendite osservate · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"200\":[\"RETA.EA.TOT.2.BS.M\",\"RETA.EA.TOT.2.BS.M\",\"Retail — scorte correnti · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"201\":[\"RETA.EA.TOT.3.BS.M\",\"RETA.EA.TOT.3.BS.M\",\"Retail — ordini attesi · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",500],\"202\":[\"RETA.EA.TOT.4.BS.M\",\"RETA.EA.TOT.4.BS.M\",\"Retail — attività attesa · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",501],\"203\":[\"RETA.EA.TOT.5.BS.M\",\"RETA.EA.TOT.5.BS.M\",\"Retail — occupazione attesa · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",498],\"204\":[\"RETA.EA.TOT.6.BS.M\",\"RETA.EA.TOT.6.BS.M\",\"Retail — prezzi attesi · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",429],\"205\":[\"SERV.EA.TOT.1.BS.M\",\"SERV.EA.TOT.1.BS.M\",\"Servizi — situazione attività osservata · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",378],\"206\":[\"SERV.EA.TOT.2.BS.M\",\"SERV.EA.TOT.2.BS.M\",\"Servizi — domanda osservata · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",378],\"207\":[\"SERV.EA.TOT.3.BS.M\",\"SERV.EA.TOT.3.BS.M\",\"Servizi — domanda attesa · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",378],\"208\":[\"SERV.EA.TOT.5.BS.M\",\"SERV.EA.TOT.5.BS.M\",\"Servizi — occupazione attesa · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",366],\"209\":[\"SERV.EA.TOT.6.BS.M\",\"SERV.EA.TOT.6.BS.M\",\"Servizi — prezzi attesi · archivio ECFIN set 2026\",\"Saldo %\",\"monthly\",282],\"210\":[\"SERV.EA.TOT.8.QPS.Q\",\"SERV.EA.TOT.8.QPS.Q\",\"Servizi — utilizzo capacità produttiva · archivio ECFIN set 2026\",\"% capacità utilizzata\",\"quarterly\",61]}").items()}
PINS={int(k):v for k,v in json.loads("{\"41\":[22,7,20,8,0],\"42\":[22,9,20,11,0],\"43\":[22,10,20,19,0],\"44\":[12,0,10,6,0],\"176\":[501,47,501,0,2],\"177\":[501,119,501,0,2],\"178\":[501,56,501,0,2],\"179\":[501,169,501,0,2],\"180\":[501,71,501,0,2],\"181\":[501,136,501,0,2],\"182\":[501,144,501,0,2],\"183\":[501,68,501,0,2],\"184\":[501,36,501,0,2],\"185\":[147,37,147,0,1],\"186\":[147,66,147,0,1],\"187\":[501,17,501,0,2],\"188\":[501,44,501,0,2],\"189\":[501,76,501,0,2],\"190\":[501,57,501,0,2],\"191\":[167,40,167,0,1],\"192\":[167,11,167,0,1],\"193\":[167,17,167,0,1],\"194\":[121,25,121,0,1],\"195\":[120,0,120,0,1],\"196\":[501,44,501,0,2],\"197\":[501,155,501,0,2],\"198\":[501,85,501,0,2],\"199\":[501,189,501,0,2],\"200\":[501,465,501,0,2],\"201\":[500,118,500,0,2],\"202\":[501,93,501,0,2],\"203\":[498,473,498,0,2],\"204\":[429,164,429,0,2],\"205\":[378,34,378,0,2],\"206\":[378,63,378,0,2],\"207\":[378,42,378,0,2],\"208\":[366,334,366,0,2],\"209\":[282,230,282,0,2],\"210\":[61,0,61,0,1]}").items()}
LIMIT=20_000_000
def sha(b):return hashlib.sha256(b).hexdigest()
def hist_sha(row):return sha(json.dumps([row["dates"],row["values"]],ensure_ascii=True,separators=(",",":"),allow_nan=False).encode())
def edition(url):
    m=re.fullmatch(PAT,url);need(m is not None,"official ECFIN archive URL")
    n=m[1];return date(2000+int(n[:2]),int(n[2:]),1)
def fetch(url):
    edition(url)
    req=urllib.request.Request(url,headers={"User-Agent":"FX Quant Research validation/1.0"})
    with urllib.request.urlopen(req,timeout=60) as f:
        need(f.status==200 and f.url==url,"official archive response")
        raw=f.read(LIMIT+1)
    need(0<len(raw)<=LIMIT,"bounded archive")
    return raw
def acquire(cutoff):
    raw,h=get(PAGE);p=AssetPage();p.feed(raw.decode("utf-8-sig"))
    urls={urljoin(PAGE,u) for u,label in p.links if re.fullmatch(PAT,urljoin(PAGE,u))}
    need(len(urls)==1,"unique current SA archive")
    url=urls.pop();ed=edition(url);need(ed<=cutoff,"future edition")
    b=fetch(url);old=None
    if sha(b)==REVIEWED_SHA:
        prior=url.replace("nace2_ecfin_2611","nace2_ecfin_2609")
        old=fetch(prior);need(sha(old)==ORIGINAL_SHA,"original September archive changed")
    return {"status":"ACQUIRED","cutoff":cutoff.isoformat(),"page_sha256":h,"url":url,"sha256":sha(b),"zip_b64":base64.b64encode(b).decode(),"prior_zip_b64":base64.b64encode(old).decode() if old else None}
def parse(raw,url):
    from openpyxl import load_workbook
    ed=edition(url);latest_month=ed.strftime("%Y-%m");latest_q=f"{ed.year}-Q{(ed.month-1)//3+1}"
    members={"BUIL":("building_total_sa_nace2.xlsx","BUILDING"),"CONS":("consumer_total_sa_nace2.xlsx","CONSUMER"),"INDU":("industry_total_sa_nace2.xlsx","INDUSTRY"),"RETA":("retail_total_sa_nace2.xlsx","RETAIL TRADE"),"SERV":("services_total_sa_nace2.xlsx","SERVICES")}
    found={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        fs=z.infolist();need(len({x.filename for x in fs})==len(fs) and sum(x.file_size for x in fs)<=35_000_000,"archive bounds")
        for family,(member,sheet) in members.items():
            wb=load_workbook(io.BytesIO(z.read(member)),read_only=True,data_only=True)
            try:
                for f,word in (("M","MONTHLY"),("Q","QUARTERLY")):
                    want={s[1]:i for i,s in SPECS.items() if s[1].startswith(family+".") and s[1].endswith("."+f)}
                    if not want:continue
                    ws=wb[sheet+" "+word];ws.reset_dimensions();it=iter(ws.values);header=next(it)
                    cols={j:want[v] for j,v in enumerate(header) if isinstance(v,str) and v in want}
                    need(len(cols)==len(want) and len(set(cols.values()))==len(want),"exact survey identities")
                    for i in cols.values():need(i not in found,"duplicate identity");found[i]={}
                    for row in it:
                        if not row or row[0] is None:continue
                        if f=="M":
                            need(isinstance(row[0],(date,datetime)),"monthly period")
                            d=row[0].strftime("%Y-%m");need(d<=latest_month,"future monthly observation")
                        else:
                            d=str(row[0]);need(re.fullmatch(r"\d{4}-Q[1-4]",d) and d<=latest_q,"quarterly survey period")
                        for j,i in cols.items():
                            if j>=len(row) or row[j] in (None,"NA",""):continue
                            q=Decimal(str(row[j]));need(q.is_finite() and d not in found[i],"finite unique observation")
                            found[i][d]=q
            finally:wb.close()
    need(set(found)==set(SPECS) and all(found.values()),"complete ECFIN cohort")
    return found
def decode(p):
    cutoff=date.fromisoformat(p["cutoff"]);need(edition(p["url"])<=cutoff and re.fullmatch(r"[a-f0-9]{64}",p["page_sha256"]),"edition receipt")
    raw=base64.b64decode(p["zip_b64"],validate=True)
    need(0<len(raw)<=LIMIT and sha(raw)==p["sha256"],"archive digest")
    now=parse(raw,p["url"]);prior={}
    if p.get("prior_zip_b64"):
        b=base64.b64decode(p["prior_zip_b64"],validate=True)
        need(0<len(b)<=LIMIT and sha(b)==ORIGINAL_SHA and p["sha256"]==REVIEWED_SHA,"reviewed archive digest")
        prior=parse(b,p["url"].replace("nace2_ecfin_2611","nace2_ecfin_2609"))
    return now,prior
def shift(d,f):
    if f=="M":
        y,m=map(int,d.split("-"));n=y*12+m;return f"{n//12:04d}-{n%12+1:02d}"
    n=int(d[:4])*4+int(d[-1]);return f"{n//4:04d}-Q{n%4+1}"
def one(old,i,b,prior,p,linked):
    ident,code,label,unit,freq,n=SPECS[i];f=code[-1]
    need(("EUR",i) not in linked,"shared dependency not approved")
    need((old["source_series_id"],old["label"],old["unit"],old["frequency"])==(ident,label,unit,freq),"canonical identity")
    need(not old.get("latest_only") and not old.get("proxy"),"unsupported row type")
    a=history(old,f);need(len(a)>=n and set(a)<=set(b),"complete historical overlap")
    need({d for d in b if min(a)<=d<=max(a)}==set(a),"additional historical periods need review")
    delta={d:(a[d],b[d]) for d in a if a[d]!=b[d]}
    tail=sorted((d,v) for d,v in b.items() if d>max(a));d=max(a)
    for k,v in tail:d=shift(d,f);need(k==d,"missing intervening period")
    previous=old.get("staging_update_receipt") or {}
    initial=previous.get("status")!="ECFIN_REVIEWED_VINTAGE"
    if initial:
        need(p["sha256"]==REVIEWED_SHA and prior,"initial reviewed edition only")
        common=set(a)&set(prior)
        need([len(a),len(delta),len(common),sum(a[d]!=prior[d] for d in common),len(tail)]==PINS[i],"reviewed edition counts")
        if i>=176:
            need((old.get("current_vintage_provenance") or {}).get("file_sha256")==ORIGINAL_SHA and a=={d:prior[d] for d in a if d in prior},"original archive exact replay")
        else:
            need((old.get("external_sync_route") or {}).get("provider")=="ECFIN","mixed vintage source identity")
        # Save complete original site history, including the four mixed-vintage rows.
        out=copy.deepcopy(old)
        out["dates"]+= [format_period(d,f,old["last_date"]) for d,v in tail]
        out["values"]=[float(b[d]) for d in a]+[float(v) for d,v in tail]
        out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
        need(history(out,f)=={d:b[d] for d in a}|dict(tail),"migration roundtrip")
        out["staging_update_receipt"]={"status":"ECFIN_REVIEWED_VINTAGE","source_url":p["url"],"source_sha256":p["sha256"],"source_series_id":code,"reviewed_run":REVIEWED_RUN,"original_publisher_archive_verified":i>=176,"first_release_PIT_certified":False,"previous_site_history":{"dates":list(old["dates"]),"values":list(old["values"]),"history_sha256":hist_sha(old),"prior_staging_update_receipt":old.get("staging_update_receipt")},"active_history_sha256":hist_sha(out),"revised":len(delta),"added":len(tail),"quarterly_observations":"Survey quarter labels, not quarter-end release dates; Q4 published in November edition; preliminary where flagged by publisher"}
        return out,{"site_index":i,"status":"REVIEWED_VINTAGE","added":len(tail),"revised":len(delta),"overlap":len(a)}
    need(hist_sha(old)==previous["active_history_sha256"] and hist_sha(previous["previous_site_history"])==previous["previous_site_history"]["history_sha256"],"retained history digest")
    need(not delta,"new historical revisions require review")
    if not tail:return None,{"site_index":i,"status":"VERIFIED_NO_NEW_PERIOD","added":0,"revised":0,"overlap":len(a)}
    out=copy.deepcopy(old);out["dates"] += [format_period(d,f,old["last_date"]) for d,v in tail];out["values"] += [float(v) for d,v in tail]
    out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
    need(history(out,f)==a|dict(tail),"append roundtrip")
    r=out["staging_update_receipt"];r["active_history_sha256"]=hist_sha(out);r.setdefault("subsequent_appends",[]).append({"url":p["url"],"sha256":p["sha256"],"added":len(tail),"cutoff":p["cutoff"]})
    return out,{"site_index":i,"status":"APPEND_VERIFIED","added":len(tail),"revised":0,"overlap":len(a)}
def promote(data,current,receipt,linked):
    p=receipt.get("ecfin_batch_v1") or {}
    if p.get("status")!="ACQUIRED":return [],{"status":p.get("status","NO_EVIDENCE"),"verified":0,"added":0,"revised":0,"rows":[]}
    try:now,prior=decode(p)
    except Exception as ex:return [],{"status":"BLOCKED_SOURCE","verified":0,"added":0,"revised":0,"reason":str(ex)[:250],"rows":[]}
    updates=[];reports=[]
    for i in SPECS:
        try:
            old=current["macro"]["EUR"][i];need(data["macro"]["EUR"][i]==old,"competing row")
            out,rep=one(old,i,now[i],prior.get(i,{}),p,linked)
            reports.append(rep)
            if out is not None:updates.append((i,out,rep))
        except Exception as ex:reports.append({"site_index":i,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(ex)[:250]})
    # Atomic first migration: do not publish partial revisions if any member fails.
    initial=any((current["macro"]["EUR"][i].get("staging_update_receipt") or {}).get("status")!="ECFIN_REVIEWED_VINTAGE" for i in SPECS)
    verified=sum(r["status"]!="BLOCKED_REVIEW" for r in reports)
    if initial and verified!=len(SPECS):return [],{"status":"BLOCKED_ATOMIC_MIGRATION","verified":0,"added":0,"revised":0,"rows":reports}
    rows=[]
    for i,out,rep in updates:
        data["macro"]["EUR"][i]=out
        rows.append({"currency":"EUR","site_index":i,"label":out["label"],"state":"APPENDED" if rep["added"] else "REVISED","reason":"ECFIN_REVIEWED_VINTAGE","added":rep["added"]})
    return rows,{"status":"SOURCE_REPLAY","verified":verified,"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    receipt=json.loads(a.receipt.read_text())
    try:payload=acquire(date.today())
    except Exception as ex:payload={"status":"SOURCE_UNAVAILABLE","reason":str(ex)[:250]}
    receipt["ecfin_batch_v1"]=payload;a.receipt.write_text(json.dumps(receipt,sort_keys=True,indent=2))
    print("ECFIN_ACQUISITION",json.dumps({k:v for k,v in payload.items() if k not in ("zip_b64","prior_zip_b64")}))
if __name__=="__main__":main()
