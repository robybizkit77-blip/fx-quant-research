"""Official e-Stat nationwide monthly CPI YoY, full overlap and latest catalog release."""
import base64,copy,csv,io,re,html,urllib.request,urllib.parse
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
SPECS={
3:("000040482953","0001","All items","Subgroup Index; Percentage change over the year (January 1971 - the Recent Month)","CPALTT01JPM659N"),
44:("000040482953","0178","All items, less fresh food and energy","Subgroup Index; Percentage change over the year (January 1971 - the Recent Month)","JP_STAT_CPI_EX_FRESH_FOOD_ENERGY_YOY"),
45:("000040482956","0220","Services","Goods and Service Group Index; Percentage change over the year (January 1971 - the Recent Month)","JP_STAT_CPI_SERVICES_YOY")}
BASE="https://www.e-stat.go.jp"
CATALOG=BASE+"/en/stat-search/files?toukei=00200573&tstat=000001243876&cycle=0&tclass1=000001243880&tclass2=000001243881&tclass3=000001243883&tclass4=000001243886&layout=datalist&page=1&tclass5val=0"
def url(fid):return BASE+"/en/stat-search/file-download?statInfId="+fid+"&fileKind=1"
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"FX Quant Research validation/1.0"}),timeout=45) as f:
        p=urllib.parse.urlparse(f.url);b=f.read(4_000_001)
        need(f.status==200 and p.scheme=="https" and p.hostname=="www.e-stat.go.jp" and 0<len(b)<=4_000_000,"official HTTP evidence")
    return {"url":u,"sha":sha(b),"b64":base64.b64encode(b).decode()}
def unpack(r,u):
    need("error" not in r,"source unavailable: "+str(r.get("error",""))[:180])
    need(r["url"]==u,"publisher URL")
    b=base64.b64decode(r["b64"],validate=True)
    need(0<len(b)<=4_000_000 and sha(b)==r["sha"],"source digest")
    return b
def acquire(cutoff):
    r={"cutoff":cutoff.isoformat(),"rows":{}}
    try:r["catalog"]=get(CATALOG)
    except Exception as e:r["catalog"]={"error":str(e)[:250]}
    files={}
    for i,(fid,*_) in SPECS.items():
        if fid not in files:
            for attempt in range(3):
                try:
                    files[fid]=get(url(fid));break
                except Exception as e:
                    files[fid]={"error":str(e)[:250]}
                    if attempt<2:
                        import time
                        time.sleep(attempt+1)
        r["rows"][str(i)]=files[fid]
    return r
def metadata(catalog,fid,title,cutoff):
    t=unpack(catalog,CATALOG).decode("utf-8")
    cards=re.findall(r'<article\b[^>]*class="stat-dataset_list-item"[^>]*>.*?</article>',t,re.S)
    matches=[c for c in cards if "stat_infid="+fid in c and "statInfId="+fid+"&fileKind=1" in html.unescape(c)]
    need(len(matches)==1,"unique nationwide dataset")
    c=matches[0];plain=" ".join(html.unescape(re.sub(r"<[^>]*>"," ",c)).split())
    need(title in plain,"published YoY title")
    rd=re.search(r"Update date\s*(\d{4}-\d{2}-\d{2})",plain)
    survey=re.search(r"Survey date\s*(\d{4})(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.",plain)
    need(rd is not None and survey is not None,"catalog dates")
    release=date.fromisoformat(rd[1])
    month=f"{survey[1]}-{('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split().index(survey[2])+1):02d}"
    need(ending(month,"M")<=release<=cutoff,"publisher release chronology")
    return month,release.isoformat()
def promote(d,current,receipt,linked):
    ev=receipt.get("jp_cpi_components_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for i,(fid,code,title,cat_title,site_id) in SPECS.items():
        try:
            s=current["macro"]["JPY"][i];need(d["macro"]["JPY"][i]==s and ("JPY",i) not in linked,"independent scope")
            need(s["source_series_id"]==site_id and s["frequency"]=="monthly" and s["unit"]==("Percent YoY" if i==3 else "% YoY"),"site identity")
            last,release=metadata(ev["catalog"],fid,cat_title,cutoff)
            r=ev["rows"][str(i)];b=unpack(r,url(fid))
            rr=list(csv.reader(io.StringIO(b.decode("cp932"))))
            need(rr[2].count(code)==1,"unique group code")
            col=rr[2].index(code);need(rr[1][0]=="Group/Item" and rr[1][col]==title,"exact component identity")
            old=history(s,"M");need(min(old)=="1971-01" and len(old)>=670,"original history scope")
            z={}
            for row in rr[6:]:
                if not row or not re.fullmatch(r"[0-9]{6}",row[0]) or len(row)<=col:continue
                k=row[0][:4]+"-"+row[0][4:];v=row[col].strip()
                if not v:continue
                need(re.fullmatch(r"[+-]?[0-9]+(?:[.][0-9]+)?",v) is not None,"numeric published value")
                need(k not in z and ending(k,"M")<=cutoff,"unique completed month")
                z[k]=Decimal(v)
            need(min(z)==min(old) and max(z)==last,"catalog and CSV edition agreement")
            window={k:v for k,v in z.items() if k<=max(old)}
            need(window==old,"full exact overlap; historical revision requires review")
            tail=sorted(k for k in z if k>max(old));ordinal=lambda k:int(k[:4])*12+int(k[-2:])
            need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(old)]+tail,tail)),"month continuity")
            if tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"] += [float(z[k]) for k in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,"M")==z,"numeric roundtrip")
                out["staging_update_receipt"]={"status":"JP_CPI_COMPONENTS_VERIFIED","source_url":url(fid),"source_sha256":r["sha"],"catalog_sha256":ev["catalog"]["sha"],"release_date":release,"as_of":ev["cutoff"],"first_release_PIT_certified":False,"added":len(tail),"prior_receipt":s.get("staging_update_receipt")}
                d["macro"]["JPY"][i]=out;rows.append({"currency":"JPY","site_index":i,"label":s["label"],"state":"APPENDED","reason":"JP_CPI_COMPONENTS_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(old),"latest":last,"release":release,"source_sha":r["sha"]})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"].startswith("VERIFIED") for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
