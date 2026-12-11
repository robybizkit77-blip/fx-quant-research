import csv,io,json,os,zipfile,re
from pathlib import Path
from datetime import date
from decimal import Decimal
from urllib.parse import urlencode
from validation.visual28_continuity_v1 import read,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history
with zipfile.ZipFile(Path(os.environ["RUNNER_TEMP"])/"visual28-verified-shadow-48659377584.zip") as z:raw=z.read("visual28.html")
assert sha(raw)=="828d8b5467fe42aa01a4e8f0df71d1380b2dc6498f7a6e8040dc20c6aebb11fc"
d=read(raw)
def cmp(a,b):
    common=sorted(set(a)&set(b));diff=[[k,str(a[k]),str(b[k])] for k in common if a[k]!=b[k]]
    return {"overlap":len(common),"missing":sorted(set(a)-set(b)),"different":len(diff),"examples":diff[-10:],"tail":[[k,str(b[k])] for k in sorted(b) if k>max(a)]}
def quarter(k):
    s=str(k)
    if re.fullmatch(r"\d{5}",s):return s[:4]+"-Q"+s[4:]
    if re.fullmatch(r"\d{6}",s) and int(s[4:])<=4:return s[:4]+"-Q"+str(int(s[4:]))
    if re.fullmatch(r"\d{4}-\d{2}(-\d{2})?",s):return s[:4]+"-Q"+str((int(s[5:7])-1)//3+1)
    if re.fullmatch(r"\d{4}-?Q[1-4]",s):return s[:4]+"-Q"+s[-1]
    raise ValueError(s)
for i in [47,48,49]:
    s=d["macro"]["JPY"][i];a=history(s,"Q");code=s["current_vintage_provenance"]["source_series_id"]
    try:
        u="https://www.stat-search.boj.or.jp/api/v1/getDataCode?"+urlencode({"format":"json","lang":"en","db":"CO","startDate":"201301","endDate":str(date.today().year)+f"{(date.today().month-1)//3+1:02d}","code":code})
        raw,h=get(u);j=json.loads(raw);assert str(j["STATUS"])=="200" and len(j["RESULTSET"])==1
        x=j["RESULTSET"][0];v=x["VALUES"];b={quarter(k):Decimal(str(q)) for k,q in zip(v["SURVEY_DATES"],v["VALUES"]) if q not in (None,"","NA","--")}
        print("TANKAN_ROUTE_AUDIT",json.dumps({"i":i,"sha":h,"url":u,"meta":{k:x[k] for k in x if k!="VALUES"},"comparison":cmp(a,b)}),flush=True)
    except Exception as e:print("TANKAN_ROUTE_ERROR",i,str(e)[:250],flush=True)
try:
    raw,h=get("https://www.bankofcanada.ca/valet/lists/groups/json")
    j=json.loads(raw);groups=j.get("groups",{})
    print("BOC_GROUP_DISCOVERY",json.dumps({k:v for k,v in groups.items() if re.search("consumer|expectations",k+" "+str(v),re.I)},ensure_ascii=False)[:20000],flush=True)
except Exception as e:print("BOC_GROUP_ERROR",str(e)[:250],flush=True)
for code in ["CES_C1_SHORT_TERM","CES_C1_MED_TERM","CES_C1_MEDIUM_TERM","CES_C1_MID_TERM","CES_C1_2_YEAR","CES_C1_LONG_TERM"]:
    try:
        raw,h=get("https://www.bankofcanada.ca/valet/observations/"+code+"/json");j=json.loads(raw);m=j["seriesDetail"][code]
        b={quarter(z["d"]):Decimal(z[code]["v"]) for z in j["observations"] if z.get(code,{}).get("v") not in (None,"")}
        print("BOC_CES_ROUTE",json.dumps({"code":code,"sha":h,"meta":m,"comparisons":[{"i":i,**cmp(history(d["macro"]["CAD"][i],"Q"),b)} for i in [46,47,48]]}),flush=True)
    except Exception as e:print("BOC_CES_ERROR",code,str(e)[:250],flush=True)
try:
    raw,h=get("https://data-api.ecb.europa.eu/service/data/CES?format=csvdata&detail=serieskeysonly")
    r=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    candidates=[x for x in r if x["FREQ"]=="M" and x["CES_DENOM"]=="WM" and x["CES_ANSWER"]=="NUM_VAR" and x["CES_CUSTOM"]=="T" and x["REF_AREA"].startswith("Z")]
    from collections import Counter
    print("ECB_CES_DIMENSIONS",json.dumps({"areas":dict(Counter(x["REF_AREA"] for x in candidates)),"breakdowns":dict(Counter(x["CES_BREAKDOWN"] for x in candidates)),"variables":dict(Counter(x["CES_VARIABLE"] for x in candidates))}),flush=True)
    candidates=[x for x in candidates if x["CES_BREAKDOWN"] in ("TOTAL","TOT","ALL","_T","T")]
    print("ECB_CES_KEYS",json.dumps(candidates[:100]),flush=True)
    if candidates:
        keys="+".join(sorted(set(x["CES_VARIABLE"] for x in candidates)))
        for area,breakdown in sorted(set((x["REF_AREA"],x["CES_BREAKDOWN"]) for x in candidates)):
            u=f"https://data-api.ecb.europa.eu/service/data/CES/M.{area}.{breakdown}.T.{keys}.NUM_VAR.WM?format=csvdata&startPeriod=2024-11"
            try:
                raw,h=get(u);rr=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))));group={}
                for x in rr:
                    if x.get("OBS_VALUE"):group.setdefault(x["KEY"],{})[x["TIME_PERIOD"]]=Decimal(x["OBS_VALUE"])
                for key,b in group.items():
                    for i in [47,48,49]:
                        a=history(d["macro"]["EUR"][i],"M");c=cmp(a,b)
                        if c["overlap"]>=len(a)-2 and c["different"]<=3:print("ECB_CES_MATCH",json.dumps({"i":i,"key":key,"sha":h,"comparison":c,"metadata":{k:v for k,v in next(x for x in rr if x["KEY"]==key).items() if k not in ("OBS_VALUE","TIME_PERIOD")}},ensure_ascii=False),flush=True)
            except Exception as e:print("ECB_CES_ROUTE_ERROR",area,breakdown,str(e)[:250],flush=True)
except Exception as e:print("ECB_CES_DISCOVERY_ERROR",str(e)[:250],flush=True)

try:
    raw,h=get("https://www.bankofcanada.ca/valet/lists/series/json");j=json.loads(raw)
    print("BOC_CES_SERIES_DISCOVERY",json.dumps({k:v for k,v in j.get("series",{}).items() if k.startswith("CES_C1")},ensure_ascii=False),flush=True)
except Exception as e:print("BOC_CES_LIST_ERROR",str(e)[:250],flush=True)
