"""P0.11d BoC BOS group, exact persisted series, review-only."""
import json,re,math
from collections import Counter
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlparse
from live_reconcile import load,check,digest,BASELINE,TODAY
URL='https://www.bankofcanada.ca/valet/observations/group/Business_Outlook_Survey/json'
PAGE='https://www.bankofcanada.ca/publications/bos/business-outlook-survey-data/'
SPECS={36:'FSI',37:'FUTURESALES',38:'INVESTMACHEQUIP',39:'EMPLOY'}
def qkey(s):
    check(isinstance(s,str) and re.fullmatch(r'\d{4}Q[1-4]',s),'invalid quarterly marker')
    check((int(s[:4]),int(s[-1]))<=(TODAY.year,(TODAY.month-1)//3+1),'future period')
    return s
def remote_quarter(s):
    # Valet may provide explicit quarter markers or ISO quarter boundaries.
    if isinstance(s,str) and re.fullmatch(r'\d{4}Q[1-4]',s):return qkey(s)
    import datetime as dt, calendar
    check(isinstance(s,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',s),'unsupported Valet date: '+repr(s))
    v=dt.date.fromisoformat(s)
    check((v.month in (1,4,7,10) and v.day==1) or
          (v.month in (3,6,9,12) and v.day==calendar.monthrange(v.year,v.month)[1]),
          'not a quarter boundary: '+s)
    return qkey(f'{v.year}Q{(v.month-1)//3+1}')
def normalize(x,sid,p):
    detail=p.get('seriesDetail');check(isinstance(detail,dict) and sid in detail,'series metadata missing')
    meta=detail[sid];check(isinstance(meta,dict) and meta.get('label') and meta.get('description'),'incomplete source metadata')
    a=dict(zip(map(qkey,x['dates']),x['values']))
    check(len(a)==len(x['dates'])==len(x['values']) and list(a)==sorted(a) and x['last_date']==x['dates'][-1] and x['last_value']==x['values'][-1],'local shape mismatch')
    check(all(type(v) in (float,int) and math.isfinite(v) and -100<=v<=100 for v in a.values()),'invalid local value')
    b={};seen=set();flags={};date_styles=set()
    check(isinstance(p.get('observations'),list),'invalid observation schema')
    for r in p['observations']:
        if sid not in r:continue
        raw_date=r['d'];k=remote_quarter(raw_date);date_styles.add('quarter_marker' if 'Q' in raw_date else 'quarter_start' if raw_date.endswith('-01') else 'quarter_end');check(k not in seen,'duplicate period');seen.add(k)
        cell=r[sid];check(isinstance(cell,dict),'invalid cell')
        v=cell.get('v')
        if v in (None,'','..','-'):flags[k]=v;continue
        n=float(v);check(math.isfinite(n) and -100<=n<=100,'outside balance of opinion range');b[k]=n
    check(len(date_styles)==1,'mixed source date conventions');check(set(a)<=set(b) and len(a)>=5,'incomplete local coverage')
    conflicts=[dict(date=k,local=a[k],source=b[k]) for k in sorted(a) if abs(a[k]-b[k])>1e-8]
    extra=sorted(k for k in b if k>max(a));backfill=sorted(k for k in b if min(a)<=k<=max(a) and k not in a)
    relevant={k:v for k,v in flags.items() if k>=min(a)}
    status='REVISION_REVIEW' if conflicts else 'FLAG_REVIEW' if relevant else 'BACKFILL_REVIEW' if backfill else 'APPEND_REVIEW' if extra else 'NO_NEW_DATA'
    return dict(status=status,overlap=len(a),conflicts=conflicts,backfill_count=len(backfill),source_latest=max(b),source_date_style=next(iter(date_styles)),source_metadata=meta,source_flags=relevant,proposed=[dict(date=k,value=b[k]) for k in extra] if status=='APPEND_REVIEW' else [],metadata_and_release_verification_required=True,commercial_redistribution_verification_required=True,automatic_publication=False)
def selftest():
    dates=[f'2020Q{i}' for i in range(1,5)]+['2021Q1']
    x=dict(dates=dates,values=[1,2,3,4,5],last_date=dates[-1],last_value=5)
    p=dict(seriesDetail={'FSI':{'label':'Test','description':'Test balance'}},observations=[dict(d=k,FSI={'v':str(v)}) for k,v in zip(dates,x['values'])])
    check(normalize(x,'FSI',p)['status']=='NO_NEW_DATA','unchanged')
    p['observations'].append(dict(d='2021Q2',FSI={'v':'6'}));check(normalize(x,'FSI',p)['status']=='APPEND_REVIEW','append')
    p['observations'][0]['FSI']['v']='9';check(normalize(x,'FSI',p)['status']=='REVISION_REVIEW','revision')
    p['observations'].pop(0)
    try:normalize(x,'FSI',p)
    except ValueError:pass
    else:raise ValueError('incomplete coverage admitted')
    check(remote_quarter('2020-03-31')=='2020Q1' and remote_quarter('2020-04-01')=='2020Q2','explicit quarter boundaries')
    try:remote_quarter('2020-02-15')
    except ValueError:pass
    else:raise ValueError('ambiguous day admitted')
    print('BoC selftests: 6/6 PASS',flush=True)
def main():
    selftest();d,a=load();rows=[]
    for i,sid in SPECS.items():
        x=d['macro']['CAD'][i];r=x['external_sync_route'];v=r['stored_history_validation']
        check(('CAD',x['label']) not in a and x['source_series_id']==r['source_series_id']==sid and x['source_url']==r['source_url']==PAGE and URL in r['official_release_urls'] and x['unit']=='Saldo di opinione (punti percentuali)' and x['frequency']=='quarterly' and v['homogeneous_latest_vintage_verified'],'baseline mapping mismatch')
    try:
        with urlopen(URL,timeout=40) as f:
            u=urlparse(f.geturl());check(u.scheme=='https' and u.hostname=='www.bankofcanada.ca','unexpected redirect')
            raw=f.read(8_000_001);check(len(raw)<=8_000_000,'download limit')
        p=json.loads(raw)
    except Exception as e:
        rows=[dict(index=i,id=sid,status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None)) for i,sid in SPECS.items()]
    else:
        for i,sid in SPECS.items():
            x=d['macro']['CAD'][i];r=dict(index=i,id=sid,label=x['label'],source_sha256=digest(raw),source_url=URL)
            try:r.update(normalize(x,sid,p))
            except Exception as e:r.update(status='QUARANTINED',error=str(e) or type(e).__name__)
            rows.append(r)
    check(len(rows)==4 and digest(Path('baseline.html').read_bytes())==BASELINE,'baseline or result count mismatch')
    report=dict(summary=dict(Counter(r['status'] for r in rows)),observations_compared=sum(r.get('overlap',0) for r in rows),baseline_sha256=BASELINE,rows=rows,deployment=False)
    Path('boc-valet-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
