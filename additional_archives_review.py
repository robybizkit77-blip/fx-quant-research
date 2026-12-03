"""P0.11h: review 32 distinct candidate series; no publication."""
import csv,io,json,re,math,datetime as dt,sys,zipfile
from pathlib import Path
from collections import Counter,defaultdict
from urllib.request import urlopen
from urllib.parse import urlparse
from live_reconcile import load,history,period,compare,check,digest,BASELINE,TODAY
GROUPS={
'hpi':('GBP',[27,208,209,210]),
'seco_exp':('CHF',[48,49]),
'fso_households':('CHF',list(range(161,172))),
'fso_cpi':('CHF',[36,37,38,39]),
'mof_yields':('JPY',[18,19]),
'jpy_trade_bop':('JPY',list(range(59,66))),
'jpy_wages':('JPY',[72,73])}
EXP='https://scheduler.swissdatas.ch/scheduled/ks-exp-seco.csv'
META='https://scheduler.swissdatas.ch/scheduled/ch-seco-ks-exp.json'
FSO='https://dam-api.bfs.admin.ch/hub/api/dam/assets/36813567/master'
HOSTS={'publicdata.landregistry.gov.uk','scheduler.swissdatas.ch','dam-api.bfs.admin.ch','www.mof.go.jp','www.customs.go.jp','www.e-stat.go.jp'}
def fetch(u):
    check(urlparse(u).scheme=='https' and urlparse(u).hostname in HOSTS,'unapproved source')
    with urlopen(u,timeout=45) as f:
        end=urlparse(f.geturl());check(end.scheme=='https' and end.hostname==urlparse(u).hostname,'unexpected redirect')
        raw=f.read(40_000_001);check(0<len(raw)<=40_000_000,'archive size')
        return raw
def rows_for(d,aliases,group):
    c,indices=GROUPS[group];out=[]
    for i in indices:
        x=d['macro'][c][i];p=x.get('current_vintage_provenance') or {};r=x.get('external_sync_route') or {};sid=x['source_series_id'];u=x['source_url']
        check((c,x['label']) not in aliases and not x.get('proxy'),'shared or proxy')
        sha=p.get('sha256') or p.get('file_sha256')
        if group=='hpi':
            check(p['area_code']=='K02000001' and sid=='UKHPI_K02000001_'+p['column'] and x['frequency']=='monthly' and r['source_url']==u,'HPI identity mismatch')
        elif group=='seco_exp':
            check(p['source_series_id']==r['source_series_id']==sid and p['statistic']=='interpolated median' and p['seasonal_adjustment']=='na' and x['unit']=='%' and x['frequency']=='monthly','SECO identity mismatch');u=EXP
        elif group=='fso_households':
            check(sid=='ust:'+p['dimension_key'] and p['dimension_key']==r['dimension_key'] and x['frequency']=='annual' and u==r['source_url']=='https://statistik.admin.ch/en/asset/36813567','FSO key mismatch');u=FSO
        elif group=='fso_cpi':
            v=p['archive_validation'];u=v['source_url'];sha=v['sha256']
            check(sid==r['source_series_id'] and x['frequency']=='monthly' and x['unit']=='% YoY' and v['file']=='su-e-05.02.66.xlsx','CPI provenance mismatch')
        elif group=='mof_yields':
            check(sid==r['source_series_id'] and sid in ('30Y','5Y') and x['frequency']=='daily' and x['unit']=='%' and r['source_url']==u,'yield identity mismatch')
        elif group=='jpy_trade_bop':
            check(sid==p['source_series_id'] and u==p['source_url'] and x['frequency']=='monthly','Japan trade identity mismatch')
        elif group=='jpy_wages':
            check(sid==r['source_series_id'] and u==r['source_url'] and p['source_file']=='hon-maikin-k-sisu.csv' and x['frequency']=='monthly','wages identity mismatch')
        check(sha is None and group=='mof_yields' or isinstance(sha,str) and re.fullmatch('[a-f0-9]{64}',sha),'archive hash missing')
        out.append(dict(currency=c,index=i,id=sid,label=x['label'],url=u,prior_sha256=sha,local_count=len(x['dates']),automatic_publication=False))
    return out
def numeric(v):
    n=float(v);check(math.isfinite(n),'nonfinite observation');return n
def csv_rows(raw):
    for enc in ('utf-8-sig','cp932'):
        try:t=raw.decode(enc);break
        except UnicodeDecodeError:pass
    else:raise ValueError('encoding unsupported')
    check(not t.lstrip().lower().startswith(('<html','<!doctype')),'HTML instead of CSV')
    try:sep=csv.Sniffer().sniff(t[:12000],delimiters=',;\t').delimiter
    except csv.Error:sep=','
    return list(csv.reader(io.StringIO(t),delimiter=sep))
def inspect(raw):
    if raw.startswith(b'PK'):
        from openpyxl import load_workbook
        with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(i.file_size for i in z.infolist())<=150_000_000,'workbook expansion limit')
        w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
        try:return dict(format='xlsx',sheets=[dict(name=s.title,shape=[s.max_row,s.max_column],preview=[[str(v)[:150] if v is not None else None for v in r[:18]] for r in s.iter_rows(min_row=1,max_row=15,values_only=True)]) for s in w])
        finally:w.close()
    rs=csv_rows(raw);return dict(format='csv',row_count=len(rs),preview=[r[:30] for r in rs[:24]])
def hpi(raw,p):
    rs=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    col=p['column'];check(rs.fieldnames and len(set(rs.fieldnames))==len(rs.fieldnames) and {'Date','Area_Code',col}<=set(rs.fieldnames),'HPI schema mismatch')
    b={};seen=set()
    for r in rs:
        if r['Area_Code']!=p['area_code']:continue
        check(None not in r,'invalid HPI row')
        t=r['Date'];v=None
        for fmt in ('%d/%m/%Y','%Y-%m-%d','%d-%m-%Y'):
            try:v=dt.datetime.strptime(t,fmt).date();break
            except ValueError:pass
        check(v is not None and v<=TODAY,'HPI date invalid')
        k=v.strftime('%Y-%m');check(k not in seen,'duplicate UK month');seen.add(k)
        if r[col] not in ('',None):b[k]=numeric(r[col])
    return b
def expectations(raw,sid,meta):
    check(meta['units']['type']['med']['en']=='Percent' and meta['labels']['type']['med']['en']=='Interpolated median' and meta['labels']['seas_adj']['na']['en']=='Not seasonally adjusted','SECO metadata mismatch')
    check(meta['labels']['structure'][sid]['en'] in ('Price outlook, 12 months, interpolated median','Price outlook, 5 years, interpolated median'),'SECO definition mismatch')
    rs=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    check(rs.fieldnames and set(rs.fieldnames)=={'type','structure','seas_adj','date','value'},'SECO CSV schema mismatch')
    b={}
    for r in rs:
        if (r['type'],r['structure'],r['seas_adj'])!=('med',sid,'na'):continue
        k=period(r['date'],'monthly');check(k not in b,'duplicate month')
        b[k]=numeric(r['value'])
    return b
def yields(raw,sid):
    rs=csv_rows(raw);hits=[(i,r) for i,r in enumerate(rs[:12]) if sid in r and 'Date' in r]
    check(len(hits)==1,'yield header not uniquely identified')
    i,h=hits[0];check(h.count(sid)==h.count('Date')==1,'duplicate header')
    c=h.index(sid);dc=h.index('Date');b={};seen=set()
    for r in rs[i+1:]:
        if not r or not any(v.strip() for v in r):continue
        check(len(r)>max(c,dc),'short yield row')
        t=r[dc].strip();d=None
        for fmt in ('%Y/%m/%d','%Y-%m-%d','%m/%d/%Y'):
            try:d=dt.datetime.strptime(t,fmt).date();break
            except ValueError:pass
        check(d is not None and d<=TODAY,'unrecognized yield date '+t)
        k=d.isoformat();check(k not in seen,'duplicate day');seen.add(k)
        if r[c].strip() not in ('','-','--','N/A'):b[k]=numeric(r[c])
    return b
def main():
    name=sys.argv[1];check(name in GROUPS,'unknown group')
    d,a=load();rs=rows_for(d,a,name);groups=defaultdict(list);out=[];archives=[];blocked=False
    for r in rs:groups[r['url']].append(r)
    print(name,'candidates',len(rs),'local observations',sum(r['local_count'] for r in rs),flush=True)
    for u,g in groups.items():
        if blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in g);continue
        try:
            raw=fetch(u);sha=digest(raw);schema=inspect(raw)
            archives.append(dict(url=u,sha256=sha,schema=schema))
            meta=json.loads(fetch(META)) if name=='seco_exp' else None
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e),'http_status':getattr(e,'code',None)} for r in g)
            if getattr(e,'code',None) in (403,429):blocked=True
            continue
        for r in g:
            x=d['macro'][r['currency']][r['index']];p=x['current_vintage_provenance']
            row={**r,'source_sha256':sha,'archive_hash_matches':sha==r['prior_sha256']}
            try:
                if name in ('hpi','seco_exp','mof_yields'):
                    b=hpi(raw,p) if name=='hpi' else expectations(raw,r['id'],meta) if name=='seco_exp' else yields(raw,r['id'])
                    a=history(x);check(set(a)<=set(b),'incomplete source coverage')
                    row.update(compare(x,b))
                else:row.update(status='ARCHIVE_HASH_MATCH_SCHEMA_REVIEW' if row['archive_hash_matches'] else 'ARCHIVE_CHANGED_SCHEMA_REVIEW',value_reconciliation_required=True)
            except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
            out.append(row)
    check(len(out)==len(rs) and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline mismatch')
    report=dict(provider=name,summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),baseline_sha256=BASELINE,rows=out,archives=archives,deployment=False)
    Path(f'{name}-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k not in ('rows','archives')},indent=2))
if __name__=='__main__':main()
