"""Read-only inventory of Visual 28 and engine IDs. Never admits new updates."""
from collections import Counter, defaultdict
from datetime import date, datetime
import math
import re

FREQ={"d":"D","daily":"D","w":"W","weekly":"W","m":"M","monthly":"M","q":"Q","quarterly":"Q","a":"A","y":"A","annual":"A","yearly":"A"}
def freq(value):
    return FREQ.get(str(value).strip().lower())
def norm(value):
    return " ".join(str(value or "").casefold().split())
def period(value,kind):
    s=str(value).strip()
    if kind=="Q":
        m=re.fullmatch(r"(\d{4})[- ]?Q([1-4])",s,re.I)
        if m:return f"{m[1]}-Q{m[2]}"
    if kind=="W":
        m=re.fullmatch(r"(\d{4})-W(\d{2})",s,re.I)
        if m:
            date.fromisocalendar(int(m[1]),int(m[2]),1)
            return s.upper()
    if kind=="A" and re.fullmatch(r"\d{4}",s):return s
    if re.fullmatch(r"\d{4}-\d{2}",s):
        if kind not in {"M","Q"}:raise ValueError("ambiguous month")
        s+="-01"
    if s.endswith("T00:00:00Z"):s=s[:-10]
    try:d=date.fromisoformat(s)
    except ValueError:
        d=None
        for pattern in ("%d %b %Y","%d %B %Y","%b %Y","%B %Y"):
            if pattern in ("%b %Y","%B %Y") and kind not in {"M","Q"}:continue
            try:d=datetime.strptime(s,pattern).date();break
            except ValueError:pass
        if d is None:raise ValueError("unrecognized date")
    if kind=="D":return d.isoformat()
    if kind=="M":return d.strftime("%Y-%m")
    if kind=="Q":return f"{d.year}-Q{(d.month-1)//3+1}"
    if kind=="W":
        y,w,_=d.isocalendar();return f"{y}-W{w:02d}"
    if kind=="A":return str(d.year)
    raise ValueError("unknown frequency")
def history(row,kind):
    ds,vs=row["dates"],row["values"]
    if not ds or len(ds)!=len(vs):raise ValueError("invalid length")
    if row.get("last_date")!=ds[-1] or row.get("last_value")!=vs[-1]:raise ValueError("summary mismatch")
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in vs):raise ValueError("invalid value")
    keys=[period(x,kind) for x in ds]
    if keys!=sorted(set(keys)):raise ValueError("period duplicate or order")
    return dict(zip(keys,vs))
def audit(data,up,contracts):
    rows=[]; engine_seen=set();by_currency={}
    if set(data["macro"])!=set(up):raise ValueError("currency mismatch")
    for c,site_rows in data["macro"].items():
        index=defaultdict(list);site_index=Counter(s.get("engine_series_id") for s in site_rows if s.get("engine_series_id"))
        for r in up[c]:index[r["id"]].append(r)
        for i,s in enumerate(site_rows):
            sid=s.get("engine_series_id")
            result={"currency":c,"site_index":i,"label":s.get("label"),"engine_id":sid,"site_last":s.get("last_date"),"site_unit":s.get("unit"),"site_frequency":s.get("frequency"),"source_series_id":s.get("source_series_id"),"source_url":s.get("source_url"),"approved":(c,sid) in contracts}
            hits=index.get(sid,[])
            if not sid:result["status"]="NO_ENGINE_ID"
            elif not hits:result["status"]="ID_NOT_IN_MACRO_FEED"
            elif len(hits)!=1 or site_index[sid]!=1:result["status"]="AMBIGUOUS_ID"
            else:
                r=hits[0];engine_seen.add((c,sid))
                kind=freq(s.get("frequency"))
                p=r.get("current_vintage_provenance") or {}
                receipt_fields=sorted(k for k in p if "sha256" in k)
                result.update(upstream_last=r.get("last_date"),upstream_unit=r.get("unit"),upstream_frequency=r.get("frequency"),upstream_provenance=p.get("status"),receipt_fields=receipt_fields,unit_text_equal=bool(norm(s.get("unit"))) and norm(s.get("unit"))==norm(r.get("unit")))
                if not kind or kind!=freq(r.get("frequency")):result["status"]="FREQUENCY_REVIEW"
                else:
                    try:
                        a,b=history(s,kind),history(r,kind)
                        lo,hi=max(min(a),min(b)),min(max(a),max(b))
                        aa={d:v for d,v in a.items() if lo<=d<=hi};bb={d:v for d,v in b.items() if lo<=d<=hi}
                        common=aa.keys()&bb.keys()
                        different=[d for d in common if aa[d]!=bb[d]]
                        result.update(overlap=len(common),changed=len(different),missing_site=len(bb.keys()-aa.keys()),missing_upstream=len(aa.keys()-bb.keys()),new_periods=sum(d>max(a) for d in b))
                        if len(common)<20:result["status"]="INSUFFICIENT_OVERLAP"
                        elif aa!=bb:result["status"]="HISTORY_REVIEW"
                        else:result["status"]="EXACT_OVERLAP_REVIEW"
                    except (ValueError,TypeError,KeyError,OverflowError) as e:
                        result.update(status="PARSE_REVIEW",reason=str(e)[:160])
            rows.append(result)
        by_currency[c]=dict(Counter(r["status"] for r in rows if r["currency"]==c))
    total=Counter(r["status"] for r in rows)
    # This is not a source contract or permission to append. Existing approved
    # contracts use their own stricter parser and provenance checks.
    candidates=[{"currency":r["currency"],"id":r["engine_id"],"label":r["label"],"overlap":r["overlap"],"new_periods":r["new_periods"],"units_equal":r["unit_text_equal"],"receipt_fields":r["receipt_fields"]} for r in rows if r["status"]=="EXACT_OVERLAP_REVIEW" and not r["approved"]]
    return {"publication":False,"new_admissions":0,"site_series":len(rows),"upstream_series":sum(map(len,up.values())),"unique_engine_matches":len(engine_seen),"approved_contracts":sum(r["approved"] for r in rows),"statuses":dict(total),"by_currency":by_currency,"candidates":candidates,"rows":rows}
