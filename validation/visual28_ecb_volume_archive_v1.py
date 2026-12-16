"""ECB published composite mortgage new business volumes.
Reviewed publisher table editions; preserve the previous mixed-vintage history.
Future text tables are automatic; new image-only editions fail closed until reviewed."""
import base64,copy,html,re,json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,date
from decimal import Decimal
from urllib.parse import urljoin
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,period,format_period
INDEX="https://www.ecb.europa.eu/press/stats/mfi/html/index.en.html"
JUL="https://www.ecb.europa.eu/press/stats/mfi/html/ecb.mir260902~d54675e442.en.html"
PINS=json.loads('{"2025-08":["https://www.ecb.europa.eu/press/stats/mfi/html/mir2510/ecb.mir2510.en_img3.png?79be83c1b2b0745c4230bf0ca4deb241","091e48d58b3897161c33e60116c1d48257f75ad70182977808d7d1fd6c9b200a",{"2025-08":"64.78"}],"2025-12":["https://www.ecb.europa.eu/press/stats/mfi/html/mir2602/ecb.mir2602.en_img3.png?03f6c67c57bb5c4c0bf238ba945158f7","e1cf2c72cec5c060702e48c06f6422944810631a17754735921724045713f373",{"2025-11":"67.52","2025-12":"68.74"}],"2026-02":["https://www.ecb.europa.eu/press/stats/mfi/html/mir2604/ecb.mir2604.en_img3.png?7d8aa98b1b1ca946e774d98b2e7d3a50","70f4d41cf65bf2c46263177f4bc3ee01495a049f201e19bcf5e820d09220fc20",{"2026-01":"69.56","2026-02":"70.38"}],"2026-03":["https://www.ecb.europa.eu/press/stats/mfi/html/mir2605/ecb.mir2605.en_img3.png?1dae2b325ddc39a481e1b28f578032db","5ff91fb4b9636d5464e6720a9a680c6cda9976cab23fc8598e420d588732b35f",{"2026-03":"71.69"}],"2026-04":["https://www.ecb.europa.eu/press/stats/mfi/html/mir2606/ecb.mir2606.en_img3.png?d6976fdafdb3963a72f8993dadac7d34","69cf0b0548f12a54cf498c984d8a12bde2808bbf5140c663114037205a37f5aa",{"2026-04":"72.57"}],"2026-06":["https://www.ecb.europa.eu/press/stats/mfi/html/mir260731/ecb.mir260731.en_img3.png?4f6fd12ebadfa3e92649cfb9f6e11421","6933c022344b04ea8ef8ed29fc3e2804a961f450fae9e7f4f8febe028a187dc8",{"2026-05":"73.17","2026-06":"74.12"}],"2026-09":["https://www.ecb.europa.eu/press/stats/mfi/html/mir2611/ecb.mir2611.en_img3.png?6044ef8356dce0c36516ce496e12d290","0f59e86886bfc2dd69305187dcb5e177192e37d690c76b90b30bb78c67d4703a",{"2025-09":"65.75","2026-08":"75.25","2026-09":"75.89"}],"2026-10":["https://www.ecb.europa.eu/press/stats/mfi/html/mir2612/ecb.mir2612.en_img3.png?61dc4a64e170844ab0e0e23234f6e0f8","0f0fb98563c54effb951637896e4df37f1978dab84cbf54e3f321d740bf3f619",{"2025-10":"66.67","2026-09":"75.90","2026-10":"76.29"}]}')
OLD=json.loads('{"2025-07":"64.22","2025-08":"64.78","2025-09":"65.75","2025-10":"66.66","2025-11":"67.51","2025-12":"68.74","2026-01":"69.56","2026-02":"70.38","2026-03":"71.69","2026-04":"72.57","2026-05":"73.17","2026-06":"74.12","2026-07":"74.75","2026-08":"75.25","2026-09":"75.89"}')
STATUS="ECB_MORTGAGE_VOLUME_RELEASE_ARCHIVE_VERIFIED"
def pack(u):
    b,h=get(u);need(0<len(b)<=8_000_000 and sha(b)==h,"source bytes")
    return {"url":u,"sha":h,"b64":base64.b64encode(b).decode()}
def unpack(r,u):
    b=base64.b64decode(r["b64"],validate=True);need(r["url"]==u and 0<len(b)<=8_000_000 and sha(b)==r["sha"],"source digest")
    return b
def pages(raw):
    out={}
    for u,p in re.findall(r'<a href="([^"]+)"[^>]*>Euro area bank interest rate statistics: ([A-Za-z]+ \d{4})</a>',raw.decode()):
        u=urljoin(INDEX,u)
        if not (u.startswith("https://www.ecb.europa.eu/press/stats/mfi/html/ecb.mir") and u.endswith(".en.html")):continue
        k=datetime.strptime(p,"%B %Y").strftime("%Y-%m")
        need(k not in out or out[k]==u,"duplicate edition");out[k]=u
    need(out,"release index");return out
def table(raw,k):
    t=raw.decode()
    segments=re.findall(r'<h4[^>]*>\s*Table 2\s*</h4>(.*?)(?=<h4|$)',t,re.S|re.I)
    seg=[x for x in segments if "Bank interest rates for households" in x and "New business volumes" in x]
    need(len(seg)==1,"one household table")
    rows=re.findall(r"<tr\b[^>]*>(.*?)</tr>",seg[0],re.S|re.I)
    def clean(s):return " ".join(html.unescape(re.sub(r"<[^>]*>"," ",s)).split())
    hits=[]
    for row in rows:
        cells=[clean(c) for c in re.findall(r"<td\b[^>]*>(.*?)</td>",row,re.S|re.I)]
        if cells and cells[0]=="Composite cost-of-borrowing indicator for house purchase":hits.append(cells)
    need(len(hits)==1 and len(hits[0])==8,"exact published row")
    vals=hits[0][-3:];need(all(re.fullmatch(r"\d+\.\d{2}",v) for v in vals),"volume decimals")
    dt=datetime.strptime(k,"%Y-%m");prev=f"{dt.year-(dt.month==1):04d}-{12 if dt.month==1 else dt.month-1:02d}"
    return dict(zip([k,prev,f"{dt.year-1:04d}-{dt.month:02d}"],map(Decimal,vals)))
def pinned(k,r):
    u,h,v=PINS[k];unpack(r,u);need(r["sha"]==h,"reviewed image edition")
    return {p:Decimal(q) for p,q in v.items()}
def acquire(data,cutoff):
    try:
        index=pack(INDEX);catalog=pages(unpack(index,INDEX));k=max(catalog);need(k<cutoff.strftime("%Y-%m"),"completed period")
        first=(data["macro"]["EUR"][34].get("staging_update_receipt") or {}).get("status")!=STATUS
        keys=list(PINS) if first else ([k] if k in PINS else [])
        with ThreadPoolExecutor(max_workers=4) as pool:archive=dict(zip(keys,pool.map(lambda x:pack(PINS[x][0]),keys)))
        return {"cutoff":cutoff.isoformat(),"index":index,"latest":k,"release":pack(catalog[k]),"archive":archive,"july":pack(JUL) if first else None}
    except Exception as e:return {"error":str(e)[:250]}
def promote(d,current,ev,linked):
    i=34
    try:
        s=current["macro"]["EUR"][i];need(d["macro"]["EUR"][i]==s and ("EUR",i) not in linked and not s.get("engine_series_id"),"independent identity")
        need(s["label"]=="Nuovi contratti mutui · volume" and s["unit"]=="EUR billions" and s["frequency"]=="monthly","series definition")
        a=history(s,"M");old={k:Decimal(v) for k,v in OLD.items()};prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
        catalog=pages(unpack(ev["index"],INDEX));k=ev["latest"];need(k==max(catalog) and k<ev["cutoff"][:7],"latest eligible edition")
        raw=unpack(ev["release"],catalog[k])
        if k in PINS:
            need(PINS[k][0].split("?")[0].split("/")[-1] in raw.decode(),"published image identity")
            latest=pinned(k,ev["archive"][k])
        else:latest=table(raw,k)
        if first:
            need(a==old and k=="2026-10" and set(ev["archive"])==set(PINS),"reviewed baseline")
            need(catalog.get("2026-07")==JUL,"July source identity")
            z=table(unpack(ev["july"],JUL),"2026-07")
            need(z=={"2026-07":Decimal("74.75"),"2026-06":Decimal("74.12"),"2025-07":Decimal("64.22")},"July published values")
            for month in sorted(PINS):z.update(pinned(month,ev["archive"][month]))
            need(set(z)==set(a)|{"2026-10"},"complete historical coverage")
            delta={t:z[t] for t in a if a[t]!=z[t]}
            need(delta=={"2025-10":Decimal("66.67"),"2025-11":Decimal("67.52"),"2026-09":Decimal("75.90")},"reviewed revision set")
        else:
            need(history(prior["previous_site_history"],"M")==old,"immutable archive")
            delta={t:latest[t] for t in a.keys()&latest.keys() if a[t]!=latest[t]}
            need(not delta,"new published historical revision needs review");z=a|latest
        tail=sorted(set(z)-set(a));ordm=lambda t:int(t[:4])*12+int(t[-2:])
        need(k>=max(a) and all(ordm(y)==ordm(x)+1 for x,y in zip([max(a)]+tail,tail)),"continuous periods")
        rows=[]
        if first or tail:
            out=copy.deepcopy(s);out["dates"] += [format_period(t,"M",s["last_date"]) for t in tail]
            out["values"]=[float(z[period(t,"M")]) for t in out["dates"]]
            out.update(last_value=out["values"][-1],last_date=out["dates"][-1],observation_count=len(out["dates"]))
            need(history(out,"M")==z,"roundtrip")
            rec=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":49791179647,"first_release_PIT_certified":False,"definition":"ECB Table 2 household composite mortgage new business volume, EUR billions, published release vintages","previous_site_history":{t:copy.deepcopy(s[t]) for t in ("dates","values","last_value","last_date","observation_count")},"prior_receipt":s.get("staging_update_receipt")}
            rec.setdefault("events",[]).append({"as_of":ev["cutoff"],"release":catalog[k],"source_sha256":ev["release"]["sha"],"archive":[{"url":r["url"],"sha":r["sha"]} for r in ev["archive"].values()],"july_sha256":ev["july"]["sha"] if first else None,"added":tail,"revised":{t:[str(a[t]),str(q)] for t,q in delta.items()}})
            out["staging_update_receipt"]=rec;d["macro"]["EUR"][i]=out
            rows.append({"currency":"EUR","site_index":i,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
        return rows,{"verified":1,"added":len(tail),"revised":len(delta),"rows":[{"i":i,"status":"VERIFIED","overlap":len(a),"latest":k}]}
    except Exception as e:return [],{"verified":0,"added":0,"revised":0,"rows":[{"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250]}]}
