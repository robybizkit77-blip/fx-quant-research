"""KOF exact public API keys and actual XLSX schema probe. Review only."""
import json,re,io,zipfile,datetime as dt
from collections import Counter
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlparse,urlencode
from live_reconcile import load,check,digest,BASELINE,history,period,compare
import math
SPECS={33:'ch.kof.barometer',34:'ch.kof.ie.retro.ch_total.ind.d11',35:'ch.kof.ie.retro.ch_total.exp.d11',83:'ch.kof.ie.retro.ch_total.ass.d11'}
def main():
    from openpyxl import load_workbook
    d,a=load();rs=[]
    for i,sid in SPECS.items():
        x=d['macro']['CHF'][i];p=x['current_vintage_provenance'];r=x['external_sync_route']
        check(('CHF',x['label']) not in a and not x.get('proxy'),'shared or proxy')
        if i==33:
            v=p['archive_validation'];check(v['source_url']=='https://tsdb-api.kof.ethz.ch/v2/ts?access_type=public&keys=ch.kof.barometer&mime=xlsx' and x['frequency']=='monthly' and x['unit']=='Punti indice','barometer provenance mismatch')
            oldsha=v['sha256']
        else:
            check(p['source_series_id']==r['source_series_id']==sid and p['sha256']==r['sha256'] and x['frequency']=='quarterly' and p['transformation']=='none','employment identity mismatch')
            check(x['unit']==('Punti indice' if i==34 else 'Saldo %'),'unit mismatch');oldsha=p['sha256']
        check(re.fullmatch('[a-f0-9]{64}',oldsha),'missing prior digest')
        rs.append(dict(currency='CHF',index=i,id=sid,label=x['label'],local_count=len(x['dates']),prior_sha256=oldsha,automatic_publication=False))
    out=[];archives=[]
    # Separate barometer and employment family: do not infer permissions or circumvent denial.
    for family in ([rs[0]],rs[1:]):
        if any(r.get('http_status') in (403,429) for r in out):
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in family);continue
        u='https://tsdb-api.kof.ethz.ch/v2/ts?'+urlencode({'access_type':'public','keys':','.join(r['id'] for r in family),'mime':'xlsx'})
        try:
            with urlopen(u,timeout=35) as f:
                p=urlparse(f.geturl());check(p.scheme=='https' and p.hostname=='tsdb-api.kof.ethz.ch','unexpected redirect')
                raw=f.read(15_000_001);check(0<len(raw)<=15_000_000 and raw.startswith(b'PK'),'not XLSX')
            with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(i.file_size for i in z.infolist())<=120_000_000,'archive expansion limit')
            sha=digest(raw);w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
            try:
                previews=[dict(name=s.title,shape=[s.max_row,s.max_column],preview=[[str(v)[:200] if v is not None else None for v in row[:20]] for row in s.iter_rows(min_row=1,max_row=15,values_only=True)]) for s in w]
                archives.append(dict(url=u,sha256=sha,sheets=previews))
                check(w.sheetnames==['Sheet1'],'unexpected KOF workbook')
                rows=list(w['Sheet1'].values)
                check(rows and rows[0][0]=='date' and len(set(rows[0]))==len(rows[0]) and set(rows[0][1:])=={r['id'] for r in family},'KOF exact header mismatch')
                for r in family:
                    row={**r,'source_sha256':sha,'archive_hash_matches':sha==r['prior_sha256'],'commercial_redistribution_verified':False}
                    try:
                        x=d['macro']['CHF'][r['index']];f=x['frequency'];c=rows[0].index(r['id']);b={};seen=set()
                        for v in rows[1:]:
                            if all(t is None for t in v):continue
                            t=str(v[0])[:10];check(re.fullmatch(r'\d{4}-\d{2}-01',t),'period mismatch')
                            if f=='quarterly':check(int(t[5:7]) in (1,4,7,10),'quarter boundary')
                            k=period(t,f);check(k not in seen,'duplicate period');seen.add(k)
                            if v[c] in (None,'','NA','-'):continue
                            n=float(v[c]);check(math.isfinite(n),'nonfinite observation')
                            b[k]=round(n,1) if r['index']==33 else n
                        a=history(x);check(set(a)<=set(b),'incomplete history')
                        row.update(compare(x,b));row['full_local_coverage']=True;row['release_verification_required']=True
                    except Exception as e:row.update(status='QUARANTINED',error=str(e))
                    out.append(row)
            finally:w.close()
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e),'http_status':getattr(e,'code',None)} for r in family)
    check(len(out)==4 and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),local_observations_in_scope=sum(r['local_count'] for r in out),baseline_sha256=BASELINE,rows=out,archives=archives,deployment=False)
    Path('kof-archive-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k not in ('rows','archives')},indent=2))
    print(json.dumps([{'id':r['id'],'status':r['status'],'error':r.get('error')} for r in out]))
if __name__=='__main__':main()
