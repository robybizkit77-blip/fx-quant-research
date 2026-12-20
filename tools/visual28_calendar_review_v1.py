"""Dated calendar review overlay, independent of the observation archive.
Apply only to the exact reviewed calendar. Never overwrite a newer calendar.
No live source certification is implied by a later rebuild.
"""
import datetime as dt
import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

ROOT=Path(__file__).parent
KEYS=("calendarEvents","calendarCoverage","calendarSources")
HOSTS={"www.rba.gov.au","www.snb.ch","www.newyorkfed.org","www.boj.or.jp","www150.statcan.gc.ca","www.census.gov","www.bea.gov","www.federalreserve.gov","dam-api.bfs.admin.ch","www.ismworld.org","www.ons.gov.uk"}
def encode(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode()
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def get(blob,key):
    marker=("const "+key+"=").encode()
    if blob.count(marker)!=1:raise ValueError("Calendar marker "+key)
    tail=blob.split(marker,1)[1].decode()
    obj,end=json.JSONDecoder().raw_decode(tail)
    return obj,tail[:end].encode()
def key(row):
    return "|".join((row[0],row[2],row[3]))

def apply_review(out, root=ROOT):
    review=json.loads((root/"visual28_calendar_review_20261220.json").read_text())
    events,raw=get(out,KEYS[0]);coverage,craw=get(out,KEYS[1]);sources,sraw=get(out,KEYS[2])
    if (sha(raw),sha(craw),sha(sraw))!=(review["base_events_sha256"],review["base_coverage_sha256"],review["base_sources_sha256"]):
        return out  # Different archive, never overwrite.
    reviewed=review["reviewed"];new_coverage=review["coverage"]
    if new_coverage["verified"]!=reviewed or any(new_coverage[x]!=coverage[x] for x in ("start","end","horizon_days")):
        raise ValueError("Calendar coverage altered")
    if set(review["sources"]) & set(sources):raise ValueError("Historical source replaced")
    for publisher,url in review["sources"].values():
        u=urlparse(url)
        if not publisher or u.scheme!="https" or u.hostname not in HOSTS:raise ValueError("Calendar publisher")
    old={key(r):r for r in events if r[0]>=reviewed}
    seen=set();reconciled=set();future=[]
    for item in review["future"]:
        r=item["row"];identity=key(r)
        if len(r)!=13 or identity in seen or not reviewed<=r[0]<=coverage["end"] or item["reviewed"]!=reviewed:
            raise ValueError("Calendar review identity")
        if r[5] not in review["sources"] or r[7:10]!=[None,None,None]:raise ValueError("Unverified consensus or source")
        if item["source_local_time"] is None:
            if r[1]!="Da definire" or item["source_local_date"]!=r[0]:raise ValueError("Unverified time")
        else:
            local=dt.datetime.fromisoformat(item["source_local_date"]+"T"+item["source_local_time"]).replace(tzinfo=ZoneInfo(item["timezone"]))
            roma=local.astimezone(ZoneInfo("Europe/Rome"))
            if (roma.date().isoformat(),roma.strftime("%H:%M"))!=(r[0],r[1]):raise ValueError("Rome time mismatch "+identity)
        prior=item["prior_key"]
        if prior is not None:
            if prior!=identity or prior not in old or prior in reconciled:raise ValueError("Previous event missing")
            reconciled.add(prior)
            if any(r[i]!=old[prior][i] for i in (0,1,2,3,7,8,9,10,11)):
                raise ValueError("Historical claim changed "+identity)
        seen.add(identity);future.append(r)
    if reconciled!=set(old):raise ValueError("Not every future event reviewed")
    past=[r for r in events if r[0]<reviewed]
    result=past+sorted(future,key=lambda r:(r[0],r[1],r[2]))
    values=(result,new_coverage,{**sources,**review["sources"]})
    if sha(encode(result))!=review["result_events_sha256"] or sha(encode(new_coverage))!=review["result_coverage_sha256"]:
        raise ValueError("Calendar review digest")
    for name,before,value in zip(KEYS,(raw,craw,sraw),values):
        marker=("const "+name+"=").encode()
        out=out.replace(marker+before,marker+encode(value),1)
    return out
