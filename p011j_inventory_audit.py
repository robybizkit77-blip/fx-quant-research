"""P0.11j. Offline engine/StatCan route audit; no network to blocked endpoints."""
import json,re,math,datetime as dt
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlparse,parse_qs
from live_reconcile import load,check,digest,BASELINE,TODAY
CAN=[0,4,5,19,20,24,25,26,27,28,30,40,41,42,43,44,45,50,*range(51,87),*range(211,228),*range(239,246)]
ENGINE_URL='https://github.com/robybizkit77-blip/global-macro-fx-quant/blob/main/live_data/sections/MACRO_SERIES.json'
FREQ={'M':'monthly','Q':'quarterly','D':'daily','W':'weekly','A':'annual'}
def key(t,f):
    check(isinstance(t,str),'date not a string')
    s=t.strip()
    if f=='quarterly':
        m=re.fullmatch(r'(\d{4})-?Q([1-4])',s)
        if m:return f'{m[1]}-Q{m[2]}'
    if f=='weekly' and re.fullmatch(r'\d{4}-W\d{2}',s):
        v=dt.date.fromisocalendar(int(s[:4]),int(s[-2:]),1);check(v<=TODAY,'future week')
        return s
    if re.fullmatch(r'\d{4}-\d{2}',s):v=dt.date.fromisoformat(s+'-01')
    elif re.fullmatch(r'\d{4}/\d{2}',s):v=dt.date.fromisoformat(s.replace('/','-')+'-01')
    elif re.fullmatch(r'\d{4}-\d{2}-\d{2}(?:T00:00:00Z| 00:00:00\+00:00)?',s):v=dt.date.fromisoformat(s[:10])
    else:
        v=None
        for fmt in ('%d %b %Y','%d/%m/%Y','%d-%b-%Y','%b-%y','%d-%b-%y'):
            try:v=dt.datetime.strptime(s,fmt).date();break
            except ValueError:pass
        check(v is not None,'unsupported date: '+s)
    check(v<=TODAY,'future date')
    if f=='quarterly':return f'{v.year}-Q{(v.month-1)//3+1}'
    if f=='monthly':return v.strftime('%Y-%m')
    if f=='annual':return str(v.year)
    if f=='weekly':
        y,w,_=v.isocalendar();return f'{y}-W{w:02}'
    check(f=='daily','unsupported frequency')
    return v.isoformat()
def series(x,f):
    ds=x['dates'];vs=x['values'];check(len(ds)==len(vs)>0,'shape mismatch')
    ks=[key(t,f) for t in ds]
    check(ks==sorted(set(ks)),'unsorted or duplicate period')
    check(all(type(v) in (float,int) and math.isfinite(v) for v in vs),'invalid value')
    check(key(x['last_date'],f)==ks[-1] and x['last_value']==vs[-1],'last metadata mismatch')
    return dict(zip(ks,vs))
def route_kind(e):
    u=e.get('source_url');sid=e.get('source_identity')
    if not u:return 'PRIMARY_NOT_EXPOSED'
    p=urlparse(u)
    if p.scheme!='https' or p.username or p.password:return 'ROUTE_REVIEW'
    if p.hostname=='fred.stlouisfed.org' and isinstance(sid,str) and p.path=='/series/'+sid:return 'FRED_EXACT'
    if p.hostname=='www.bankofcanada.ca' and isinstance(sid,str) and p.path=='/valet/observations/'+sid+'/json':return 'BOC_EXACT'
    if p.hostname=='data-api.ecb.europa.eu' and isinstance(sid,str) and p.path=='/service/data/'+sid.replace('.', '/',1):return 'ECB_EXACT'
    if p.hostname=='www.stat-search.boj.or.jp' and isinstance(sid,str):
        q=parse_qs(p.query)
        if q.get('code')==[sid] and len(q.get('db',[]))==1:return 'BOJ_EXACT'
    if p.hostname=='ec.europa.eu' and p.path.startswith('/eurostat/api/dissemination/statistics/1.0/data/') and all(k in parse_qs(p.query) for k in ('freq','geo')):return 'EUROSTAT_QUERY_REVIEW'
    if p.hostname in ('www.bankofengland.co.uk','www150.statcan.gc.ca','rbnz.govt.nz','www.rbnz.govt.nz'):return 'ACCESS_BLOCKED_REVIEW'
    return 'ARCHIVE_OR_METADATA_REVIEW'
def engine_audit(d,aliases):
    p=json.loads(Path('p011j_engine_extract.json').read_text())
    check(p['engine_repository']=='robybizkit77-blip/global-macro-fx-quant' and p['engine_blob_sha']=='48d40ec9fe56c3a9a9b034d8a9d378d942eb967a','engine extract identity mismatch')
    check(len(p['rows'])==p['requested']==84 and not p['missing'],'engine population mismatch')
    lookup=defaultdict(list)
    for c,arr in d['macro'].items():
        for i,x in enumerate(arr):
            if x.get('source_url')==ENGINE_URL and (c,x['label']) not in aliases and x.get('engine_series_id'):
                lookup[c,x['engine_series_id']].append((i,x))
    out=[]
    for e in p['rows']:
        c=e['currency'];eid=e['id'];matches=lookup[c,eid];check(len(matches)==1,'ambiguous baseline engine id')
        i,x=matches[0]
        row=dict(currency=c,index=i,label=x['label'],engine_id=eid,engine_blob_sha=p['engine_blob_sha'],source_identity=e.get('source_identity'),source_url=e.get('source_url'),route_kind=route_kind(e),local_unit=x['unit'],engine_unit=e.get('unit'),local_frequency=x['frequency'],engine_frequency=e.get('frequency'),automatic_publication=False,official_source_validation_required=True)
        try:
            a,b=series(x,x['frequency']),series(e,x['frequency']);common=sorted(set(a)&set(b));check(len(common)>=5,'insufficient overlap')
            diff=[dict(date=k,local=a[k],engine=b[k]) for k in common if abs(a[k]-b[k])>1e-8]
            same_meta=bool(x['unit']) and x['unit']==e.get('unit') and FREQ.get(e.get('frequency'))==x['frequency']
            row.update(overlap=len(common),conflicts=diff,missing_local_periods=len(set(a)-set(b)),new_engine_periods=len([k for k in b if k>max(a)]),exact_unit_and_frequency=same_meta,
                status='ENGINE_CONFLICT_REVIEW' if diff else 'ENGINE_METADATA_REVIEW' if not same_meta else 'ENGINE_PARTIAL_CONCORDANCE' if set(a)-set(b) else 'ENGINE_FULL_CONCORDANCE')
        except Exception as exc:row.update(status='ENGINE_FORMAT_REVIEW',error=str(exc))
        out.append(row)
    check(len({(r['currency'],r['index']) for r in out})==84,'duplicate engine row')
    return out
def canadian_audit(d,aliases):
    out=[]
    for i in CAN:
        x=d['macro']['CAD'][i];p=x.get('current_vintage_provenance') or {};r=x.get('external_sync_route') or {};u=x['source_url']
        check(('CAD',x['label']) not in aliases and urlparse(u).hostname=='www150.statcan.gc.ca','invalid candidate')
        table=None;m=re.search(r'pid=(\d{8})01(?:&|$)',u) or re.search(r'/(\d{8})-eng\.zip$',u)
        if m:table=m[1]
        vectors={v for v in (p.get('vector'),p.get('dimension_key'),r.get('source_series_id'),r.get('official_series_id'),x.get('source_series_id')) if isinstance(v,str) and re.fullmatch(r'v\d+',v)}
        dims=p.get('dimensions') or {};dimkey=p.get('dimension_key')
        check(len(vectors)<=1,'conflicting official vectors')
        transform=r.get('transform') or p.get('transformation') or p.get('method') or 'IDENTITY_REQUIRES_UNIT_REVIEW'
        sha=p.get('sha256') or p.get('archive_sha256') or p.get('file_sha256') or (x.get('archive_extension_v383') or {}).get('sha256')
        if sha:check(re.fullmatch(r'[a-f0-9]{64}',sha),'invalid archive digest')
        status='IDENTITY_REVIEW'
        vector=next(iter(vectors),None)
        if table and vector:status='VECTOR_MAPPED_ACCESS_BLOCKED'
        elif table and isinstance(dimkey,str) and dimkey.startswith(table+':') and dims.get('identifier_kind')=='dimension_key_not_official_vector' and dims.get('GEO')=='Canada' and r.get('source_series_id')==dimkey:status='DIMENSION_MAPPED_ACCESS_BLOCKED'
        elif r.get('status')=='official_static_archive':status='STATIC_ARCHIVE'
        out.append(dict(currency='CAD',index=i,label=x['label'],table=table,vector=vector,dimension_key=dimkey,dimensions=dims,source_url=u,source_archive_sha256=sha,transform=transform,unit=x['unit'],frequency=x['frequency'],observations=len(x['dates']),status=status,automatic_publication=False,unit_transform_verification_required=True))
    check(len(out)==78 and len({r['index'] for r in out})==78,'Canada population mismatch')
    return out
def selftest():
    check(key('2020Q3','quarterly')==key('2020-07-01','quarterly'),'quarter date')
    check(key('2020-01-01T00:00:00Z','monthly')=='2020-01','timestamp')
    check(key('2020-W01','weekly')==key('2020-01-01','weekly'),'ISO week')
    x=dict(dates=['2020-01','2020-02'],values=[1,2],last_date='2020-02',last_value=2)
    check(series(x,'monthly')=={'2020-01':1,'2020-02':2},'history')
    try:series({**x,'dates':['2020-01','2020-01'],'last_date':'2020-01'},'monthly')
    except ValueError:pass
    else:raise ValueError('duplicate period admitted')
    check(route_kind({'source_url':'https://fred.stlouisfed.org/series/INDPRO','source_identity':'INDPRO'})=='FRED_EXACT','exact route')
    check(route_kind({'source_url':'https://fred.stlouisfed.org/series/WRONG','source_identity':'INDPRO'})=='ARCHIVE_OR_METADATA_REVIEW','wrong route')
    print('Inventory selftests: 7/7 PASS')
def main():
    selftest();d,a=load();eng=engine_audit(d,a);can=canadian_audit(d,a)
    check(not ({(r['currency'],r['index']) for r in eng}&{(r['currency'],r['index']) for r in can}),'cross-group overlap')
    report=dict(summary={'engine':dict(Counter(r['status'] for r in eng)),'engine_routes':dict(Counter(r['route_kind'] for r in eng)),'canada':dict(Counter(r['status'] for r in can))},engine_observations_compared=sum(r.get('overlap',0) for r in eng),canada_observations_in_scope=sum(r['observations'] for r in can),official_observations_compared=0,baseline_sha256=BASELINE,engine_rows=eng,canada_rows=can,deployment=False)
    check(digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    Path('p011j-inventory-audit.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if not k.endswith('_rows')},indent=2))
if __name__=='__main__':main()
