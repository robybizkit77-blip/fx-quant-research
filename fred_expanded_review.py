"""P0.11b: second FRED population, exact persisted identity and source route.
Review only. Respect denial/rate limit; do not retry under another identity."""
import json,re,time
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode,urlparse
from urllib.request import urlopen
from urllib.error import HTTPError
from live_reconcile import load,map_candidates,history,fred_parse,compare,check,digest,BASELINE,TODAY
APPROVED_ROUTES={'official_archive_imported_manual','fred_stored_history_verified','fred_stored_history_reconciled'}
def candidates(d,aliases):
    existing,_=map_candidates(d,aliases);old={(c,i) for c,i,f,x in existing}
    all_fred=[]
    for c,arr in d['macro'].items():
        for i,x in enumerate(arr):
            m=re.fullmatch(r'https://fred.stlouisfed.org/(series|data)/([A-Za-z0-9_]+)',x.get('source_url') or '')
            if m:all_fred.append((c,i,m[2],x))
    counts=Counter(r[2] for r in all_fred);rs=[]
    for c,i,fid,x in all_fred:
        a=x.get('external_sync_route') or {}
        if (c,i) in old or (c,x['label']) in aliases or x.get('proxy') or counts[fid]!=1:continue
        if not isinstance(a,dict) or a.get('status') not in APPROVED_ROUTES:continue
        if (a.get('series_code') or a.get('source_series_id'))!=fid:continue
        if x.get('frequency') not in ('daily','weekly','monthly','quarterly'):continue
        if a.get('source_url') and a['source_url']!=x['source_url']:continue
        rs.append((c,i,fid,x))
    check(len(rs)==63 and len({r[2] for r in rs})==63,'candidate count mismatch')
    return rs
def fetch(fid,x):
    a=history(x);first=min(a);first=first+'-01' if len(first)==7 else first
    url='https://fred.stlouisfed.org/graph/fredgraph.csv?'+urlencode({'id':fid,'cosd':first,'coed':TODAY.isoformat()})
    with urlopen(url,timeout=30) as f:
        p=urlparse(f.geturl());check(p.scheme=='https' and p.hostname=='fred.stlouisfed.org','unexpected redirect')
        raw=f.read(5_000_001);check(len(raw)<=5_000_000,'download limit')
    b=fred_parse(raw,fid,x['frequency']);check(b,'empty history')
    check(min(b)<=min(a) and max(b)>=max(a) and set(a)<=set(b),'incomplete local coverage')
    return raw,b,url
def main():
    d,a=load();rs=candidates(d,a);rows=[];blocked=False
    print('FRED expanded candidates:',len(rs),'local observations:',sum(len(x['dates']) for c,i,f,x in rs),flush=True)
    for c,i,fid,x in rs:
        row=dict(currency=c,index=i,identity=fid,label=x['label'],frequency=x['frequency'],unit=x['unit'],automatic_publication=False)
        if blocked:
            rows.append({**row,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'});continue
        try:
            raw,b,url=fetch(fid,x);row.update(source_sha256=digest(raw),acquisition_url=url)
            row.update(compare(x,b));row['unit_native_frequency_and_release_verification_required']=True
            row['commercial_redistribution_verification_required']=True
        except HTTPError as e:
            row.update(status='QUARANTINED',error=str(e),http_status=e.code,retry_after=e.headers.get('Retry-After') if e.headers else None)
            if e.code in (403,429):blocked=True
        except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
        rows.append(row)
        if not blocked:time.sleep(2)
    check(len(rows)==63 and digest(Path('baseline.html').read_bytes())==BASELINE,'baseline or result count mismatch')
    report=dict(summary=dict(Counter(r['status'] for r in rows)),observations_compared=sum(r.get('overlap',0) for r in rows),baseline_sha256=BASELINE,rows=rows,deployment=False)
    Path('fred-expanded-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
