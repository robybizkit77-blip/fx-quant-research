"""RBNZ official workbook acquisition, exact series identities, append-only replay.
Compact extraction receipts retain source hashes, not the original workbook bytes.
No automatic historical revisions or first-release PIT certification."""
import calendar,copy,hashlib,html,io,json,re,time,urllib.request,urllib.error,urllib.parse
from datetime import date,datetime
from decimal import Decimal,ROUND_HALF_UP
from collections import defaultdict
from validation.visual28_guarded_append_v1 import need
from validation.visual28_eurostat_direct_bulk_v1 import format_period
from validation.visual28_statsnz_cpi_v1 import quarter_add
UA="RBNZ-Automated-Agent/FXQuantResearch/DataCollector"
INDEX="https://www.rbnz.govt.nz/statistics/series/data-file-index-page"
HOSTS={"rbnz.govt.nz","www.rbnz.govt.nz"}
# index: filename, code, canonical label, canonical unit, frequency, overlap floor, rounding, official group, official series, official unit
S={
29:("hb1-daily.xlsx","EXRT.DS41.NZB17","NZD · cambio effettivo nominale TWI","Index","daily",1982,None,"TWI","17 currency basket","Index"),
14:("hb2-daily-close.xlsx","INM.DG110.NZZCF","Rendimento 10Y","Percent","daily",1984,None,"Secondary market government bond closing yields","10 year","%pa"),
15:("hb2-daily-close.xlsx","INM.DG102.NZZCF","Rendimento 2Y","Percent","daily",1719,None,"Secondary market government bond closing yields","2 year","%pa"),
16:("hb2-daily-close.xlsx","INM.DG105.NZZCF","Rendimento 5Y","Percent","daily",1984,None,"Secondary market government bond closing yields","5 year","%pa"),
24:("hb3.xlsx","INR.MBI06.F","Tasso mutuo variabile nuovi clienti","Percent per annum","monthly",90,None,"Housing lending","B1. Floating first mortgage new customer housing rate","%pa"),
18:("hc5.xlsx","CRDS.MALP3.ay","Credito alle imprese · crescita annua","Percent","monthly",94,None,"Annual growth rate","F4. Business","%"),
22:("hc5.xlsx","CRDS.MALP1.ay","Credito residenziale · crescita annua","Percent YoY","monthly",94,None,"Annual growth rate","F1. Housing","%"),
23:("hc5.xlsx","CRDS.MALP2.ay","Credito al consumo · crescita annua","Percent YoY","monthly",94,None,"Annual growth rate","F2. Personal consumer","%"),
20:("hc50.xlsx","MCA.MDB.BM","Broad money","NZD millions","monthly",94,None,"Broad money","Broad money (A+B)","NZDm"),
21:("hc50.xlsx","MCA.MDB.M1","M1 · moneta stretta","NZD millions","monthly",94,None,"Broad money","A. Narrow money (M1)","NZDm"),
26:("hc60.xlsx","CCS.Q1_AV","C60 · domanda mutui","Index points","semiannual",17,1,"Loan demand - observed change over the past 6 months","A1. Residential mortgage loans","Index"),
27:("hc60.xlsx","CCS.Q15_AV","C60 · disponibilità mutui","Index points","semiannual",17,1,"Credit availability - observed change over the past 6 months","C1. Residential mortgage loans","Index"),
28:("hc60.xlsx","CCS.Q67_AV","C60 · domanda credito PMI","Index points","semiannual",17,1,"Loan demand - observed change over the past 6 months","A4. SME business loans","Index"),
30:("hm14.xlsx","SOE.Q.E215.na","M14 · aspettative inflazione a 2 anni","Percent YoY","quarterly",32,None,"Annual CPI growth","B2. 2 years out","%"),
51:("hm14.xlsx","SOE.Q.E210.na","M14 · aspettative inflazione a 1 anno","Percent YoY","quarterly",32,None,"Annual CPI growth","B1. 1 year out","%"),
}
for i,stat,horizon,label,suffix in [(4,"CPI inflation","10 years","CPI 10Y","CPI_10Y"),(5,"CPI inflation","1 year","CPI 1Y","CPI_1Y"),(6,"CPI inflation","2 years","CPI 2Y","CPI_2Y"),(7,"CPI inflation","5 years","CPI 5Y","CPI_5Y"),(10,"Unemployment","1 year","disoccupazione 1Y","Unemp_1Y"),(11,"Unemployment","2 years","disoccupazione 2Y","Unemp_2Y"),(12,"Wage inflation","1 year","salari 1Y","Wage_1Y"),(13,"Wage inflation","2 years","salari 2Y","Wage_2Y")]:
    S[i]=("hm15.xlsx","NZ_RBNZ_M15_BUSINESS_EXPECTATIONS_recent_"+suffix,"RBNZ survey — "+label,"%","quarterly",10,None,stat,horizon,"weighted_mean")
S[3]=("hm1.xlsx","CPI.Q.ZC43.iay","Core inflation SFM","percent y/y","quarterly",43,None,"Sectoral factor model","(y/y%)","%")
S[19]=("hc30.xlsx","LVRNC.MAB4.AAA","Nuovi mutui residenziali · impegni","NZD millions · non destagionalizzati","monthly",94,None,"Total new commitments","A. Total new commitments","NZDm")
S[25]=("hb3.xlsx","INR.MBI06.D3","Tasso nuovi scoperti PMI","Percent per annum","monthly",90,None,"Business lending","A1. SME new overdraft rate","%pa")
# Exact reviewed prior and revised values, not a blanket tolerance. Preserve original vintage.
B3_REVIEWED={d:(Decimal(a),Decimal(b)) for d,a,b in [["2020-11","8.34","8.25"],["2020-12","8.37","8.27"],["2021-01","8.27","8.18"],["2021-02","8.31","8.21"],["2021-03","8.3","8.2"],["2021-04","8.28","8.19"],["2021-05","8.34","8.25"],["2021-06","8.37","8.27"],["2021-07","8.45","8.34"],["2021-08","8.41","8.31"],["2021-09","8.41","8.31"],["2021-10","8.55","8.45"],["2021-11","8.61","8.52"],["2021-12","8.68","8.6"],["2022-01","8.73","8.65"],["2022-02","8.76","8.67"],["2022-03","9.0","8.9"],["2022-04","9.17","9.07"],["2022-05","9.44","9.34"],["2022-06","9.84","9.74"],["2022-07","9.95","9.83"],["2022-08","10.19","10.08"],["2022-09","10.6","10.5"],["2022-10","10.93","10.84"],["2022-11","10.98","10.88"],["2022-12","11.47","11.38"],["2023-01","11.54","11.44"],["2023-02","11.62","11.55"],["2023-03","11.93","11.85"],["2023-04","12.16","12.07"],["2023-05","12.35","12.26"],["2023-06","12.62","12.54"],["2023-07","12.66","12.58"],["2023-08","12.66","12.59"],["2023-09","12.68","12.61"],["2023-10","12.63","12.57"],["2023-11","12.63","12.56"],["2023-12","12.65","12.59"],["2024-01","12.58","12.52"],["2024-02","12.65","12.58"],["2024-03","12.66","12.59"],["2024-04","12.64","12.57"],["2024-05","12.59","12.53"]]}
SHARED={14:"rates",15:"rates",20:"liq"}
def sha(b):return hashlib.sha256(b).hexdigest()
def jsonsha(p):return sha(json.dumps(p,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode())
def official(url,name=None):
    p=urllib.parse.urlsplit(url)
    return p.scheme=="https" and p.netloc in HOSTS and not p.query and not p.fragment and (name is None or p.path.startswith("/-/media/project/sites/rbnz/files/statistics/series/") and p.path.rsplit("/",1)[-1].lower()==name)
class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        need(official(newurl),"redirect outside publisher")
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def fetch(url,limit):
    need(official(url),"publisher URL")
    req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"*/*"})
    with urllib.request.build_opener(Redirect()).open(req,timeout=40) as f:
        need(f.status==200 and official(f.url),"publisher response")
        b=f.read(limit+1)
    need(0<len(b)<=limit,"download bound")
    return b
def norm(d,f):
    if isinstance(d,(date,datetime)):d=d.isoformat()[:10]
    d=str(d)
    if f=="quarterly" and re.fullmatch(r"\d{4}-Q[1-4]",d):return d
    need(re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])(?:-\d{2})?",d),"date format")
    if f=="daily":return date.fromisoformat(d).isoformat()
    if f=="quarterly":return d[:4]+"-Q"+str((int(d[5:7])-1)//3+1)
    return d[:7]
def upper(cutoff,f):
    return norm(cutoff.isoformat(),f)
def hist(row,f,canonical=True):
    ds=[norm(d,f) for d in row["dates"]]
    need(ds and ds==sorted(set(ds)) and len(ds)==len(row["values"])==(row["observation_count"] if canonical else row.get("observation_count",len(ds))),"archive inventory")
    need(row["last_date"]==row["dates"][-1] and row["last_value"]==row["values"][-1],"archive summary")
    out=dict(zip(ds,[Decimal(str(v)) for v in row["values"]]))
    need(all(v.is_finite() for v in out.values()),"finite history")
    return out
def payload(i,url,blob,cutoff,published,rows,metadata,index_hash):
    p={"status":"ACQUIRED","i":i,"url":url,"source_sha256":sha(blob),"source_bytes":len(blob),"index_sha256":index_hash,"cutoff":cutoff.isoformat(),"published":published,"metadata":metadata,"rows":rows}
    p["extraction_sha256"]=jsonsha(p);parse(i,p);return p
def parse(i,p):
    name,code,label,unit,f,n,digits,g,t,u=S[i]
    need(p["i"]==i and official(p["url"],name) and p["metadata"]==[g,t,u,code],"provider identity")
    need(0<p["source_bytes"]<=20_000_000 and all(re.fullmatch(r"[a-f0-9]{64}",p[k]) for k in ("source_sha256","index_sha256","extraction_sha256")),"source receipt")
    need(jsonsha({k:v for k,v in p.items() if k!="extraction_sha256"})==p["extraction_sha256"],"extraction digest")
    cutoff=date.fromisoformat(p["cutoff"])
    if name!="hm15.xlsx":need(date.fromisoformat(p["published"])<=cutoff,"publication future")
    else:need(p["published"] is None,"M15 publication date not supplied")
    need(0<len(p["rows"])<=20000,"row count")
    result={}
    for d,v in p["rows"]:
        d=norm(d,f);v=Decimal(v)
        need(v.is_finite() and d<=upper(cutoff,f) and d not in result,"source observation")
        if digits is not None:v=v.quantize(Decimal(1).scaleb(-digits),rounding=ROUND_HALF_UP)
        result[d]=v
    return result
def acquire(cutoff):
    from openpyxl import load_workbook
    out={};groups=defaultdict(list)
    for i,s in S.items():groups[s[0]].append(i)
    try:
        index=fetch(INDEX,2_000_000);index_hash=sha(index)
        body=html.unescape(index.decode("utf-8-sig")).replace("\\/","/")
        urls=sorted(set(re.findall(r'https://(?:www\.)?rbnz\.govt\.nz/-/media/project/sites/rbnz/files/statistics/series/[^"\'<>\s]+\.xlsx',body,re.I)))
    except Exception as ex:return {str(i):{"status":"SOURCE_UNAVAILABLE","reason":str(ex)[:250]} for i in S}
    stopped=False
    for name,indices in groups.items():
        try:
            need(not stopped,"publisher denied access; no retries")
            matches=[x for x in urls if official(x,name)]
            need(len(matches)==1,"exact source link")
            url=matches[0];time.sleep(2);blob=fetch(url,20_000_000)
            wb=load_workbook(io.BytesIO(blob),read_only=True,data_only=True)
            try:
                if name=="hm15.xlsx":
                    ws=wb.active;it=ws.iter_rows(values_only=True);heads=next(it);rows={i:[] for i in indices}
                    need({"time_period","statistic","horizon","business_size","industry","weighted_mean","suppression_required"}<=set(heads),"M15 schema")
                    for rr in it:
                        x=dict(zip(heads,rr))
                        if x.get("business_size")!="All" or x.get("industry")!="All":continue
                        for i in indices:
                            s=S[i]
                            if x.get("statistic")!=s[7] or x.get("horizon")!=s[8]:continue
                            if x.get("suppression_required") not in (0,"0",False) or type(x.get("weighted_mean")) not in (int,float):continue
                            rows[i].append([norm(x["time_period"],"quarterly"),str(x["weighted_mean"])])
                    for i in indices:
                        s=S[i];out[str(i)]=payload(i,url,blob,cutoff,None,rows[i],[s[7],s[8],s[9],s[1]],index_hash)
                else:
                    pub=None
                    for rr in wb["Table Description"].iter_rows(min_row=1,max_row=10,max_col=2,values_only=True):
                        if rr[0]=="Published Date":pub=str(rr[1])[:10]
                    ws=wb["Data"];ws.reset_dimensions();it=ws.iter_rows(values_only=True);head=[next(it) for _ in range(5)]
                    need(head[4][0]=="Series Id" and head[3][0]=="Unit","workbook header")
                    cols={}
                    for i in indices:
                        s=S[i];need(head[4].count(s[1])==1,"unique series code")
                        j=head[4].index(s[1]);need([str(head[k][j]).strip() for k in (0,1,3)]==list(s[7:10]),"series definition")
                        cols[i]=j
                    rows={i:[] for i in indices}
                    for rr in it:
                        if not rr or not isinstance(rr[0],(date,datetime)):continue
                        for i,j in cols.items():
                            if len(rr)<=j or type(rr[j]) not in (float,int):continue
                            d=norm(rr[0],S[i][4]);rows[i].append([d,str(rr[j])])
                    for i in indices:
                        s=S[i];out[str(i)]=payload(i,url,blob,cutoff,pub,rows[i],[s[7],s[8],s[9],s[1]],index_hash)
            finally:wb.close()
        except Exception as ex:
            if isinstance(ex,urllib.error.HTTPError) and ex.code in (401,403,429):stopped=True
            for i in indices:out.setdefault(str(i),{"status":"SOURCE_UNAVAILABLE","reason":str(ex)[:250]})
    return out
def shift(d,f):
    if f=="quarterly":return quarter_add(d,1)
    k=int(d[:4])*12+int(d[5:7])-1+(6 if f=="semiannual" else 1)
    return f"{k//12:04d}-{k%12+1:02d}"
def append(row,i,values,p,canonical=True):
    s=S[i];f=s[4]
    if canonical:
        need(row["label"]==s[2] and row["unit"]==s[3] and row["frequency"]==f,"canonical definition")
        if s[0]=="hm15.xlsx":need(row.get("engine_series_id")==s[1],"M15 canonical identity")
        elif i in (24,25):need(row.get("source_series_id") in (None,s[1]),"B3 identity")
        elif i==3:need(row.get("engine_series_id")=="NZ_CORE_INFLATION_SFM_Q_history_value" and row.get("source_series_id") in (None,s[1]),"SFM canonical identity")
        else:need(row.get("source_series_id")==s[1],"canonical source identity")
    a=hist(row,f,canonical);need(not canonical or len(a)>=s[5],"overlap floor")
    need(all(d in values and (values[d]==v or (i==25 and B3_REVIEWED.get(d)==(v,values[d]))) for d,v in a.items()),"historical revision or missing overlap")
    if i==25 and canonical:
        need(all(d in a and a[d]==old and values.get(d)==revised for d,(old,revised) in B3_REVIEWED.items()),"reviewed B3 revision set changed")
    # Any historical source-only dates are retained as gaps, never inserted into old vintages.
    tail=sorted((d,v) for d,v in values.items() if d>max(a))
    if f!="daily":
        prev=max(a)
        for d,v in tail:
            need(d==shift(prev,f),"missing intervening period")
            prev=d
    out=copy.deepcopy(row)
    for d,v in tail:
        new=d if f=="daily" else format_period(d,"Q" if f=="quarterly" else "M",row["last_date"])
        out["dates"].append(new);out["values"].append(float(v))
    out.update(last_date=out["dates"][-1],last_value=out["values"][-1])
    if canonical or "observation_count" in row:out["observation_count"]=len(out["dates"])
    need(hist(out,f,canonical)==a|dict(tail),"append roundtrip")
    if tail and canonical:
        out["staging_update_receipt"]={"status":"RBNZ_GUARDED_APPEND","source_url":p["url"],"source_sha256":p["source_sha256"],"source_extraction_sha256":p["extraction_sha256"],"source_series_id":s[1],"source_published":p["published"],"source_cutoff":p["cutoff"],"overlap":len(a),"added":len(tail),"first_release_PIT_certified":False,"workbook_bytes_in_receipt":False}
    if i==25 and tail and canonical:
        out["staging_update_receipt"]["history_policy"]="Mixed vintage: preserve 43 original values; accept only exact reviewed RBNZ revisions in overlap"
        out["staging_update_receipt"]["reviewed_revision_pairs"]=[[d,str(v),str(w)] for d,(v,w) in sorted(B3_REVIEWED.items())]
        out["history_note"]=row.get("history_note","")+" | RBNZ B3: 43 revised historical values retained in audit metadata; original archive preserved, new periods from official current workbook. Mixed vintage; not PIT."
    return out,len(tail),len(a)
def promote(data,current,receipt,linked,regs):
    from validation.visual28_continuity_v1 import same
    rows=[];reports=[];payloads=receipt.get("rbnz_batch_v1") or {}
    for i,s in S.items():
        p=payloads.get(str(i),{})
        if p.get("status")!="ACQUIRED":
            reports.append({"site_index":i,"status":p.get("status","NO_EVIDENCE"),"reason":p.get("reason"),"added":0});continue
        try:
            old=current["macro"]["NZD"][i];need(data["macro"]["NZD"][i]==old,"competing candidate")
            values=parse(i,p);new,n,overlap=append(old,i,values,p)
            ref=None;view=None
            if i in SHARED:
                need(("NZD",i) in linked,"expected shared dependency")
                refs=[r for r in regs if r["c"]=="NZD" and r["label"]==old["label"] and same(old,r["macro_identity"])]
                need(len(refs)==1 and refs[0]["section"]==SHARED[i],"shared registry identity")
                ref=refs[0];sec,k=ref["section"],ref["k"]
                v=current[sec]["NZD"][k];need(data[sec]["NZD"][k]==v and same(v,ref["view_identity"]),"view identity")
                view,nv,_=append(v,i,values,p,canonical=False)
                need(nv==n and hist(view,s[4],False).keys()&hist(new,s[4]).keys() and view["last_value"]==new["last_value"] and norm(view["last_date"],s[4])==norm(new["last_date"],s[4]),"atomic shared tail")
            else:need(("NZD",i) not in linked,"unreviewed shared dependency")
            if n:
                data["macro"]["NZD"][i]=new
                if ref:data[ref["section"]]["NZD"][ref["k"]]=view
                rows.append({"currency":"NZD","site_index":i,"label":s[2],"state":"APPENDED","reason":"RBNZ_GUARDED_APPEND","added":n})
            reports.append({"site_index":i,"code":s[1],"status":"APPEND_VERIFIED" if n else "VERIFIED_NO_NEW_PERIOD","added":n,"overlap":overlap,"shared":bool(ref),"last_date":new["last_date"],"last_value":new["last_value"],"first_release_PIT_certified":False})
        except Exception as ex:reports.append({"site_index":i,"status":"BLOCKED_REVIEW","reason":str(ex)[:250],"added":0})
    # Frozen pre-roll snapshots: compare with official B2 observations, never append.
    for i,active,tenor in ((33,15,"2Y"),(34,14,"10Y")):
        try:
            old=current["macro"]["NZD"][i]
            need(data["macro"]["NZD"][i]==old and ("NZD",i) not in linked,"archive independent")
            need(old["label"]==f"Rendimento {tenor} · benchmark precedente (archivio)" and old["context_only"] is True and old["frequency"]=="daily" and old["engine_series_id"]=="NZD_RATES_2016_2026_RBNZ_B2_"+tenor,"archive identity")
            need(old["engine_reconciliation"]["policy"]=="archive_only; never splice current benchmark; automatic sync blocked","archive policy")
            a=hist(old,"daily")
            need(len(a)==38 and min(a)=="2026-07-29" and max(a)=="2026-09-28","frozen archive inventory")
            p=payloads[str(active)];need(p["status"]=="ACQUIRED","B2 source unavailable")
            v=parse(active,p);need(all(v.get(k)==q for k,q in a.items()),"full exact B2 archive overlap")
            reports.append({"site_index":i,"status":"VERIFIED_CLOSED_ARCHIVE","added":0,"overlap":len(a),"last_date":max(a),"live_update":False,"code":S[active][1]})
        except Exception as ex:reports.append({"site_index":i,"status":"BLOCKED_REVIEW","reason":str(ex)[:250],"added":0})
    return rows,{"status":"SOURCE_REPLAY","verified":sum(r["status"] in ("APPEND_VERIFIED","VERIFIED_NO_NEW_PERIOD","VERIFIED_CLOSED_ARCHIVE") for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    receipt=json.loads(a.receipt.read_text());r=acquire(date.today());receipt["rbnz_batch_v1"]=r
    a.receipt.write_text(json.dumps(receipt,sort_keys=True,indent=2))
    print("RBNZ_BATCH_ACQUISITION",json.dumps({i:{k:v for k,v in x.items() if k!="rows"} for i,x in r.items()}))
if __name__=="__main__":main()
