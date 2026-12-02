"""SNB official three-cube validation, pinned baseline, no automatic updates."""
import csv, io, json, math, time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen
from urllib.error import HTTPError
from live_reconcile import load,history,period,compare,check,digest,BASELINE

SPECS={**{f'rendeiduebd:CHF:{t}J':('rendeiduebd',('CHF',f'{t}J'),'daily','%') for t in (5,20,30)},
'devwkieffim:N:G:I':('devwkieffim',('N','G','I'),'monthly','Index, Dec 2000=100'),
'snbmonagg/B/GM1':('snbmonagg',('B','GM1'),'monthly','CHF millions'),
**{f'snbmonagg/VV/GM{n}':('snbmonagg',('VV',f'GM{n}'),'monthly','% YoY') for n in (1,2,3)}}
def mapping(d,aliases):
    out=[]
    for i,x in enumerate(d['macro']['CHF']):
        if ('CHF',x['label']) in aliases:continue
        sid=x.get('source_series_id');spec=SPECS.get(sid)
        if not spec:continue
        cube,dims,f,unit=spec
        p=x.get('current_vintage_provenance');a=x.get('external_sync_route')
        check(isinstance(p,dict) and isinstance(a,dict),'missing provenance')
        url=x['source_url'];u=urlparse(url)
        check(u.scheme=='https' and u.hostname=='data.snb.ch' and u.path.endswith('/cube/'+cube),'source mismatch')
        check((x['frequency'],x['unit'])==(f,unit) and p.get('source_series_id')==a.get('source_series_id')==sid and p.get('source_url')==a.get('source_url')==url,'metadata mismatch')
        import re
        check(re.fullmatch('[a-f0-9]{64}',p.get('sha256','')),'archive hash missing')
        out.append(dict(index=i,label=x['label'],id=sid,cube=cube,dimensions=dims,frequency=f,unit=unit,source_url=url))
    check(len(out)==8 and {r['id'] for r in out}==set(SPECS),'candidate population mismatch')
    return out
def fetch(cube):
    check(cube in {s[0] for s in SPECS.values()},'unknown cube')
    url=f'https://data.snb.ch/api/cube/{cube}/data/csv/en'
    with urlopen(url,timeout=45) as r:
        end=urlparse(r.geturl());check(end.scheme=='https' and end.hostname=='data.snb.ch','unexpected redirect')
        raw=r.read(30_000_001);check(len(raw)<=30_000_000,'download limit')
        return raw, r.geturl(),r.headers.get('ETag')
def parse(raw,cube,dims,f):
    rows=csv.reader(io.StringIO(raw.decode('utf-8-sig')),delimiter=';')
    header=None;found=False;meta={};b={};seen=set()
    for row in rows:
        if not row or not any(row):continue
        if header is None:
            if row[0]=='CubeId':
                check(len(row)>=2 and row[1]==cube,'cube mismatch');found=True
            if row[0]=='Date':
                check(found,'cube identity missing');check(row==['Date']+[f'D{i}' for i in range(len(dims))]+['Value'],'unexpected header: '+repr(row));header=row
            elif len(row)>1:meta[row[0]]=row[1:]
            continue
        check(len(row)==len(header),'malformed CSV row')
        if tuple(row[1:-1])!=tuple(dims):continue
        k=period(row[0],f);check(k not in seen,'duplicate observation');seen.add(k)
        if row[-1] in ('','-','..'):continue
        v=float(row[-1]);check(math.isfinite(v),'nonfinite observation');b[k]=v
    check(header is not None and b,'header or exact series missing')
    return b,meta
def main():
    d,a=load();rs=mapping(d,a);groups=defaultdict(list);out=[];blocked=False
    for r in rs:groups[r['cube']].append(r)
    for cube,rows in sorted(groups.items()):
        if blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in rows);continue
        try:raw,url,etag=fetch(cube);sha=digest(raw)
        except HTTPError as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e),'http_status':e.code} for r in rows)
            if e.code in (403,429):blocked=True
            continue
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e)} for r in rows);continue
        for r in rows:
            row={**r,'source_sha256':sha,'acquisition_url':url,'etag':etag}
            try:
                x=d['macro']['CHF'][r['index']];b,meta=parse(raw,cube,r['dimensions'],r['frequency']);a=history(x)
                row['source_metadata']=meta;row['source_first']=min(b);row['source_latest']=max(b)
                check(min(b)<=min(a) and max(b)>=max(a),'incomplete source coverage')
                row.update(compare(x,b));row['unit_and_release_metadata_verification_required']=True;row['commercial_redistribution_verification_required']=True
            except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
            out.append(row)
        time.sleep(2)
    check(len(out)==8 and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline mismatch')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),baseline_sha256=BASELINE,rows=out,deployment=False)
    Path('snb-live-reconciliation.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
