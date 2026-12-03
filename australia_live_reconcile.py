"""Australian source validation, candidate only, pinned baseline, no publishing."""
import csv,datetime as dt,io,json,math,re,zipfile
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen
from urllib.error import HTTPError
from openpyxl import load_workbook
from live_reconcile import load,history,check,digest,BASELINE,TODAY,compare

def norm(x):return ' '.join(str(x).split())
def one(x):return x[0] if isinstance(x,list) and len(x)==1 else x if isinstance(x,str) else None

FREQUENCIES={'month':'monthly','monthly':'monthly','quarter':'quarterly','quarterly':'quarterly','week':'weekly','weekly':'weekly','day':'daily','daily':'daily'}
RBA_HEADER_ALIASES={'type':'series type','series type':'series type','series id':'series id','series identifier':'series id','frequency':'frequency','units':'unit','unit':'unit','title':'title','description':'description'}
def frequency(v):
    k=norm(v).casefold()
    check(k in FREQUENCIES,'unknown frequency: '+k)
    return FREQUENCIES[k]

def mapping(d,aliases):
    result=[]
    for i,x in enumerate(d['macro']['AUD']):
        if ('AUD',x['label']) in aliases:continue
        p=x.get('current_vintage_provenance');p=p if isinstance(p,dict) else {}
        rt=x.get('external_sync_route');rt=rt if isinstance(rt,dict) else {}
        u=x.get('source_url') or '';parsed=urlparse(u);f=x['frequency']
        row=dict(index=i,label=x['label'],frequency=f,local_unit=x['unit'])
        if parsed.hostname=='www.abs.gov.au':
            m=re.fullmatch(r'(/statistics/[a-z0-9/-]+)/([a-z]{3}(?:-quarter)?-\d{4})/([A-Za-z0-9_]+\.xlsx)',parsed.path)
            sid=one(p.get('source_series_ids') or p.get('source_series_id'))
            title=one(p.get('source_title') or p.get('definition'));unit=one(p.get('source_unit'));typ=p.get('source_series_type')
            scale=p.get('unit_transform',1);sha=p.get('sha256','')
            if title and ' | ' in title:
                parts=title.split(' | ')
                if len(parts)==3:title,typ,unit=parts
            if title and ';;' in title:title,typ=map(str.strip,title.rsplit(';;',1))
            if not sha and isinstance(p.get('source_files'),list) and len(p['source_files'])==1:sha=p['source_files'][0].get('sha256','')
            if p.get('derived') or p.get('transformation') not in (None,'none') or isinstance(p.get('source_series_ids'),list) and len(p['source_series_ids'])!=1:continue
            if parsed.scheme=='https' and not parsed.query and not parsed.fragment and m and sid and re.fullmatch(r'A\d+[A-Z]',sid) and title and unit and re.fullmatch('[a-f0-9]{64}',sha) and scale in (1,0.001) and p.get('status')=='CURRENT_ARCHIVE_NOT_POINT_IN_TIME' and f in ('monthly','quarterly'):
                result.append({**row,'provider':'ABS','url':'https://www.abs.gov.au'+m[1]+'/latest-release/'+m[3],'id':sid,'title':title,'unit':unit,'type':typ,'scale':scale})
        elif parsed.hostname=='www.rba.gov.au':
            base='https://www.rba.gov.au/statistics/tables/csv/'
            ids=p.get('source_series_ids') or [p.get('source_series_id') or rt.get('source_series_id')]
            if isinstance(ids,str):ids=[ids]
            if len(ids)!=1 or p.get('derived'):continue
            sid=ids[0];title=p.get('source_series_title') or p.get('source_title') or p.get('definition');unit=p.get('source_unit');typ=p.get('source_series_type');sha=p.get('sha256');archive=u.removeprefix(base)
            files=p.get('source_files') or []
            if not sha and len(files)==1 and files[0].get('file')==archive:sha=files[0].get('sha256')
            if re.fullmatch(r'[a-z]\d+(?:-\d+)?-data\.csv',archive) and u==base+archive and isinstance(sid,str) and re.fullmatch('[A-Z0-9]+',sid) and title and sha and re.fullmatch('[a-f0-9]{64}',sha) and typ and (unit,x['unit']) in [('Per cent','% YoY, SA'),('Per cent per annum','% annuo')] and f in ('monthly','quarterly','weekly','daily'):
                result.append({**row,'provider':'RBA','url':u,'id':sid,'title':title,'unit':unit,'type':typ,'scale':1})
    c=Counter((r['url'],r['id']) for r in result);result=[r for r in result if c[r['url'],r['id']]==1]
    check(Counter(r['provider'] for r in result)=={'ABS':68,'RBA':6},'candidate population mismatch')
    return result
def fetch(url):
    host=urlparse(url).hostname
    check(host in ('www.abs.gov.au','www.rba.gov.au'),'host invalid')
    with urlopen(url,timeout=45) as f:
        end=urlparse(f.geturl());check(end.scheme=='https' and end.hostname==host,'unexpected redirect')
        raw=f.read(40_000_001);check(len(raw)<=40_000_000,'download limit')
        return raw,f.geturl()
def abs_unpack(raw,ids):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(x.file_size for x in z.infolist())<=200_000_000,'expanded workbook limit')
    wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=True);out={}
    try:
        for ws in wb:
            if not re.fullmatch(r'Data\d+',ws.title,re.I):continue
            rows=ws.iter_rows(values_only=True);head=[next(rows) for _ in range(10)]
            labels={norm(r[0]).lower():i for i,r in enumerate(head)}
            check(all(k in labels for k in ('series id','unit','series type','frequency')),'missing workbook metadata')
            cols={i:s for i,s in enumerate(head[labels['series id']]) if s in ids}
            check(len(cols)==len(set(cols.values())),'duplicate ID in sheet')
            for i,s in cols.items():
                check(s not in out,'duplicate workbook ID')
                out[s]=dict(title=head[0][i],unit=head[labels['unit']][i],type=head[labels['series type']][i],frequency=head[labels['frequency']][i],rows=[])
            if not cols:continue
            for row in rows:
                if not any(v is not None for v in row):continue
                date=row[0];check(isinstance(date,(dt.date,dt.datetime)),'invalid workbook date')
                for i,s in cols.items():out[s]['rows'].append((date.strftime('%Y-%m'),row[i]))
        return out
    finally:wb.close()
def rba_unpack(raw,ids):
    rows=csv.reader(io.StringIO(raw.decode('utf-8-sig')));head={};first=None;observed=[]
    for i,row in enumerate(rows):
        if i>=30:raise ValueError('missing series ID row')
        if not row:continue
        if first is None:first=row
        label=norm(row[0]).casefold();observed.append(label[:100])
        k=RBA_HEADER_ALIASES.get(label)
        if k is not None:
            check(k not in head,'duplicate metadata');head[k]=row
        if k=='series id':break
    check(all(k in head for k in ('frequency','series type','series id','unit')),'missing RBA metadata; labels='+repr(observed))
    title=head.get('title') or head.get('description') or first;unit=head['unit'];out={};cols={}
    for sid in ids:
        matches=[i for i,v in enumerate(head['series id']) if v==sid]
        if len(matches)!=1:continue
        i=matches[0];cols[sid]=i;out[sid]=dict(title=title[i],unit=unit[i],type=head['series type'][i],frequency=head['frequency'][i],rows=[])
    for line,row in enumerate(rows,1):
        if not row or not any(v.strip() for v in row):continue
        # Ignore only explicitly labeled, non-observation note lines.
        # A numeric/data row is never silently padded or discarded.
        label=norm(row[0]).casefold()
        if label in ('notes','note','source','sources') or any(label.startswith(p) for p in ('note:','notes:','source:','sources:')):
            continue
        if not label and all(not v.strip() for v in row[1:]):continue
        # The bank may include empty future calendar placeholders.
        # Ignore only a syntactically valid future date with ALL data cells blank.
        try:date=dt.datetime.strptime(row[0].strip(),'%d/%m/%Y').date()
        except ValueError:date=None
        if date is not None and date>TODAY:
            check(all(not v.strip() for v in row[1:]),'future row contains data')
            continue
        for sid,i in cols.items():
            if len(row)<=i:
                # A missing trailing field is not an observation. Verify the date;
                # retain a flag so gaps during local coverage cannot pass.
                try:key(row[0],'daily')
                except ValueError as e:raise ValueError(str(e)+'; short row label='+repr(row[0][:100])+'; line='+str(line)) from e
                out[sid]['rows'].append((row[0],'TRAILING_FIELD_NOT_PROVIDED'))
            else:out[sid]['rows'].append((row[0],row[i]))
    return out
def key(date,f):
    v=None
    for fmt in ('%Y-%m-%d','%d/%m/%Y','%d-%b-%Y','%d-%b-%y','%Y-%m','%b-%Y','%b-%y'):
        try:v=dt.datetime.strptime(date.strip(),fmt).date();break
        except ValueError:pass
    check(v is not None and v<=TODAY,'invalid or future date')
    return v.strftime('%Y-%m') if f in ('monthly','quarterly') else v.isoformat()
def reconcile(x,r,p):
    def n(v):return norm(v) if r['provider']=='ABS' else norm(v).casefold()
    for k in ('title','unit'):
        check(n(p[k])==n(r[k]),k+' changed')
    check(frequency(p['frequency'])==frequency(r['frequency']),'frequency changed: '+repr(p['frequency']))
    if r['type']:check(n(p['type'])==n(r['type']),'adjustment type changed')
    check(n(p['type']).casefold() in ('original','seasonally adjusted','trend'),'unknown adjustment type')
    f=r['frequency'];a=history(x);b={};flags={};seen=set()
    for date,v in p['rows']:
        if v is None or str(v).strip() in ('','..','-','NA','N/A'):
            continue
        k=key(date,f);check(k not in seen,'duplicate observation');seen.add(k)
        try:value=float(v)
        except (ValueError,TypeError):flags[k]=str(v);continue
        check(math.isfinite(value),'nonfinite observation');b[k]=value*r['scale']
    check(b and min(b)<=min(a) and max(b)>=max(a),'incomplete source coverage')
    if f=='quarterly':check(len({int(k[5:7])%3 for k in list(a)+list(b)})==1,'quarter convention mismatch')
    out=compare(x,b);out['source_flags']={k:v for k,v in flags.items() if k>=min(a)}
    if out['source_flags'] or not r['type']:
        out['value_comparison_status']=out['status'];out['status']='METADATA_OR_FLAG_REVIEW';out['proposed']=[]
    if r['provider']=='ABS' and out.get('value_comparison_status',out['status'])=='REVISION_REVIEW':
        # Complete review-only record, including observations after the pinned baseline.
        # Never combine vintages automatically, particularly when an index is rebased.
        complete=not (set(a)-set(b)) and not out['source_flags']
        changes=[{'date':k,'old':a[k],'new':b[k]} for k in sorted(a.keys()&b.keys()) if abs(a[k]-b[k])>1e-8]
        append=[{'date':k,'value':b[k]} for k in sorted(b) if k>max(a)]
        out['revision_candidate']={'local_observations':len(a),'source_observations':len(b),
            'full_local_coverage':complete,'revisions':changes,'new_observations':append,
            'source_history':[[k,b[k]] for k in sorted(b)],'prior_history_sha256':digest(json.dumps(sorted(a.items()),separators=(',',':')).encode()),
            'reference_year_and_release_verification_required':True,'approved':False,'automatic_publication':False}
    out.update(source_adjustment_type=p['type'],release_date_verification_required=True,commercial_redistribution_verification_required=True,automatic_publication=False)
    return out
def selftest():
    check(frequency('Month')=='monthly' and frequency('Quarter')=='quarterly','ABS frequency aliases')
    check(frequency('Monthly')=='monthly' and frequency(' Quarterly ')=='quarterly','canonical aliases')
    try:frequency('Annual')
    except ValueError:pass
    else:raise ValueError('unsupported frequency admitted')
    raw=b'Title,Example\nFrequency,Monthly\nType,Original\nUnits,Per cent per annum\nSeries ID,ABC123\n30-Nov-2020,1.25\n'
    p=rba_unpack(raw,{'ABC123'});check(p['ABC123']['type']=='Original' and p['ABC123']['unit']=='Per cent per annum' and p['ABC123']['rows']==[('30-Nov-2020','1.25')],'RBA Type alias')
    try:rba_unpack(raw.replace(b'Type,Original\n',b''),{'ABC123'})
    except ValueError as e:check('missing RBA metadata' in str(e),'missing type rejection')
    else:raise ValueError('missing metadata admitted')
    try:rba_unpack(raw.replace(b'Type,Original\n',b'Type,Original\nSeries Type,Original\n'),{'ABC123'})
    except ValueError as e:check('duplicate metadata' in str(e),'duplicate rejection')
    else:raise ValueError('ambiguous metadata admitted')
    p=rba_unpack(raw+b'Notes: table definitions\n',{'ABC123'});check(len(p['ABC123']['rows'])==1,'explicit note footer')
    p=rba_unpack(raw+b'31-Dec-2020\n',{'ABC123'});check(p['ABC123']['rows'][-1]==('31-Dec-2020','TRAILING_FIELD_NOT_PROVIDED'),'short dated row explicitly missing')
    try:rba_unpack(raw+b'not-a-date\n',{'ABC123'})
    except ValueError as e:check('invalid or future date' in str(e),'short invalid row rejection')
    else:raise ValueError('invalid data row admitted')
    x=dict(frequency='monthly',dates=[f'2020-{i:02}' for i in range(1,7)],values=list(range(1,7)),last_date='2020-06',last_value=6)
    rr=dict(provider='ABS',frequency='monthly',title='Example',unit='Percent',type='Seasonally Adjusted',scale=1)
    pp=dict(title='Example',unit='Percent',type='Seasonally Adjusted',frequency='Month',rows=[(f'2020-{i:02}',i+1 if i==3 else i) for i in range(1,8)])
    rev=reconcile(x,rr,pp);check(rev['status']=='REVISION_REVIEW' and rev['revision_candidate']['full_local_coverage'] and rev['revision_candidate']['new_observations']==[{'date':'2020-07','value':7.0}] and not rev['revision_candidate']['approved'],'revision proposal including append')
    pp['rows'][2]=('2020-03','TRAILING_FIELD_NOT_PROVIDED')
    out=reconcile(x,rr,pp);check(out['status']=='METADATA_OR_FLAG_REVIEW' and '2020-03' in out['source_flags'] and not out['proposed'],'missing local observation never promoted')
    future=(TODAY+dt.timedelta(days=365)).strftime('%d/%m/%Y').encode()
    p=rba_unpack(raw+future+b'\n',{'ABC123'});check(len(p['ABC123']['rows'])==1,'empty future calendar placeholder')
    try:rba_unpack(raw+future+b',1.25\n',{'ABC123'})
    except ValueError as e:check('future row contains data' in str(e),'future observation rejected')
    else:raise ValueError('future data admitted')
    print('Australian metadata selftests: 13/13 PASS',flush=True)
def main():
    selftest();d,a=load();rs=mapping(d,a);groups=defaultdict(list);out=[];blocked=set()
    for r in rs:groups[r['url']].append(r)
    check(len(groups)==20,'archive count mismatch')
    print('Australian candidates',len(rs),'archives',len(groups),'local observations',sum(len(d['macro']['AUD'][r['index']]['dates']) for r in rs),flush=True)
    for url,rows in sorted(groups.items()):
        host=urlparse(url).hostname;provider=rows[0]['provider']
        if host in blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in rows);continue
        try:
            raw,final=fetch(url);sha=digest(raw);ids={r['id'] for r in rows}
            parsed=(abs_unpack if provider=='ABS' else rba_unpack)(raw,ids)
        except HTTPError as e:
            out.extend({**r,'status':'QUARANTINED','http_status':e.code,'error':str(e)} for r in rows)
            if e.code in (403,429):blocked.add(host)
            continue
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e) or type(e).__name__} for r in rows);continue
        for r in rows:
            row={**r,'source_sha256':sha,'final_url':final}
            try:
                check(r['id'] in parsed,'exact series ID missing');p=parsed[r['id']]
                row['source_metadata']={k:p[k] for k in ('title','unit','type','frequency')}
                row.update(reconcile(d['macro']['AUD'][r['index']],r,p))
            except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
            out.append(row)
        print(provider,Path(url).name,dict(Counter(r['status'] for r in out if r['url']==url)),flush=True)
        import time;time.sleep(2)
    check(len(out)==74 and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline mismatch')
    summary={p:dict(Counter(r['status'] for r in out if r['provider']==p)) for p in ('ABS','RBA')}
    report=dict(summary=summary,observations_compared=sum(r.get('overlap',0) for r in out),baseline_sha256=BASELINE,rows=out,deployment=False)
    Path('australia-live-reconciliation.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
