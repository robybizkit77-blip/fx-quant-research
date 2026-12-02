"""P0.10u: bounded ONS v1 batches, read only. Partial overlap is never a full reconciliation."""
import json, math, time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.error import HTTPError
from ons_live_reconcile import candidates, reconcile
from ons_v1_pilot import get, resolve, normalize
from live_reconcile import load, check, history, period, digest, BASELINE

BATCH_INDEX=4
BATCH_SIZE=32
BATCH_FINAL_SIZE=35
DELAY=3
PRIOR_PILOTS={('lms.csv','MGSX'),('mm23.csv','DKO8')}

def plan(rs):
    groups=defaultdict(list)
    for r in rs:
        if (r['archive'],r['cdid']) not in PRIOR_PILOTS:
            groups[r['archive']].append(r)
    for g in groups.values():g.sort(key=lambda r:(r['cdid'],r['frequency']))
    order=[]
    for i in range(max(map(len,groups.values()),default=0)):
        for a,g in sorted(groups.items()):
            if i<len(g):order.append(g[i])
    check(len(order)==163 and len({(r['archive'],r['cdid'],r['frequency']) for r in order})==163,'batch population mismatch')
    return order

def partial_diagnostic(x,r,remote):
    # Only called after reconcile validates title, release, date convention,
    # numeric values and overlap, then explicitly rejects incomplete coverage.
    a=history(x);f=x['frequency'];offset=0
    if f=='quarterly':
        offsets={(int(k[5:7])-1)%3 for k in a}
        check(len(offsets)==1 and next(iter(offsets)) in (0,2),'quarter convention')
        offset=next(iter(offsets))
    b={};flags={}
    for k,v in remote[f].items():
        k=f'{k[:4]}-{int(k[5:7])+offset:02}'
        if not v:continue
        period(k,f)
        try:n=float(v)
        except (ValueError,TypeError):flags[k]=v;continue
        check(math.isfinite(n),'nonfinite observation')
        b[k]=n
    common=sorted(a.keys()&b.keys());check(len(common)>=5,'insufficient overlap')
    conflicts=[{'date':k,'local':a[k],'source':b[k]} for k in common if abs(a[k]-b[k])>1e-8]
    return dict(status='PARTIAL_CONFLICT_REVIEW' if conflicts else 'PARTIAL_OVERLAP_REVIEW',
        overlap=len(common),local_count=len(a),remote_count=len(b),local_first=min(a),local_latest=max(a),
        source_first=min(b),source_latest=max(b),missing_local_count=len(a.keys()-b.keys()),
        conflicts=conflicts,source_flags=flags,proposed=[],full_history_certified=False,
        metadata_revalidation_required=True,automatic_publication=False)

def review(x,r,remote):
    try:
        out=reconcile(x,r,remote)
        out['full_history_coverage']=not bool(out.get('missing'))
        return out
    except ValueError as e:
        if str(e)!='incomplete source coverage':raise
        return partial_diagnostic(x,r,remote)

def run_batch(d,rs,request=get,sleeper=time.sleep):
    rows=[];blocked=False
    for r in rs:
        row={**r,'overlap':0,'automatic_publication':False}
        if blocked:
            rows.append({**row,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'});continue
        try:
            row['stage']='SEARCH';p,sha=request('search',{'content_type':'timeseries','cdids':r['cdid']})
            row['search_sha256']=sha;uri=resolve(p,r);row['uri']=uri
            sleeper(DELAY)
            row['stage']='DATA';p,sha=request('data',{'uri':uri});row['data_sha256']=sha
            row['stage']='RECONCILE';remote=normalize(p,r)
            row.update(review(d['macro'][r['currency']][r['index']],r,remote))
        except HTTPError as e:
            row.update(status='QUARANTINED',http_status=e.code,retry_after=e.headers.get('Retry-After') if e.headers else None,error=str(e))
            if e.code in (403,429):blocked=True
        except Exception as e:
            row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
        rows.append(row)
        if not blocked:sleeper(DELAY)
    return rows

def selftest(rs):
    from unittest.mock import Mock
    order=plan(rs);check(len(order)==163,'plan length')
    check(len({r['archive'] for r in order[:16]})==8,'archive diversity')
    check(not any((r['archive'],r['cdid']) in PRIOR_PILOTS for r in order),'pilot exclusion')
    x=dict(frequency='monthly',dates=[f'2020-{i:02}' for i in range(1,8)],values=list(range(1,8)),last_date='2020-07',last_value=7)
    r={'source_title':'Example SA'}
    def remote(start,end,change=False):
        return dict(title='Example SA',metadata={'Unit':'Index','PreUnit':'','Release Date':'2020-08-01'},monthly={f'2020-{i:02}':str(99 if change and i==5 else i) for i in range(start,end+1)},quarterly={})
    out=review(x,r,remote(1,7));check(out['status']=='NO_NEW_DATA' and out['overlap']==7,'full history')
    out=review(x,r,remote(2,7));check(out['status']=='PARTIAL_OVERLAP_REVIEW' and out['overlap']==6 and out['missing_local_count']==1 and not out['proposed'],'partial history')
    out=review(x,r,remote(2,7,True));check(out['status']=='PARTIAL_CONFLICT_REVIEW' and len(out['conflicts'])==1 and not out['proposed'],'partial conflict')
    out=review(x,r,remote(1,8));check(out['status']=='APPEND_REVIEW' and out['proposed']==[{'date':'2020-08','value':8.0}],'append proposal')
    # A denial must stop the entire batch, not retry under another identity.
    req=Mock(side_effect=HTTPError('https://api.beta.ons.gov.uk/v1/search',429,'Too Many Requests',{'Retry-After':'60'},None))
    result=run_batch({},order[:3],req,lambda _:None)
    check(req.call_count==1 and result[0]['http_status']==429 and all(r['status']=='SKIPPED_RATE_LIMIT_OR_DENIAL' for r in result[1:]),'stop on rate limit')
    print('ONS batch selftests: 8/8 PASS',flush=True)

def main():
    d,a=load();rs,excluded=candidates(d,a);selftest(rs);order=plan(rs)
    start=BATCH_INDEX*BATCH_SIZE;batch=order[start:start+BATCH_FINAL_SIZE]
    check(bool(batch),'empty batch')
    print('ONS batch:',BATCH_INDEX,'selected:',len(batch),'remaining after selection:',len(order)-start-len(batch),flush=True)
    rows=run_batch(d,batch)
    check(len(rows)==len(batch) and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline mismatch')
    report=dict(baseline_sha256=BASELINE,batch_index=BATCH_INDEX,batch_size=len(batch),candidate_population=len(rs),
       remaining_not_selected=len(order)-start-len(batch),summary=dict(Counter(r['status'] for r in rows)),
       observations_compared=sum(r.get('overlap',0) for r in rows),rows=rows,deployment=False)
    Path('ons-v1-batch.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
