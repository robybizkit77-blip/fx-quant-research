"""P0.10q ONS review-only validation on the protected staging baseline."""
import csv, datetime as dt, hashlib, io, json, math, re, time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse, urlencode
from urllib.request import urlopen
from live_reconcile import load, check, history, period, BASELINE, digest, TODAY

ARCHIVES={'qna.csv':'quarterlynationalaccounts','mgdp.csv':'gdpmonthlyestimateuktimeseriesdataset','mm23.csv':'consumerpriceindices','lms.csv':'labourmarketstatistics','mret.csv':'tradeingoodsmretsallbopeu2013timeseriesspreadsheet','ukea.csv':'unitedkingdomeconomicaccounts','ppi.csv':'producerpriceindexstatisticalbulletindataset','drsi.csv':'retailsales'}
EXPECTED={'qna.csv':43,'mgdp.csv':31,'mm23.csv':25,'lms.csv':20,'mret.csv':17,'ukea.csv':15,'drsi.csv':10,'ppi.csv':4}
MONTHS={v:i for i,v in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split(),1)}
def norm(s):return ' '.join(s.split())
def candidates(d,aliases):
    rows=[];excluded=[]
    for c,arr in d['macro'].items():
        for i,x in enumerate(arr):
            u=urlparse(x.get('source_url') or '')
            if u.hostname!='www.ons.gov.uk':continue
            p=x.get('current_vintage_provenance') or {};a=p.get('archive');cdid=p.get('cdid');title=p.get('source_title')
            row=dict(currency=c,index=i,label=x['label'],archive=a,cdid=cdid,source_title=title,source_url=x.get('source_url'),frequency=x.get('frequency'),unit=x.get('unit'))
            if (c,x['label']) in aliases:row['status']='SHARED_ALIAS_REVIEW'
            elif a=='ppi.csv' and ('MoM' in x['label'] or 'YoY' in x['label']):row['status']='DERIVED_RATE_REVIEW'
            elif a in ARCHIVES and u.scheme=='https' and u.path.endswith('/datasets/'+ARCHIVES[a]+'/current') and isinstance(cdid,str) and re.fullmatch('[A-Z0-9]{4}',cdid) and isinstance(title,str) and title.strip() and re.fullmatch('[a-f0-9]{64}',p.get('sha256','')) and p.get('status')=='OFFICIAL_ARCHIVE_CURRENT_REVISED_NOT_PIT' and x['frequency'] in ('monthly','quarterly'):
                rows.append(row);continue
            else:row['status']='MAPPING_REQUIRED'
            excluded.append(row)
    check(Counter(r['archive'] for r in rows)==EXPECTED,'candidate population changed')
    check(len({(r['archive'],r['cdid'],r['frequency']) for r in rows})==165,'ambiguous CDID')
    check(len(excluded)==8,'excluded count changed')
    return rows,excluded
def acquire(r,opener=urlopen,sleeper=time.sleep):
    u=urlparse(r['source_url']);a=r['archive']
    check(u.scheme=='https' and u.hostname=='www.ons.gov.uk' and a in ARCHIVES and u.path.endswith('/datasets/'+ARCHIVES[a]+'/current'),'source path mismatch')
    url='https://www.ons.gov.uk/file?'+urlencode({'uri':u.path+'/'+a})
    failures=[]
    for timeout in (30,60):
        try:
            with opener(url,timeout=timeout) as f:
                end=urlparse(f.geturl())
                check(end.scheme=='https' and end.hostname=='www.ons.gov.uk','unexpected redirect')
                raw=f.read(80_000_001)
            check(len(raw)<=80_000_000 and raw.removeprefix(b'\xef\xbb\xbf').startswith((b'Title,',b'"Title",')),'invalid CSV or download limit')
            return raw,url,failures
        except Exception as e:
            failures.append(str(e) or type(e).__name__)
            if len(failures)==1:sleeper(1)
    raise ValueError(json.dumps(failures))
def unpack(raw,keys):
    check(len(raw)<=80_000_000,'CSV size limit')
    rows=csv.reader(io.StringIO(raw.decode('utf-8-sig')))
    header=next(rows);ids=next(rows)
    check(header[0]=='Title' and ids[0]=='CDID' and len(header)==len(ids),'wide CSV header invalid')
    cols={k:[i for i,v in enumerate(ids) if v==k] for k in keys}
    missing={k:'missing or ambiguous CDID' for k,v in cols.items() if len(v)!=1}
    cols={k:v[0] for k,v in cols.items() if len(v)==1}
    out={k:{'title':header[i],'metadata':{},'monthly':{},'quarterly':{}} for k,i in cols.items()}
    for row in rows:
        if not row or not any(row):continue
        check(len(row)==len(header),'CSV width mismatch')
        label=row[0].strip();m=re.fullmatch(r'(\d{4}) ([A-Z]{3})',label);q=re.fullmatch(r'(\d{4}) Q([1-4])',label)
        if m and m[2] in MONTHS:freq='monthly';key=f'{m[1]}-{MONTHS[m[2]]:02}'
        elif q:freq='quarterly';key=f'{q[1]}-{3*(int(q[2])-1)+1:02}'
        elif re.fullmatch(r'\d{4}',label):continue
        else:
            check(label in ('PreUnit','Unit','Release Date','Next release','Important Notes','Next Release','Important notes'),'unexpected period or metadata: '+label)
            for k,i in cols.items():
                check(label not in out[k]['metadata'],'duplicate metadata');out[k]['metadata'][label]=row[i]
            continue
        for k,i in cols.items():
            target=out[k][freq];check(key not in target,'duplicate period');target[key]=row[i].strip()
    return out,missing
def reconcile(x,r,remote,today=TODAY):
    check(norm(remote['title'])==norm(r['source_title']),'source title changed')
    meta=remote['metadata'];check(all(k in meta for k in ('Unit','PreUnit','Release Date')),'missing source metadata')
    release=None
    for fmt in ('%d-%m-%Y','%d/%m/%Y','%Y-%m-%d','%d %B %Y'):
        try:release=dt.datetime.strptime(meta['Release Date'],fmt).date();break
        except ValueError:pass
    check(release is not None and release<=today,'release date invalid/future')
    old_release=(x.get('current_vintage_provenance') or {}).get('release_date')
    if old_release:check(release>=dt.date.fromisoformat(old_release),'source release regressed')
    f=x['frequency'];ds=x['dates'];a=history(x);check(len({len(v) for v in ds})==1,'local mixed date format')
    offset=0
    if f=='quarterly':
        offsets={(int(k[5:7])-1)%3 for k in a}
        check(len(offsets)==1 and next(iter(offsets)) in (0,2),'quarter convention');offset=next(iter(offsets))
    b={};flags={}
    for k,v in remote[f].items():
        k=f'{k[:4]}-{int(k[5:7])+offset:02}'
        if not v:continue
        period(k,f)
        try:n=float(v)
        except ValueError:flags[k]=v;continue
        check(math.isfinite(n),'nonfinite observation');b[k]=n
    common=sorted(a.keys()&b.keys());check(len(common)>=5,'insufficient overlap')
    check(min(b)<=min(a) and max(b)>=max(a),'incomplete source coverage')
    conflicts=[{'date':k,'local':a[k],'source':b[k]} for k in common if abs(a[k]-b[k])>1e-8]
    extra=sorted(k for k in b if k>max(a));backfill=sorted(k for k in b if k not in a and k<=max(a));missing=sorted(k for k in a if k not in b)
    relevant_flags={k:v for k,v in flags.items() if k>=min(a)}
    status='REVISION_REVIEW' if conflicts else 'MISSING_HISTORY_REVIEW' if missing else 'FLAG_REVIEW' if relevant_flags else 'BACKFILL_REVIEW' if backfill else 'APPEND_REVIEW' if extra else 'NO_NEW_DATA'
    suffix='-01' if len(ds[-1])==10 else ''
    return dict(status=status,overlap=len(common),conflicts=conflicts,missing=missing,backfill_count=len(backfill),flags=relevant_flags,source_metadata=meta,source_release=release.isoformat(),source_latest=max(b),proposed=[{'date':k+suffix,'value':b[k]} for k in extra] if status=='APPEND_REVIEW' else [],metadata_revalidation_required=True,automatic_publication=False)
def archive_job(args):
    d,a,rs=args;out=[]
    try:
        raw,url,attempts=acquire(rs[0]);parsed,missing=unpack(raw,{r['cdid'] for r in rs});sha=digest(raw)
    except Exception as e:return [{**r,'status':'QUARANTINED','error':str(e) or type(e).__name__} for r in rs]
    for r in rs:
        row={**r,'source_sha256':sha,'acquisition_url':url,'previous_attempts':attempts}
        try:
            check(r['cdid'] in parsed,missing.get(r['cdid'],'CDID not found'))
            row.update(reconcile(d['macro'][r['currency']][r['index']],r,parsed[r['cdid']]))
        except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
        out.append(row)
    return out
def selftest():
    from unittest.mock import Mock
    r={'source_title':'Example SA','source_url':'https://www.ons.gov.uk/economy/grossdomesticproductgdp/datasets/quarterlynationalaccounts/current','archive':'qna.csv'}
    x=dict(frequency='monthly',dates=['2020-0'+str(i) for i in range(1,6)],values=[1,2,3,4,5],last_date='2020-05',last_value=5)
    raw=b'Title,Example SA\nCDID,AB12\nPreUnit,\nUnit,Index\nRelease Date,17-11-2020\n2020 JAN,1\n2020 FEB,2\n2020 MAR,3\n2020 APR,4\n2020 MAY,5\n2020 JUN,6\n'
    def result(data=raw,series=x):
        p,m=unpack(data,{'AB12'});check(not m,'test CDID missing');return reconcile(series,r,p['AB12'])
    def rejected(fn,reason):
        try:fn()
        except ValueError as e:check(reason in str(e),'unexpected test rejection: '+str(e))
        else:raise ValueError('test did not reject '+reason)
    check(result()['proposed']==[{'date':'2020-06','value':6.0}],'append')
    check(result(raw.replace(b'2020 JUN,6\n',b''))['status']=='NO_NEW_DATA','unchanged')
    check(result(raw.replace(b'2020 MAR,3',b'2020 MAR,8'))['status']=='REVISION_REVIEW','revision')
    rejected(lambda:result(raw.replace(b'Example SA',b'Other')),'source title changed')
    rejected(lambda:result(raw+b'2020 JAN,1\n'),'duplicate period')
    rejected(lambda:result(raw.replace(b'2020 MAY,5\n',b'').replace(b'2020 JUN,6\n',b'')),'insufficient overlap')
    check(result(raw.replace(b'2020 JUN,6',b'2020 JUN,..'))['status']=='FLAG_REVIEW','flag')
    p,m=unpack(raw,{'AB12','ZZ99'});check(set(p)=={'AB12'} and set(m)=={'ZZ99'},'isolation of missing ID')
    resp=Mock();resp.__enter__=Mock(return_value=resp);resp.__exit__=Mock(return_value=False);resp.geturl.return_value='https://www.ons.gov.uk/file';resp.read.return_value=raw
    op=Mock(side_effect=[TimeoutError('timed out'),resp]);data,url,failures=acquire(r,op,lambda _:None)
    check(data==raw and len(failures)==1 and op.call_count==2,'retry')
    check(x['values']==[1,2,3,4,5],'no mutation')
    print('ONS runner selftests: 10/10 PASS')
def main():
    selftest();d,aliases=load();rs,excluded=candidates(d,aliases)
    group=defaultdict(list)
    for r in rs:group[r['archive']].append(r)
    print('ONS candidate population:',len(rs),'excluded:',len(excluded),'local observations:',sum(len(d['macro'][r['currency']][r['index']]['dates']) for r in rs),flush=True)
    jobs=[(d,a,rows) for a,rows in sorted(group.items())]
    with ThreadPoolExecutor(max_workers=2) as pool:
        out=[r for rows in pool.map(archive_job,jobs) for r in rows]
    check(len(out)==165 and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline mismatch')
    report=dict(baseline_sha256=BASELINE,run_utc=dt.datetime.now(dt.timezone.utc).isoformat(),summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),archives=dict(Counter(r['archive'] for r in out)),rows=out,excluded=excluded,deployment=False)
    Path('ons-live-reconciliation.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k not in ('rows','excluded')},indent=2))
if __name__=='__main__':main()
