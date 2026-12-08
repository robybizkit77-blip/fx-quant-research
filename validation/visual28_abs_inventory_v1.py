"""ABS workbook connector: reviewed exact identities; append-only private shadow."""
import copy,io,re,json
from collections import Counter,defaultdict
from datetime import datetime,date
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urlparse,urljoin
from openpyxl import load_workbook
from validation.visual28_guarded_append_v1 import need,digest,PAT,snapshot,SHARED_REGISTRY,verify_shared_registry
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period

HOST="www.abs.gov.au"
# Publisher labels observed directly in run 48088518626; canonical units separately pinned.
FREQUENCY={"month":"monthly","quarter":"quarterly"}
# 37 exact overlaps observed in run 48089086914; vacancy admitted only if its
# independently preserved February/May/August/November calendar matches.
APPROVED_IDS=set("A2304402X A130200744T A130200738W A130200588A A130200750L A130200612R A3535187L A3535196R A3535270A A3534885C A2314867K A2295766K A2294887L A590698F A84423041X A84423051C A84423054K A84423042A A84423046K A83801544L A83801545R A124797537K A130268892J A130268886L A130268495C A130268484W A130268891F A83895395V A83895309L A83895333L A84426277X A85255719L A85255725J A85255726K A83728646C A83728647F A83728645A A2325846C".split())
VACANCIES="A590698F"
REVIEWED_UNITS={
 "A84426277X":("000 Hours","Milioni di ore, SA","0.001"),
 "A85255719L":("000","Migliaia, SA","1"),
 "A85255725J":("Percent","%, SA","1"),
 "A85255726K":("Percent","%, SA","1"),
 "A83728646C":("$ Millions","Milioni AUD, NSA","1"),
 "A83728647F":("$\'000","Migliaia AUD, NSA","1"),
 "A83728645A":("000","Migliaia, NSA","1"),
 "A2325846C":("Index Numbers","Indice, NSA","1"),
}

def norm(x):return " ".join(re.sub(r"[;\s]+"," ",str(x or "").strip()).casefold().split())
def one(x):
    if isinstance(x,list):
        need(len(x)==1,"single metadata field");return x[0]
    return x
def archive(u):
    p=urlparse(u)
    need(p.scheme=="https" and p.netloc==HOST and not p.query and not p.fragment,"ABS source URL")
    root,edition,name=p.path.rsplit("/",2)
    need(root.startswith("/statistics/") and re.fullmatch(r"[a-z]{3}(?:-quarter)?-\d{4}",edition) and re.fullmatch(r"[\w().-]+\.xlsx",name),"ABS archive path")
    return root,name
class Links(HTMLParser):
    def __init__(self):super().__init__();self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a" and dict(attrs).get("href"):self.links.append(dict(attrs)["href"])
def fetch(root,name,pages):
    if root not in pages:
        page="https://"+HOST+root+"/latest-release"
        raw,h=get(page);parser=Links();parser.feed(raw.decode("utf-8-sig"))
        pages[root]=(page,h,parser.links)
    page,ph,links=pages[root];matches=set()
    for href in links:
        u=urljoin(page,href)
        try:
            if archive(u)==(root,name):matches.add(u)
        except Exception:continue
    need(len(matches)==1,"ABS latest archive link count "+str(len(matches)))
    src=next(iter(matches));raw,h=get(src)
    return src,h,ph,load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
def inventory(data):
    groups=defaultdict(list);excluded=[];total=0
    for i,s in enumerate(data["macro"]["AUD"]):
        if s.get("engine_series_id") or urlparse(s.get("source_url") or "").hostname!=HOST:continue
        total+=1;code=s.get("source_series_id") or ""
        if not re.fullmatch(r"A\d+[A-Z]",code):
            excluded.append({"site_index":i,"label":s["label"],"source_id":code});continue
        groups[archive(s["source_url"])].append((i,s))
    need(total==89 and sum(map(len,groups.values()))==74 and len(groups)==22 and len(excluded)==15,"ABS inventory conservation")
    return groups,excluded
def metadata(s):
    p=s["current_vintage_provenance"];code=s["source_series_id"]
    need(p["status"]=="CURRENT_ARCHIVE_NOT_POINT_IN_TIME" and p.get("automatic_sync_approved") is False,"ABS vintage")
    need(p.get("source_series_id")==code or p.get("source_series_ids")==[code],"ABS series ID")
    need(p.get("transformation") in (None,"none") and p.get("derived") in (None,False),"ABS derived series")
    hashes=[p.get("sha256")] if "sha256" in p else [x["sha256"] for x in p["source_files"]]
    need(len(hashes)==1 and digest(hashes[0]),"ABS original archive hash")
    factor=Decimal(str(p.get("unit_transform",1)))
    if code in REVIEWED_UNITS:
        _,unit,scale=REVIEWED_UNITS[code];need(s["unit"]==unit,"ABS reviewed canonical unit");factor=Decimal(scale)
    need(factor in (Decimal(1),Decimal("0.001"),Decimal(-1)),"ABS unknown unit transform")
    return p,factor
def scan(wb,entries):
    codes={s["source_series_id"] for _,s in entries};found=defaultdict(list)
    for ws in wb.worksheets:
        rows=ws.iter_rows(values_only=True)
        head=[]
        for _ in range(20):
            row=next(rows,None)
            if row is None:break
            head.append(row)
            if row and norm(row[0])=="series id":break
        if not head or norm(head[-1][0])!="series id":continue
        for col,code in enumerate(head[-1]):
            if code not in codes:continue
            meta={norm(r[0]):r[col] for r in head[:-1] if len(r)>col and r[0] is not None}
            title=head[0][col] if len(head[0])>col else None
            if "title" in meta:title=meta["title"]
            found[code].append({"sheet":ws.title,"column":col,"title":title,"unit":meta.get("unit") or meta.get("units"),"type":meta.get("series type"),"frequency":meta.get("frequency"),"values":[]})
        active=[(col,found[code][-1]) for col,code in enumerate(head[-1]) if code in codes]
        for row in rows:
            if not row or not isinstance(row[0],(datetime,date)):continue
            for col,item in active:
                if col<len(row) and row[col] is not None:item["values"].append((row[0],row[col]))
    return found
def extend(raw,candidate,cutoff):
    data=snapshot(candidate);original=copy.deepcopy(data)
    groups,excluded=inventory(data);reports=[];pages={}
    registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    need(len(APPROVED_IDS)==38,"ABS reviewed cohort size")
    for (root,name),entries in groups.items():
        wb=None
        try:
            src,h,ph,wb=fetch(root,name,pages);found=scan(wb,entries);error=None
        except Exception as e:found={};error=str(e)[:250]
        finally:
            if wb is not None:wb.close()
        for i,s in entries:
            code=s["source_series_id"];r={"currency":"AUD","site_index":i,"label":s["label"],"source_series_id":code,"archive":name,"added":0}
            try:
                need(error is None,error or "ABS fetch");p,factor=metadata(s)
                need(len(found.get(code,[]))==1,"ABS exact column count")
                x=found[code][0];f={"monthly":"M","quarterly":"Q"}[s["frequency"]]
                r.update(source_url=src,source_sha256=h,release_page_sha256=ph,sheet=x["sheet"],source_title=x["title"],source_unit=x["unit"],source_type=x["type"],source_frequency=x["frequency"])
                need(FREQUENCY.get(norm(x["frequency"]))==s["frequency"],"ABS frequency")
                if p.get("sheet"):need(x["sheet"]==p["sheet"],"ABS sheet")
                expected=one(p.get("source_title") or p.get("definition") or p.get("source_table"))
                expected_unit=one(p.get("source_unit"))
                if code in REVIEWED_UNITS:expected_unit=REVIEWED_UNITS[code][0]
                if code in ("A84423042A","A84423046K") and expected.startswith("Table 001: "):expected=expected.removeprefix("Table 001: ")
                expected_type=p.get("source_series_type")
                if expected and "|" in expected:
                    pieces=expected.split("|");need(len(pieces)==3,"ABS combined definition");expected,expected_type,expected_unit=pieces
                elif expected and ";;" in expected:
                    expected,expected_type=expected.rsplit(";;",1)
                need(expected and norm(x["title"])==norm(expected),"ABS title review")
                need(expected_unit and norm(x["unit"])==norm(expected_unit),"ABS unit review")
                if expected_type:need(norm(x["type"])==norm(expected_type),"ABS adjustment review")
                else:
                    # Definition-array contracts are explicitly seasonally adjusted in the canonical unit.
                    need(isinstance(p.get("definition"),list) and re.search(r"\bSA\b",s["unit"]) and norm(x["type"])=="seasonally adjusted","ABS adjustment review")
                if code==VACANCIES:
                    need(f=="Q" and all(re.fullmatch(r"\d{4}-(02|05|08|11)",d) for d in s["dates"]),"ABS vacancy canonical calendar")
                    f="M" # retain actual reference month, not calendar-quarter end
                vals={}
                for d,v in x["values"]:
                    if isinstance(v,str) and v.strip() in ("","..","-","na","n.p."):continue
                    need(type(v) in (int,float),"ABS non-numeric observation")
                    if code==VACANCIES:need(d.month in (2,5,8,11),"ABS vacancy reference month")
                    elif f=="Q":need(d.month in (3,6,9,12),"ABS quarterly anchor")
                    key=d.strftime("%Y-%m") if f=="M" else f"{d.year}-Q{(d.month-1)//3+1}"
                    q=Decimal(str(v))*factor
                    need(q.is_finite() and key not in vals,"ABS duplicate or nonfinite observation")
                    vals[key]=q
                a=history(s,f);lo,hi=min(a),max(a);b={d:v for d,v in vals.items() if lo<=d<=hi};common=set(a)&set(b)
                tail=sorted((d,v) for d,v in vals.items() if d>hi and ending(d,f)<=cutoff)
                r.update(overlap=len(common),different=sum(a[d]!=b[d] for d in common),missing_site=len(b.keys()-a.keys()),missing_official=len(a.keys()-b.keys()),prospective_new=len(tail),first_release_PIT_certified=False,observed_as_of=cutoff.isoformat())
                if len(common)<20 or a!=b:r["status"]="HISTORY_REVIEW"
                elif code not in APPROVED_IDS:r["status"]="READ_ONLY_EXACT_MATCH"
                else:
                    need(s.get("context_only") is True and not s.get("latest_only"),"ABS context identity")
                    need(not any(link["c"]=="AUD" and all(s.get(k)==v for k,v in link["macro_identity"].items()) for link in registry),"ABS linked row requires dependency contract")
                    need(ending(hi,f)<=cutoff,"ABS future stored observation")
                    if not tail:r["status"]="DIRECT_CONTRACT_MATCH_NO_TAIL"
                    else:
                        out=copy.deepcopy(s)
                        out["dates"] += [format_period(d,f,s["last_date"]) for d,v in tail]
                        out["values"] += [float(v) for d,v in tail]
                        out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                        need(history(out,f)==a|dict(tail),"ABS append exact roundtrip")
                        r.update(status="DIRECT_APPEND_TESTED",added=len(tail),last_date=out["last_date"])
                        out["staging_update_receipt"]=copy.deepcopy(r)
                        data["macro"]["AUD"][i]=out
            except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
            reports.append(r)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(len(reports)==74 and count(data)-count(original)==sum(r["added"] for r in reports),"ABS observation conservation")
    need(verify_shared_registry(raw,data)==46,"ABS shared registry")
    if data!=original:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"ABS HTML integrity")
    return candidate,reports,excluded
