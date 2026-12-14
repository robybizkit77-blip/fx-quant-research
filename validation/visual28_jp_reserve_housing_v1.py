"""Official Japanese reserve balances and housing histories with guarded exact overlap."""
import base64,copy,io,re,unicodedata
from datetime import date,datetime
from decimal import Decimal,ROUND_HALF_UP
from html.parser import HTMLParser
from urllib.parse import urljoin,urlparse
from validation.visual28_continuity_v1 import need,sha,same
from validation.visual28_boc_boj_exact_residual_v1 import hist
from validation.visual28_eurostat_direct_bulk_v1 import ending,format_period
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_boj_linked_m3_reviewed_v1 import revised,preserve
SPECS={11:"BoJ — reserve balances",24:"Nuovi cantieri residenziali",25:"Vendite abitazioni esistenti · volume"}
URLS={11:"https://www.boj.or.jp/en/statistics/boj/other/mb/mblong.xlsx",24:"https://www.mlit.go.jp/sogoseisaku/jouhouka/content/jyuu4_ken3.xls"}
CAT="https://www.mlit.go.jp/totikensangyo/totikensangyo_tk5_000210.html"
STATUS="JP_RESERVE_HOUSING_EXACT_VERIFIED"
class Catalog(HTMLParser):
    def __init__(self):super().__init__();self.urls=set()
    def handle_starttag(self,tag,attrs):
        if tag!="a":return
        href=dict(attrs).get("href","");u=urljoin(CAT,href);p=urlparse(u)
        if p.scheme=="https" and p.netloc=="www.mlit.go.jp" and re.fullmatch(r"/totikensangyo/content/\d+\.xlsx",p.path) and not p.query:self.urls.add(u)
def pack(u):
    b,h=get(u);need(sha(b)==h and 0<len(b)<=20000000,"source digest")
    return {"url":u,"sha":h,"b64":base64.b64encode(b).decode()}
def unpack(r):
    b=base64.b64decode(r["b64"],validate=True);need(sha(b)==r["sha"] and 0<len(b)<=20000000,"receipt digest");return b
def catalog(r):
    need(r["url"]==CAT,"official catalogue")
    b=unpack(r);p=Catalog();p.feed(b.decode("utf-8",errors="strict"));need(len(p.urls)==1,"unique latest workbook link");return next(iter(p.urls))
def acquire(cutoff):
    out={"cutoff":cutoff.isoformat(),"rows":{}}
    for i in SPECS:
        try:
            if i==25:
                p=pack(CAT);r=pack(catalog(p));r["catalogue"]=p
            else:r=pack(URLS[i])
            out["rows"][str(i)]=r
        except Exception as e:out["rows"][str(i)]={"error":str(e)[:250]}
    return out
def parse(i,r):
    need(r["url"]==(catalog(r["catalogue"]) if i==25 else URLS[i]),"official route")
    b=unpack(r);z={}
    def add(k,v):
        need(k not in z and v.is_finite(),"unique finite period");z[k]=v
    if i==24:
        import xlrd
        s=xlrd.open_workbook(file_contents=b).sheet_by_name("jyuu4")
        need("着工新設住宅戸数" in s.cell_value(2,1),"housing starts definition")
        rows=[(k,v) for k,v in ((s.cell_value(j,0),s.cell_value(j,1)) for j in range(s.nrows)) if isinstance(k,str) and isinstance(v,(int,float))]
        anchor=[j for j,(k,v) in enumerate(rows) if re.fullmatch(r"\s*31年\s*4月\s*",unicodedata.normalize("NFKC",k))]
        need(len(anchor)==1,"unique Heisei transition")
        for j,(k,v) in enumerate(rows):
            if j<anchor[0]-3:continue
            m=re.fullmatch(r"\s*(元|\d+)年\s*(\d+)月\s*",unicodedata.normalize("NFKC",k))
            if not m:continue
            y,mo=m.groups();mo=int(mo)
            if j<=anchor[0]:need(y=="31" and 1<=mo<=4,"Heisei 31");year=2019
            elif y=="元":need(5<=mo<=12,"Reiwa first year");year=2019
            else:need(2<=int(y)<=30 and 1<=mo<=12,"Reiwa period");year=2018+int(y)
            add(f"{year:04d}-{mo:02d}",(Decimal(str(v))*12/1000).quantize(Decimal("1"),rounding=ROUND_HALF_UP))
    else:
        from openpyxl import load_workbook
        w=load_workbook(io.BytesIO(b),read_only=True,data_only=True)
        if i==11:
            s=w["平残（Average amounts outstanding）"]
            need(s.cell(3,2).value=="Monetary Base (Average Amounts Outstanding)" and s.cell(3,8).value=="Unit: 100 million yen" and s.cell(7,7).value.replace("\n"," ")=="Reserve Balances","reserve definition")
            for r in s.iter_rows(min_row=8,max_col=7,values_only=True):
                if isinstance(r[1],datetime) and isinstance(r[6],(float,int)):add(r[1].strftime("%Y-%m"),Decimal(str(r[6])))
        else:
            s=w["全国"]
            need(s.cell(5,2).value=="Gross" and s.cell(8,2).value=="Number of housing transaction Index (average of 2010=100, seasonal adjusted)","transactions definition")
            for k,v in s.iter_rows(min_row=9,max_col=2,values_only=True):
                if isinstance(k,(int,float)) and re.fullmatch(r"\d{6}",str(int(k))) and isinstance(v,(int,float)):
                    k=str(int(k));need(1<=int(k[4:])<=12,"month");add(k[:4]+"-"+k[4:],Decimal(str(v)).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP))
    need(bool(z),"nonempty source");return z
def promote(d,current,receipt,linked,regs):
    ev=receipt.get("jp_reserve_housing_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for i,label in SPECS.items():
        try:
            s=current["macro"]["JPY"][i];need(s==d["macro"]["JPY"][i] and s["label"]==label and s["frequency"]=="monthly","site identity")
            need((("JPY",i) in linked)==(i==11),"scope")
            if i==11:need(s.get("engine_series_id")=="JP_BOJ_RESERVE_BALANCES_history_value" and s["unit"]=="100 million yen","reserve unit")
            else:need(s.get("source_series_id")==({24:"MLIT housing starts total SAAR",25:"MLIT existing housing transactions total SA"}[i]),"source definition")
            a=hist(s,"M");r=ev["rows"][str(i)];v={k:q for k,q in parse(i,r).items() if k>=min(a) and ending(k,"M")<=cutoff}
            need({k:q for k,q in v.items() if k<=max(a)}==a,"complete exact overlap; revised release requires review")
            tail=sorted(k for k in v if k>max(a));ordinal=lambda k:int(k[:4])*12+int(k[-2:])
            need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"month continuity")
            old=ref=None
            if i==11:
                refs=[r for r in regs if r["c"]=="JPY" and r["label"]==label and same(s,r["macro_identity"])]
                need(len(refs)==1 and refs[0]["section"]=="liq","reserve registry")
                ref=refs[0];old=current["liq"]["JPY"][ref["k"]]
                need(same(old,ref["view_identity"]) and d["liq"]["JPY"][ref["k"]]==old,"view identity")
                h=hist(old,"M");need(max(h)==max(a) and h=={k:q for k,q in a.items() if min(h)<=k<=max(h)},"view overlap")
            if tail:
                out=revised(s,v,tail)
                rec={"status":STATUS,"source_url":r["url"],"source_sha256":r["sha"],"as_of":ev["cutoff"],"first_release_PIT_certified":False,"added":len(tail),"prior_staging_update_receipt":s.get("staging_update_receipt")}
                if old is not None:d["liq"]["JPY"][ref["k"]]=revised(old,v,tail)
                out["staging_update_receipt"]=rec;d["macro"]["JPY"][i]=out
                rows.append({"currency":"JPY","site_index":i,"label":label,"state":"APPENDED","reason":STATUS,"added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(v)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
