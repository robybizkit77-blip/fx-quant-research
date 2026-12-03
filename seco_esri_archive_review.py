"""P0.11f: source archive identity and schema probe for SECO and ESRI.
Historical archive hash equality is not a new value reconciliation."""
import csv,io,json,re,sys,zipfile
from collections import Counter,defaultdict
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlparse
from urllib.error import HTTPError
from live_reconcile import load,check,digest,BASELINE
SECO='https://scheduler.swissdatas.ch/scheduled/ch-seco-gdp.csv'
PAGE='https://www.seco.admin.ch/en/gross-domestic-product'
ESRI='https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263/tables/'
CI='https://www.esri.cao.go.jp/jp/stat/di/1126ci.xlsx'
FILES={'gaku-jk2631.csv','ritu-jk2631.csv','ritu-jg2631.csv','1126ci.xlsx'}
def mapping(d,aliases,provider):
    rows=[]
    for c,arr in d['macro'].items():
        if c!=('CHF' if provider=='seco' else 'JPY'):continue
        for i,x in enumerate(arr):
            p=x.get('current_vintage_provenance')
            if not isinstance(p,dict) or (c,x['label']) in aliases:continue
            f=p.get('source_file');sid=p.get('source_series_id');sha=p.get('sha256');u=x.get('source_url')
            if provider=='seco' and f=='ch-seco-gdp.csv':
                check(u in (SECO,PAGE) and p.get('source_url')==PAGE and x['frequency']=='quarterly','SECO route mismatch')
                check(re.fullmatch(r'[a-z_]+/real/(csa|cssa)(:QoQ|:YoY)?',sid or ''),'SECO key mismatch')
                check(p.get('status')=='OFFICIAL_CURRENT_ARCHIVE_NOT_POINT_IN_TIME','SECO vintage mismatch')
                rt=x.get('external_sync_route')
                check(isinstance(rt,dict) and rt.get('source_series_id')==sid and rt.get('sha256')==sha,'SECO route provenance mismatch')
                url=SECO
            elif provider=='esri' and f in FILES:
                url=CI if f=='1126ci.xlsx' else ESRI+f
                check(u==p.get('source_url')==url and x['frequency']==('monthly' if f.endswith('.xlsx') else 'quarterly'),'ESRI route mismatch')
                check(isinstance(sid,str) and sid.startswith('ESRI_') and p.get('status')=='CURRENT_ARCHIVE_NOT_POINT_IN_TIME','ESRI identity mismatch')
            else:continue
            check(re.fullmatch('[a-f0-9]{64}',sha or ''),'archive hash missing')
            rows.append(dict(currency=c,index=i,label=x['label'],id=sid,url=url,prior_sha256=sha,frequency=x['frequency'],unit=x['unit'],local_count=len(x['dates']),transformation=p.get('transformation'),column=p.get('source_column_zero_based'),automatic_publication=False))
    check(len(rows)=={'seco':34,'esri':13}[provider],'candidate population mismatch')
    return rows
def acquire(url):
    host=urlparse(url).hostname
    check(host in ('scheduler.swissdatas.ch','www.esri.cao.go.jp'),'unapproved host')
    with urlopen(url,timeout=45) as f:
        end=urlparse(f.geturl());check(end.scheme=='https' and end.hostname==host,'unexpected redirect')
        raw=f.read(20_000_001);check(len(raw)<=20_000_000 and raw,'size or empty archive')
        return raw,f.geturl()
def inspect(raw,url):
    if url.endswith('.xlsx'):
        from openpyxl import load_workbook
        with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(i.file_size for i in z.infolist())<=120_000_000,'workbook expansion limit')
        w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
        try:
            return dict(format='xlsx',sheets=[dict(name=s.title,shape=[s.max_row,s.max_column],preview=[[str(v)[:120] if v is not None else None for v in r[:18]] for r in s.iter_rows(min_row=1,max_row=15,values_only=True)]) for s in w])
        finally:w.close()
    check(not raw.lstrip().lower().startswith((b'<html',b'<!doctype')),'HTML instead of CSV')
    for enc in ('utf-8-sig','cp932'):
        try:t=raw.decode(enc);break
        except UnicodeDecodeError:pass
    else:raise ValueError('unsupported encoding')
    sample=t[:16000]
    try:sep=csv.Sniffer().sniff(sample,delimiters=',;\t').delimiter
    except csv.Error:sep=','
    r=csv.reader(io.StringIO(t),delimiter=sep);preview=[]
    for i,row in enumerate(r):
        if i>=24:break
        preview.append([v[:200] for v in row[:35]])
    return dict(format='csv',encoding=enc,delimiter=sep,preview=preview)
def main():
    provider=sys.argv[1];check(provider in ('seco','esri'),'invalid provider')
    d,a=load();rs=mapping(d,a,provider);groups=defaultdict(list);out=[];archives=[];blocked=False
    for r in rs:groups[r['url']].append(r)
    print('candidate rows',len(rs),'local observations',sum(r['local_count'] for r in rs),'archives',len(groups),flush=True)
    for url,g in groups.items():
        if blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in g);continue
        try:
            raw,end=acquire(url);sha=digest(raw);diagnostic=inspect(raw,url)
            archives.append(dict(url=end,sha256=sha,bytes=len(raw),schema=diagnostic))
            for r in g:
                status='ARCHIVE_HASH_MATCH_SCHEMA_REVIEW' if sha==r['prior_sha256'] else 'ARCHIVE_CHANGED_SCHEMA_REVIEW'
                out.append({**r,'status':status,'source_sha256':sha,'value_reconciliation_required':True})
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e),'http_status':getattr(e,'code',None)} for r in g)
            if isinstance(e,HTTPError) and e.code in (403,429):blocked=True
    check(len(out)==len(rs) and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline mismatch')
    report=dict(provider=provider,summary=dict(Counter(r['status'] for r in out)),observations_compared=0,local_observations_in_scope=sum(r['local_count'] for r in rs),baseline_sha256=BASELINE,rows=out,archives=archives,deployment=False)
    Path(f'{provider}-archive-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k not in ('rows','archives')},indent=2))
if __name__=='__main__':main()
