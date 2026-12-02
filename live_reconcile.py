"""P0.10i: live read-only reconciliation, never mutates the baseline."""
import csv, datetime as dt, gzip, hashlib, io, json, math, re, time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import urlopen, Request

BASELINE='6bf48cc5dfb1fe84330d917e5e487ce62e957471754c767a6a0fe21816cc062c'
FRED_IDS=set('PCEC96 NEWORDER DSPIC96 RRSFS PSAVERT CPILFESL CPIAUCSL PCEPILFE PCEPI ULCNFB JTSHIR JTSJOL JTSQUR PAYEMS OPHNFB CES0500000003 CCSA ICSA HOUST PERMIT HSN1F WALCL WRESBAL DGS30 DGS5 UNRATE CIVPART AMTMNO'.split())
DATASETS=set('prc_hicp_minr namq_10_gdp sts_inpr_m lfsi_emp_q ext_st_easitc namq_10_a10 jvs_q_r21 nasq_10_ki lfsi_sla_q sts_inppd_m namq_10_lp_ulc prc_hpi_q namq_10_a10_e bop_eu6_m sts_cobp_q sts_copr_m lc_lci_r2_q'.split())
TODAY=dt.datetime.now(dt.timezone.utc).date()
def check(ok,msg):
    if not ok: raise ValueError(msg)
def digest(b):return hashlib.sha256(b).hexdigest()
def load():
    raw=Path('baseline.html').read_bytes();check(digest(raw)==BASELINE,'baseline hash mismatch')
    tag='<script id="snapshot" type="application/json">'
    h=raw.decode();check(h.count(tag)==1,'snapshot ambiguous')
    a,post=h.split(tag,1)[1].split('</script>',1)
    d=json.loads(a);links=json.loads(re.search(r'const verifiedSharedSeries=(\[.*?\]);',post).group(1))
    return d, {(x['c'],x['label']) for x in links}
def map_candidates(d,aliases):
    fred=[];eu=[]
    for c,arr in d['macro'].items():
        for i,x in enumerate(arr):
            if (c,x['label']) in aliases:continue
            f=x.get('frequency');fid=x.get('fred_series_id')
            if fid in FRED_IDS and x.get('source_url')=='https://fred.stlouisfed.org/series/'+fid and not x.get('proxy') and f in ('daily','weekly','monthly','quarterly'):
                fred.append((c,i,fid,x))
            a=x.get('external_sync_route') or {};p=x.get('current_vintage_provenance') or {}
            if not isinstance(a,dict) or not isinstance(p,dict):continue
            k=a.get('dimension_key');ds=a.get('dataset')
            if not isinstance(k,str) or k!=p.get('dimension_key'):continue
            if ' ' in k:
                prefix,k=k.split(' ',1)
                if ds and ds!=prefix:continue
                ds=prefix
            if ds not in DATASETS:continue
            parts=k.split(',');geo={'EUR':'EA21','CHF':'CH'}.get(c)
            if not geo or parts[-1]!=geo or not all(re.fullmatch(r'[A-Za-z0-9_-]+',v) for v in parts):continue
            if (parts[0],f) not in [('M','monthly'),('Q','quarterly')]:continue
            if x.get('source_series_id')!=ds+' '+k or x.get('source_url')!=f'https://ec.europa.eu/eurostat/databrowser/view/{ds}/default/table?lang=en':continue
            if p.get('status')!='OFFICIAL_ARCHIVE_IMPORTED' or not re.fullmatch('[a-f0-9]{64}',p.get('file_sha256','')):continue
            eu.append((c,i,ds,k,x))
    n=Counter((r[2],r[3]) for r in eu);eu=[r for r in eu if n[r[2],r[3]]==1]
    check(len(fred)==28 and len({r[2] for r in fred})==28 and len(eu)==184,'candidate count mismatch')
    return fred,eu
def period(t,f):
    check(re.fullmatch(r'\d{4}-\d{2}(-\d{2})?',t),'bad date')
    v=dt.date.fromisoformat(t if len(t)==10 else t+'-01');check(v<=TODAY,'future date')
    if f in ('monthly','quarterly'):
        check(v.day==1,'noncanonical monthly date');return t[:7]
    check(len(t)==10,'day required');return t
def history(x):
    f=x['frequency'];ds=x['dates'];vs=x['values'];check(len(ds)==len(vs)>0,'length mismatch')
    ks=[period(t,f) for t in ds];check(ks==sorted(set(ks)),'unsorted or duplicate history')
    check(all(type(v) in (float,int) and math.isfinite(v) for v in vs),'bad values')
    check(period(x['last_date'],f)==ks[-1] and x['last_value']==vs[-1],'last metadata mismatch')
    return dict(zip(ks,vs))
def compare(x,b,flags=None):
    a=history(x);common=sorted(a.keys()&b.keys());check(len(common)>=5,'insufficient overlap')
    conflicts=[{'date':k,'local':a[k],'source':b[k]} for k in common if abs(a[k]-b[k])>1e-8]
    extra=sorted(k for k in b if k>max(a));backfill=sorted(k for k in b if k not in a and k<=max(a));missing=sorted(k for k in a if min(b)<=k<=max(b) and k not in b)
    changes=[]
    if flags is not None:
        old=(x.get('current_vintage_provenance') or {}).get('flags_by_period',{})
        old={k[:7]:v for k,v in old.items()}
        changes=[k for k in common if old.get(k,'')!=flags.get(k,'')]
    status='REVISION_REVIEW' if conflicts else 'MISSING_HISTORY_REVIEW' if missing else 'BACKFILL_REVIEW' if backfill else 'FLAG_REVIEW' if changes or (flags and any(k in flags for k in extra)) else 'APPEND_REVIEW' if extra else 'NO_NEW_DATA'
    suffix='-01' if x['frequency'] in ('monthly','quarterly') and len(x['dates'][-1])==10 else ''
    return dict(status=status,overlap=len(common),conflicts=conflicts,missing=missing,backfill_count=len(backfill),flag_changes=changes,source_latest=max(b),proposed=[{'date':k+suffix,'value':b[k]} for k in extra] if status=='APPEND_REVIEW' else [],metadata_revalidation_required=True,automatic_publication=False)
def fetch(url,host):
    with urlopen(Request(url,headers={'User-Agent':'FXQuant read-only reconciliation'}),timeout=25) as r:
        check(urlparse(r.geturl()).hostname==host,'unexpected redirect')
        b=r.read(30_000_001);check(len(b)<=30_000_000,'download limit');return b
def fred_parse(raw,fid,f):
    r=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')));check(r.fieldnames in (['observation_date',fid],['DATE',fid]),'CSV identity mismatch')
    b={};prev=None
    for row in r:
        check(None not in row,'extra CSV column');k=period(row[r.fieldnames[0]],f)
        check(prev is None or k>prev,'duplicate/unsorted remote period');prev=k
        v=row[fid];check(v is not None,'missing field')
        if v in ('','.'):continue
        n=float(v);check(math.isfinite(n),'nonfinite observation');b[k]=n
    return b
def eu_parse(raw,keys):
    if raw[:2]==b'\x1f\x8b':
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as z:raw=z.read(100_000_001)
    check(len(raw)<=100_000_000,'decompression limit')
    r=csv.reader(io.StringIO(raw.decode('utf-8-sig')),delimiter='\t');h=next(r)
    p=h[0].strip().split('\\');check(len(p)==2 and p[1]=='TIME_PERIOD','unexpected TSV header')
    dims=p[0].split(',');check(len(set(dims))==len(dims) and dims[0]=='freq' and dims[-1]=='geo','dimension schema invalid')
    dates=[t.strip() for t in h[1:]];check(len(dates)==len(set(dates)) and bool(dates),'duplicate or empty time header')
    out={}
    for row in r:
        if not row or row[0].strip() not in keys:continue
        k=row[0].strip();check(k not in out and len(row)==len(h) and len(k.split(','))==len(dims),'ambiguous or malformed matching row')
        out[k]=dict(zip(dates,[t.strip() for t in row[1:]]))
    return out
def eurostat_divisor(x):
    p=x.get('current_vintage_provenance') or {}; route=x.get('external_sync_route') or {}; sid=x.get('source_series_id',''); ds,sep,key=sid.partition(' ')
    if ds not in ('ext_st_easitc','bop_eu6_m'):return 1
    check(bool(sep) and p.get('status')=='OFFICIAL_ARCHIVE_IMPORTED','unverified scale provenance')
    check(all(k in (sid,key) for k in (p.get('dimension_key'),route.get('dimension_key'))),'scale key mismatch')
    check(x.get('source_url')==f'https://ec.europa.eu/eurostat/databrowser/view/{ds}/default/table?lang=en','scale source mismatch')
    parts=key.split(',')
    if ds=='ext_st_easitc' and len(parts)==6 and parts[0]=='M' and parts[2]=='TRD_VAL_SCA' and parts[-1]=='EA21' and x['unit']=='Miliardi EUR, SA':return 1000
    if ds=='bop_eu6_m' and len(parts)==9 and parts[0]=='M' and parts[1]=='MIO_EUR' and parts[4]=='SCA' and parts[-1]=='EA21' and x['unit']=='Miliardi EUR, SCA':return 1000
    raise ValueError('unapproved scale combination')
def eu_values(x,cells):
    divisor=eurostat_divisor(x)
    f=x['frequency'];a=history(x);months={int(k[5:7]) for k in a};start=None
    if f=='quarterly':
        if months<={1,4,7,10}:start=True
        elif months<={3,6,9,12}:start=False
        else:raise ValueError('inconsistent quarterly convention')
    b={};flags={}
    for k,v in cells.items():
        if not v or v.startswith(':'):continue
        if f=='quarterly':
            m=re.fullmatch(r'(\d{4})-Q([1-4])',k);check(m is not None,'quarterly period required')
            k=f'{m[1]}-{int(m[2])*3-(2 if start else 0):02}'
        else:check(re.fullmatch(r'\d{4}-\d{2}',k),'monthly period required')
        period(k,f);m=re.fullmatch(r'([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)(?:\s+([a-zA-Z ]+))?',v)
        check(m is not None,'malformed observation');n=float(m[1]);check(math.isfinite(n),'nonfinite observation');b[k]=n/divisor
        if m[2]:flags[k]=m[2].strip()
    return b,flags
FILTERED_DATASETS={'prc_hicp_minr':4,'sts_inpr_m':6}
def filtered_batches(dataset,keys):
    if dataset not in FILTERED_DATASETS:raise ValueError('dataset not approved for filtered query')
    groups=defaultdict(set)
    for key in keys:
        p=key.split(',')
        if len(p)!=FILTERED_DATASETS[dataset] or not all(re.fullmatch(r'[A-Za-z0-9_-]+',v) for v in p):raise ValueError('invalid series key')
        if p[0]!='M' or p[-1] not in ('EA21','CH'):raise ValueError('invalid frequency/geography')
        groups[tuple(p[:2]+p[3:])].add(p[2])
    for fixed,codes in sorted(groups.items()):
        values=sorted(codes)
        for i in range(0,len(values),30):
            chunk=values[i:i+30]
            key='.'.join([*fixed[:2],'+'.join(chunk),*fixed[2:]])
            expected={','.join([*fixed[:2],code,*fixed[2:]]) for code in chunk}
            url=f'https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/{dataset}/{key}?'+urlencode({'format':'TSV','compressed':'true'})
            yield url,expected
def filtered_results(dataset,keys,fetch,parse):
    out={};errors={}
    for url,expected in filtered_batches(dataset,keys):
        try:
            raw=fetch(url,'ec.europa.eu');parsed=parse(raw,expected)
            if not set(parsed)<=expected:raise ValueError('unexpected parsed key')
            for k in expected:
                if k in parsed:out[k]=(raw,parsed[k])
                else:errors[k]='exact filtered key missing'
        except Exception as e:
            for k in expected:errors[k]=str(e)
    return out,errors
def fred_download(x,fid,opener=urlopen,sleeper=time.sleep):
    # First attempt uses the same public CSV route as the successful connectivity probe.
    # Retry uses the full local observation range, not a short rolling window.
    local=history(x)
    first=min(local);first=first+'-01' if len(first)==7 else first
    end=TODAY.isoformat()
    base='https://fred.stlouisfed.org/graph/fredgraph.csv?'
    attempts=[(base+urlencode({'id':fid}),20,'FULL_CSV'),
              (base+urlencode({'id':fid,'cosd':first,'coed':end}),35,'BOUNDED_CSV')]
    failures=[]
    for url,timeout,mode in attempts:
        try:
            with opener(url,timeout=timeout) as response:
                check(urlparse(response.geturl()).scheme=='https' and urlparse(response.geturl()).hostname=='fred.stlouisfed.org','unexpected redirect')
                raw=response.read(5_000_001)
                check(len(raw)<=5_000_000,'FRED download limit')
            remote=fred_parse(raw,fid,x['frequency'])
            check(bool(remote),'empty FRED series')
            check(min(remote)<=min(local) and max(remote)>=max(local),'incomplete coverage of local history')
            return raw,remote,mode,failures
        except Exception as e:
            failures.append({'mode':mode,'error':str(e) or type(e).__name__})
            if len(failures)<len(attempts):sleeper(1)
    raise ValueError(json.dumps(failures,ensure_ascii=False))
def fred_row(candidate):
    c,i,fid,x=candidate
    row=dict(provider='FRED',currency=c,index=i,label=x['label'],identity=fid)
    try:
        raw,remote,mode,failures=fred_download(x,fid)
        row.update(source_sha256=digest(raw),acquisition_mode=mode,previous_attempts=failures)
        row.update(compare(x,remote))
    except Exception as e:
        row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
    return row
def fred_selftest():
    from unittest.mock import Mock
    x=dict(frequency='monthly',dates=['2020-0'+str(i) for i in range(1,6)],values=[1,2,3,4,5],last_date='2020-05',last_value=5)
    raw=b'observation_date,TEST\\n2020-01-01,1\\n2020-02-01,2\\n2020-03-01,3\\n2020-04-01,4\\n2020-05-01,5\\n'.replace(b'\\n',b'\n')
    def response(data):
        r=Mock();r.__enter__=Mock(return_value=r);r.__exit__=Mock(return_value=False)
        r.geturl.return_value='https://fred.stlouisfed.org/graph/fredgraph.csv?id=TEST'
        r.read.return_value=data
        return r
    sleep=lambda _:None
    op=Mock(return_value=response(raw))
    result=fred_download(x,'TEST',op,sleep)
    check(result[2]=='FULL_CSV' and len(result[1])==5 and op.call_count==1,'full route selftest')
    op=Mock(side_effect=[TimeoutError('timed out'),response(raw)])
    result=fred_download(x,'TEST',op,sleep)
    check(result[2]=='BOUNDED_CSV' and len(result[3])==1 and 'cosd=2020-01-01' in op.call_args.args[0],'fallback selftest')
    op=Mock(return_value=response(b'observation_date,TEST\n2020-03-01,3\n2020-05-01,5\n'))
    try:fred_download(x,'TEST',op,sleep)
    except ValueError as e:check('incomplete coverage' in str(e) and op.call_count==2,'coverage selftest')
    else:raise ValueError('incomplete FRED data incorrectly admitted')
    op=Mock(return_value=response(raw.replace(b'TEST',b'WRONG')))
    try:fred_download(x,'TEST',op,sleep)
    except ValueError as e:check('CSV identity mismatch' in str(e),'identity selftest')
    else:raise ValueError('wrong series incorrectly admitted')
    result=compare(x,fred_parse(raw,'TEST','monthly'))
    check(result['status']=='NO_NEW_DATA' and result['overlap']==5,'comparison selftest')
    print('FRED acquisition selftests: 5/5 PASS')
def main():
    d,aliases=load();fred,eu=map_candidates(d,aliases);rows=[]
    from concurrent.futures import ThreadPoolExecutor
    fred_selftest()
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows.extend(pool.map(fred_row,fred))
    groups=defaultdict(list)
    for r in eu:groups[r[2]].append(r)
    for ds,rs in groups.items():
        keys={r[3] for r in rs}
        if ds in FILTERED_DATASETS:
            data,errors=filtered_results(ds,keys,fetch,eu_parse)
            mode='FILTERED_SDMX'
        else:
            mode='FULL_TSV'
            try:
                raw=fetch(f'https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/{ds}?format=TSV&compressed=true','ec.europa.eu')
                parsed=eu_parse(raw,keys)
                data={k:(raw,v) for k,v in parsed.items()}
                errors={}
            except Exception as e:
                data={};errors={k:str(e) for k in keys}
        for c,i,ds,k,x in rs:
            row=dict(provider='Eurostat',currency=c,index=i,label=x['label'],identity=ds+' '+k,acquisition_mode=mode)
            try:
                check(k in data,errors.get(k,'exact key missing'))
                raw,cells=data[k];row.update(source_sha256=digest(raw))
                b,flags=eu_values(x,cells);row.update(compare(x,b,flags))
            except Exception as e:row.update(status='QUARANTINED',error=str(e))
            rows.append(row)
    check(digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    summary={p:dict(Counter(r['status'] for r in rows if r['provider']==p)) for p in ('FRED','Eurostat')}
    report=dict(baseline_sha256=BASELINE,run_utc=dt.datetime.now(dt.timezone.utc).isoformat(),summary=summary,rows=rows,deployment=False)
    Path('live-reconciliation.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps(summary,indent=2))
    if any(r['status']=='QUARANTINED' for r in rows):print('Quarantined series require manual review; no promotion.')
if __name__=='__main__':main()
