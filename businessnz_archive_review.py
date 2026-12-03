"""BusinessNZ: exact stored workbook/sheet routes, inspect actual archive headers before replay."""
import json,re,sys,datetime as dt
from collections import Counter,defaultdict
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlparse
from live_reconcile import load,check,digest,BASELINE
SPECS={44:('BNZ_PMI_SA','PMI-Time-Series-Data.xls','Seasonally Adjusted'),45:('BNZ_PMI_ORDERS_SA','PMI-Time-Series-Data.xls','Seasonally Adjusted'),46:('BNZ_PSI_SA','PSI-Time-Series-Data.xls','PSI Seasonally Adjusted'),47:('BNZ_PSI_ORDERS_SA','PSI-Time-Series-Data.xls','PSI Seasonally Adjusted'),48:('BNZ_PCI_GDP_SA','PCI-Time-Series-Data.xls','Combined Seasonally Adjusted')}
def main():
    import xlrd
    d,a=load();groups=defaultdict(list);out=[];archives=[]
    for i,(sid,file,sheet) in SPECS.items():
        x=d['macro']['NZD'][i];p=x['current_vintage_provenance'];r=x['external_sync_route'];u=r['archive_url']
        check(('NZD',x['label']) not in a and x['source_series_id']==p['source_series_id']==r['source_series_id']==sid and x['unit']=='Punti indice' and x['frequency']=='monthly','identity mismatch')
        check(p['file']==file and p['sheet']==sheet and p['status']=='OFFICIAL_ARCHIVE_USER_SUPPLIED_NOT_PIT','provenance mismatch')
        v=urlparse(u);check(v.scheme=='https' and v.hostname=='businessnz.org.nz' and v.path.endswith('/'+file),'archive route mismatch')
        groups[u].append(dict(index=i,currency='NZD',id=sid,label=x['label'],sheet=sheet,local_count=len(x['dates']),automatic_publication=False))
    blocked=False
    for u,g in groups.items():
        if blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in g);continue
        try:
            with urlopen(u,timeout=40) as f:
                end=urlparse(f.geturl());check(end.scheme=='https' and end.hostname in ('businessnz.org.nz','www.businessnz.org.nz'),'unexpected redirect');raw=f.read(12_000_001)
            check(0<len(raw)<=12_000_000 and raw.startswith(bytes.fromhex('d0cf11e0a1b11ae1')),'not a valid legacy XLS archive')
            w=xlrd.open_workbook(file_contents=raw,on_demand=True);sha=digest(raw);archives.append(dict(url=u,sha256=sha,bytes=len(raw),sheets=w.sheet_names()))
            try:
                for r in g:
                    row={**r,'source_sha256':sha}
                    try:
                        s=w.sheet_by_name(r['sheet']);check(s.nrows<=10000 and s.ncols<=200,'worksheet bounds')
                        # Inspect actual column names and the first rows with date values.
                        row.update(status='ARCHIVE_SCHEMA_REVIEW',shape=[s.nrows,s.ncols],datemode=w.datemode,preview=[s.row_values(j)[:25] for j in range(min(s.nrows,22))],commercial_redistribution_verified=False)
                    except Exception as e:row.update(status='QUARANTINED',error=str(e))
                    out.append(row)
            finally:w.release_resources()
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e),'http_status':getattr(e,'code',None)} for r in g)
            if getattr(e,'code',None) in (403,429):blocked=True
    check(len(out)==5 and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=0,local_observations_in_scope=sum(r['local_count'] for r in out),baseline_sha256=BASELINE,rows=out,archives=archives,deployment=False)
    Path('businessnz-archive-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k not in ('rows','archives')},indent=2))
    print(json.dumps([{'id':r['id'],'status':r['status'],'error':r.get('error')} for r in out]))
if __name__=='__main__':main()
