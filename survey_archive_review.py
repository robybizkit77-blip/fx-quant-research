"""P0.11p: official survey and leading-indicator archive probes, no publishing."""
import json,re,io,zipfile,csv,sys
from collections import Counter,defaultdict
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlparse
from live_reconcile import load,check,digest,BASELINE
GROUPS={'nyfed':('USD',[53,54,55]),'boj_survey':('JPY',[46,74,75,76]),'esri_leading':('JPY',[38,39,42])}
HOSTS={'nyfed':'www.newyorkfed.org','boj_survey':'www.boj.or.jp','esri_leading':'www.esri.cao.go.jp'}
def main():
    name=sys.argv[1];check(name in GROUPS,'unknown source');c,indices=GROUPS[name]
    d,a=load();groups=defaultdict(list);out=[];archives=[]
    for i in indices:
        x=d['macro'][c][i];p=x['current_vintage_provenance'];r=x['external_sync_route'];sid=x['source_series_id'];u=x['source_url']
        check((c,x['label']) not in a and not x.get('proxy') and r['source_series_id']==sid and r['source_url']==u,'identity mismatch')
        check(urlparse(u).scheme=='https' and urlparse(u).hostname==HOSTS[name],'source route mismatch')
        sha=p.get('file_sha256') or p.get('sha256') or p.get('source_file_sha256')
        check(re.fullmatch('[a-f0-9]{64}',sha or ''),'missing prior digest')
        if name=='nyfed':
            check(x['frequency']=='monthly' and x['unit']=='% a/a' and p['worksheet']=='Inflation expectations','SCE metadata mismatch')
            check(p['column']=='Median '+{53:'one',54:'three',55:'five'}[i]+'-year ahead expected inflation rate','SCE column mismatch')
        elif name=='boj_survey':
            check(x['frequency']=='quarterly' and p['source_file']=='survey04.csv' and u.endswith('/survey04.csv'),'survey metadata mismatch')
        else:
            check(x['frequency']=='monthly' and (u.endswith('/2609chouki-1.xlsx') or u.endswith('/shouhi2.xlsx')),'ESRI route mismatch')
        groups[u].append(dict(currency=c,index=i,id=sid,label=x['label'],local_count=len(x['dates']),prior_sha256=sha,automatic_publication=False,stored_column=p.get('column'),stored_definition=p.get('definition') or p.get('method')))
    blocked=False
    for u,g in groups.items():
        if blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in g);continue
        try:
            with urlopen(u,timeout=40) as f:
                end=urlparse(f.geturl());check(end.scheme=='https' and end.hostname==HOSTS[name],'unexpected redirect')
                raw=f.read(40_000_001);check(0<len(raw)<=40_000_000,'archive size')
            sha=digest(raw)
            if u.endswith('.xlsx'):
                from openpyxl import load_workbook
                with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(i.file_size for i in z.infolist())<=180_000_000,'archive expansion limit')
                w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
                try:
                    sheets=[dict(name=s.title,shape=[s.max_row,s.max_column],preview=[[str(v)[:220] if v is not None else None for v in row[:55]] for row in s.iter_rows(min_row=1,max_row=15,values_only=True)]) for s in w if name!='nyfed' or s.title=='Inflation expectations']
                    check(sheets,'expected sheet absent')
                finally:w.close()
                schema=dict(format='xlsx',sheets=sheets)
            else:
                for enc in ('utf-8-sig','cp932'):
                    try:t=raw.decode(enc);break
                    except UnicodeDecodeError:pass
                else:raise ValueError('unsupported encoding')
                check(not t.lstrip().lower().startswith(('<html','<!doctype')),'HTML instead of CSV')
                rows=list(csv.reader(io.StringIO(t)));schema=dict(format='csv',encoding=enc,row_count=len(rows),preview=[r[:65] for r in rows[:25]])
            archives.append(dict(url=u,sha256=sha,schema=schema))
            out.extend({**r,'source_sha256':sha,'status':'ARCHIVE_HASH_MATCH_SCHEMA_REVIEW' if sha==r['prior_sha256'] else 'ARCHIVE_CHANGED_SCHEMA_REVIEW','value_reconciliation_required':True} for r in g)
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e),'http_status':getattr(e,'code',None)} for r in g)
            if getattr(e,'code',None) in (403,429):blocked=True
    check(len(out)==len(indices) and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=0,local_observations_in_scope=sum(r['local_count'] for r in out),baseline_sha256=BASELINE,rows=out,archives=archives,deployment=False)
    Path(name+'-survey-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k not in ('rows','archives')},indent=2))
    print(json.dumps([{'id':r['id'],'status':r['status'],'error':r.get('error')} for r in out]))
if __name__=='__main__':main()
