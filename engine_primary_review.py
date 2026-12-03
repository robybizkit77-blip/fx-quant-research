"""P0.11k: reconcile 36 exact engine-derived primary routes, read-only."""
import csv,io,json,math,re,sys,time,datetime as dt
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse,parse_qs,urlencode
from urllib.request import urlopen
from urllib.error import HTTPError
from live_reconcile import load,check,digest,BASELINE,TODAY
from p011j_inventory_audit import engine_audit, key
COUNTS={'FRED_EXACT':6,'ECB_EXACT':4,'BOJ_EXACT':6,'BOC_EXACT':8,'EUROSTAT_QUERY_REVIEW':12}
HOSTS={'FRED_EXACT':'fred.stlouisfed.org','ECB_EXACT':'data-api.ecb.europa.eu','BOJ_EXACT':'www.stat-search.boj.or.jp','BOC_EXACT':'www.bankofcanada.ca','EUROSTAT_QUERY_REVIEW':'ec.europa.eu'}
def date_key(t,f,weekly_iso=False):
    if f=='weekly' and not weekly_iso:
        check(re.fullmatch(r'\d{4}-\d{2}-\d{2}',t),'weekly date convention mismatch')
        d=dt.date.fromisoformat(t);check(d<=TODAY,'future observation');return t
    k=key(t,f)
    if f=='quarterly':
        y,q=k.split('-Q');check((int(y),int(q))<=(TODAY.year,(TODAY.month-1)//3+1),'future quarter')
    return k
def local(x):
    f=x['frequency'];iso=f=='weekly' and all(re.fullmatch(r'\d{4}-W\d{2}',v) for v in x['dates'])
    ks=[date_key(t,f,iso) for t in x['dates']]
    check(len(ks)==len(x['values'])>0 and ks==sorted(set(ks)),'local shape mismatch')
    check(all(type(v) in (float,int) and math.isfinite(v) for v in x['values']),'invalid local values')
    check(date_key(x['last_date'],f,iso)==ks[-1] and x['last_value']==x['values'][-1],'last metadata mismatch')
    return dict(zip(ks,x['values'])),iso
def add(b,seen,k,v):
    check(k not in seen,'duplicate observation');seen.add(k)
    if v in (None,'','.','-','..','NA','N/A'):return
    check(type(v) in (str,int,float),'invalid cell')
    n=float(v);check(math.isfinite(n),'nonfinite observation');b[k]=n
def fetch(u,host):
    p=urlparse(u);check(p.scheme=='https' and p.hostname==host and not p.username and not p.password,'unapproved route')
    with urlopen(u,timeout=35) as f:
        p=urlparse(f.geturl());check(p.scheme=='https' and p.hostname==host,'unexpected redirect')
        raw=f.read(15_000_001);check(0<len(raw)<=15_000_000,'download limit');return raw,f.geturl()
def parse_fred(raw,sid,f,iso):
    rd=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    check(rd.fieldnames in (['observation_date',sid],['DATE',sid]),'FRED identity mismatch')
    b={};seen=set()
    for r in rd:
        check(None not in r and r[sid] is not None,'malformed FRED row')
        add(b,seen,date_key(r[rd.fieldnames[0]],f,iso),r[sid])
    return b,{},{}
def parse_ecb(raw,sid,f,iso):
    rd=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    check(rd.fieldnames and len(set(rd.fieldnames))==len(rd.fieldnames) and {'KEY','TIME_PERIOD','OBS_VALUE','OBS_STATUS','OBS_CONF'}<=set(rd.fieldnames),'ECB schema mismatch')
    b={};seen=set();flags={};units=set();titles=set()
    for r in rd:
        check(None not in r and r['KEY']==sid,'ECB identity mismatch')
        k=date_key(r['TIME_PERIOD'],f,iso);add(b,seen,k,r['OBS_VALUE'])
        if r['OBS_STATUS']!='A' or r['OBS_CONF']!='F':flags[k]=[r['OBS_STATUS'],r['OBS_CONF']]
        if r.get('UNIT'):units.add(r['UNIT'])
        if r.get('TITLE'):titles.add(r['TITLE'])
    return b,flags,dict(units=sorted(units),titles=sorted(titles))
def parse_boj(raw,sid,f,iso):
    q=json.loads(raw);check(q.get('STATUS')==200 and q.get('NEXTPOSITION') is None,'BoJ API error or pagination')
    records=q['RESULTSET'];check(len(records)==1 and records[0]['SERIES_CODE']==sid,'BoJ identity mismatch')
    v=records[0];check(v['FREQUENCY']==f.upper(),'BoJ frequency mismatch')
    upd=dt.datetime.strptime(str(v['LAST_UPDATE']),'%Y%m%d').date();check(upd<=TODAY,'future update')
    vals=v['VALUES'];dates=vals['SURVEY_DATES'];numbers=vals['VALUES'];check(len(dates)==len(numbers)>0,'BoJ shape mismatch')
    b={};seen=set()
    for t,n in zip(dates,numbers):
        t=str(t);check(re.fullmatch(r'\d{6}',t),'invalid BoJ period')
        m=int(t[4:])
        if f=='quarterly':
            check(1<=m<=4,'invalid quarter');k=date_key(f'{t[:4]}Q{m}',f,iso)
        else:k=date_key(f'{t[:4]}-{m:02}',f,iso)
        add(b,seen,k,n)
    return b,{}, {k:t for k,t in v.items() if k!='VALUES'}
def parse_boc(raw,sid,f,iso):
    p=json.loads(raw);detail=p.get('seriesDetail');check(isinstance(detail,dict) and set(detail)=={sid},'Valet identity mismatch')
    meta=detail[sid];check(meta.get('label') and meta.get('description'),'Valet metadata missing')
    b={};seen=set();flags={};styles=set()
    for row in p['observations']:
        check(sid in row,'missing Valet series');t=row['d']
        if f=='quarterly' and not re.fullmatch(r'\d{4}Q[1-4]',t):
            import calendar
            v=dt.date.fromisoformat(t);check((v.month in (1,4,7,10) and v.day==1) or (v.month in (3,6,9,12) and v.day==calendar.monthrange(v.year,v.month)[1]),'non-quarter boundary')
            styles.add('start' if v.day==1 else 'end')
        elif f=='quarterly':styles.add('marker')
        k=date_key(t,f,iso);cell=row[sid];check(isinstance(cell,dict),'invalid Valet cell')
        add(b,seen,k,cell.get('v'))
        extra={k:v for k,v in cell.items() if k!='v'}
        if extra:flags[k]=extra
    check(len(styles)<=1,'mixed quarter convention')
    return b,flags,meta
def category_indices(dim):
    v=dim['category']['index']
    if isinstance(v,list):return {str(k):i for i,k in enumerate(v)}
    check(isinstance(v,dict),'category index mismatch');return v
def parse_eurostat(raw,url,f,iso):
    p=json.loads(raw);dims=p['id'];sizes=p['size'];check(len(dims)==len(sizes) and len(dims)==len(set(dims)) and 'time' in dims,'JSON-stat dimensions')
    q=parse_qs(urlparse(url).query)
    indices={}
    for d,n in zip(dims,sizes):
        idx=category_indices(p['dimension'][d]);check(len(idx)==n and sorted(idx.values())==list(range(n)),'category size mismatch')
        if d!='time':
            check(n==1,'query returned multiple series: '+d)
            if d in q:check(list(idx)==q[d],'dimension mismatch: '+d)
            else:check(d=='unit','unrequested dimension: '+d)
        indices[d]=idx
    check(all(k in dims for k in q if k not in ('lang','sinceTimePeriod','untilTimePeriod')),'query dimension absent')
    vals=p['value'];statuses=p.get('status') or {};b={};seen=set();flags={}
    for t,i in indices['time'].items():
        v=vals[i] if isinstance(vals,list) else vals.get(str(i))
        k=date_key(t,f,iso);add(b,seen,k,v)
        flag=statuses[i] if isinstance(statuses,list) and i<len(statuses) else statuses.get(str(i)) if isinstance(statuses,dict) else None
        if flag:flags[k]=flag
    return b,flags,dict(dimensions={d:list(v) for d,v in indices.items() if d!='time'},updated=p.get('updated'),label=p.get('label'))
def source_url(r,x,a):
    kind=r['route_kind'];sid=r.get('source_identity');u=r['source_url'];p=urlparse(u);q=parse_qs(p.query);f=x['frequency']
    first=min(a)
    if kind=='FRED_EXACT':
        check(p.path=='/series/'+sid,'FRED route mismatch')
        return 'https://fred.stlouisfed.org/graph/fredgraph.csv?'+urlencode({'id':sid,'cosd':first+'-01' if len(first)==7 else first,'coed':TODAY.isoformat()})
    if kind=='ECB_EXACT':
        check(p.path=='/service/data/'+sid.replace('.', '/',1),'ECB route mismatch')
        return p.scheme+'://'+p.hostname+p.path+'?'+urlencode({'format':'csvdata','startPeriod':first})
    if kind=='BOJ_EXACT':
        check(q.get('code')==[sid] and len(q.get('db',[]))==1,'BoJ route mismatch')
        return p.scheme+'://'+p.hostname+p.path+'?'+urlencode({'format':'json','lang':'en','db':q['db'][0],'code':sid})
    if kind=='BOC_EXACT':
        check(p.path=='/valet/observations/'+sid+'/json','Valet route mismatch')
        start=first[:4]+'-01-01' if f=='quarterly' else first+'-01' if len(first)==7 else first
        return p.scheme+'://'+p.hostname+p.path+'?'+urlencode({'start_date':start})
    check(kind=='EUROSTAT_QUERY_REVIEW' and p.path.startswith('/eurostat/api/dissemination/statistics/1.0/data/'),'Eurostat route mismatch')
    q.pop('sinceTimePeriod',None);q.pop('untilTimePeriod',None)
    q['sinceTimePeriod']=[first];return p.scheme+'://'+p.hostname+p.path+'?'+urlencode(q,doseq=True)
def comparison(a,b,flags,meta_ok):
    check(b,'empty source history');common=sorted(set(a)&set(b));check(len(common)>=5,'insufficient overlap')
    missing=sorted(set(a)-set(b))
    conflicts=[dict(date=k,local=a[k],source=b[k]) for k in common if abs(a[k]-b[k])>1e-8]
    newer=sorted(k for k in b if k>max(a));older=sorted(k for k in b if k<=max(a) and k not in a)
    relevant={k:v for k,v in flags.items() if k>=min(a)}
    status='REVISION_REVIEW' if conflicts else 'INCOMPLETE_HISTORY_REVIEW' if missing else 'METADATA_REVIEW' if not meta_ok else 'FLAG_REVIEW' if relevant else 'BACKFILL_REVIEW' if older else 'APPEND_REVIEW' if newer else 'NO_NEW_DATA'
    return dict(status=status,overlap=len(common),full_local_coverage=not missing,conflicts=conflicts,missing=missing,backfill_count=len(older),new_count=len(newer),source_flags=relevant,source_latest=max(b),proposed=[dict(date=k,value=b[k]) for k in newer] if status=='APPEND_REVIEW' else [],numeric_concordance=not conflicts and not missing,source_definition_and_release_verification_required=True,automatic_publication=False)
def selftest():
    b,_,_=parse_fred(b'observation_date,X\n2020-01-01,3\n2020-02-01,.\n','X','monthly',False);check(b=={'2020-01':3},'FRED')
    b,_,_=parse_ecb(b'KEY,TIME_PERIOD,OBS_VALUE,OBS_STATUS,OBS_CONF\nX,2020-W01,1,A,F\n','X','weekly',True);check(b=={'2020-W01':1},'ECB week')
    p=dict(id=['freq','geo','time'],size=[1,1,2],dimension={'freq':{'category':{'index':{'M':0}}},'geo':{'category':{'index':{'EA21':0}}},'time':{'category':{'index':{'2020-01':0,'2020-02':1}}}},value={'0':1,'1':2},status={'1':'p'})
    b,f,m=parse_eurostat(json.dumps(p).encode(),'https://ec.europa.eu/example?freq=M&geo=EA21','monthly',False)
    check(b=={'2020-01':1,'2020-02':2} and f=={'2020-02':'p'},'Eurostat')
    try:parse_eurostat(json.dumps(p).encode(),'https://ec.europa.eu/example?freq=M&geo=EA','monthly',False)
    except ValueError:pass
    else:raise ValueError('wrong geography admitted')
    a={f'2020-{i:02}':i for i in range(1,7)}
    check(comparison(a,a,{},True)['status']=='NO_NEW_DATA','unchanged')
    check(comparison(a,a,{},False)['status']=='METADATA_REVIEW','missing metadata')
    check(comparison(a,{**a,'2020-01':9},{},True)['status']=='REVISION_REVIEW','revision')
    check(comparison(a,{k:v for k,v in a.items() if k!='2020-01'},{},True)['status']=='INCOMPLETE_HISTORY_REVIEW','missing history')
    check(comparison(a,{**a,'2020-07':7},{},True)['status']=='APPEND_REVIEW','append')
    check(comparison(a,a,{'2020-06':'p'},True)['status']=='FLAG_REVIEW','flag')
    print('Primary route selftests: 10/10 PASS',flush=True)
def main():
    selftest();kind=sys.argv[1];check(kind in COUNTS,'unknown provider')
    d,aliases=load();rs=[r for r in engine_audit(d,aliases) if r['route_kind']==kind]
    check(len(rs)==COUNTS[kind],'candidate population mismatch')
    out=[];blocked=False
    for r in rs:
        row={k:r[k] for k in ('currency','index','label','engine_id','source_identity','source_url','local_unit','local_frequency','route_kind')}
        row['automatic_publication']=False
        if blocked:
            out.append({**row,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'});continue
        try:
            x=d['macro'][r['currency']][r['index']];a,iso=local(x);u=source_url(r,x,a)
            raw,end=fetch(u,HOSTS[kind]);row.update(acquisition_url=end,source_sha256=digest(raw))
            parser={'FRED_EXACT':parse_fred,'ECB_EXACT':parse_ecb,'BOJ_EXACT':parse_boj,'BOC_EXACT':parse_boc,'EUROSTAT_QUERY_REVIEW':parse_eurostat}[kind]
            b,flags,meta=parser(raw,u if kind=='EUROSTAT_QUERY_REVIEW' else r['source_identity'],x['frequency'],iso)
            row['source_metadata']=meta;row.update(comparison(a,b,flags,r.get('exact_unit_and_frequency',False)))
        except HTTPError as e:
            row.update(status='QUARANTINED',error=str(e),http_status=e.code)
            if e.code in (403,429):blocked=True
        except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
        out.append(row)
        if not blocked:time.sleep(2)
    check(len(out)==COUNTS[kind] and digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(provider=kind,summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),full_numeric_concordance=sum(r.get('numeric_concordance',False) for r in out),baseline_sha256=BASELINE,rows=out,deployment=False)
    Path(kind+'-primary-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{'id':r['engine_id'],'status':r['status'],'error':r.get('error')} for r in out],ensure_ascii=False),flush=True)
if __name__=='__main__':main()
