"""P0.11l - SNB BOP and credit groups. Review-only; no publication."""
import csv,io,json,math,re,time
from pathlib import Path
from collections import Counter,defaultdict
from urllib.request import urlopen
from urllib.parse import urlparse
from live_reconcile import load,history,period,compare,check,digest,BASELINE
CUBES={'bopoverq':(range(147,155),1,'quarterly'),'bakredbetgrbm':(range(155,161),4,'monthly')}
def mapping(d,aliases):
    out=[]
    for cube,(indices,nd,f) in CUBES.items():
        for i in indices:
            x=d['macro']['CHF'][i];p=x['current_vintage_provenance'];r=x['external_sync_route'];sid=p['dimension_key'];u=x['source_url']
            check(('CHF',x['label']) not in aliases and not x.get('proxy'),'shared or proxy')
            check(x['source_series_id']==cube+':'+sid and r['dimension_key']==sid and r['source_url']==u and urlparse(u).hostname=='data.snb.ch' and u.endswith('/cube/'+cube),'identity mismatch')
            check(x['frequency']==f and x['unit']=='miliardi CHF' and p['status']=='OFFICIAL_ARCHIVE_IMPORTED','metadata mismatch')
            check(re.fullmatch('[a-f0-9]{64}',p['file_sha256']),'missing prior digest')
            if cube=='bopoverq':
                check(sid in ('S0','S1','S2','S3','S4','S7','E0','A0'),'unknown BOP dimension')
                dims=[(sid,)]
            else:
                parts=sid.split('/');check(len(parts)==4 and parts[0]=='AV1' and parts[2] in ('T1','H','G') and parts[3]=='F','credit dimensions')
                classes=parts[1].split('+');check(classes in (['KC5A','KC5B','KC5C','KC5E'],['KC5A','KC5B','KC5C','KC5D','KC5E']),'unapproved class set')
                dims=[(parts[0],k,parts[2],parts[3]) for k in classes]
            out.append(dict(currency='CHF',index=i,id=x['source_series_id'],label=x['label'],cube=cube,dimensions=dims,frequency=f,prior_sha256=p['file_sha256'],local_count=len(x['dates']),automatic_publication=False))
    check(len(out)==14,'population mismatch');return out
def fetch(cube):
    check(cube in CUBES,'unknown cube')
    u=f'https://data.snb.ch/api/cube/{cube}/data/csv/en'
    with urlopen(u,timeout=45) as f:
        p=urlparse(f.geturl());check(p.scheme=='https' and p.hostname=='data.snb.ch','redirect mismatch')
        b=f.read(40_000_001);check(0<len(b)<=40_000_000,'archive size');return b,u
def date_key(t,f):
    if f=='quarterly':
        m=re.fullmatch(r'(\d{4})-?Q([1-4])',t)
        if m:t=f'{m[1]}-{3*(int(m[2])-1)+1:02}'
        check(re.fullmatch(r'\d{4}-(01|04|07|10)(-01)?',t),'quarter convention unknown')
    return period(t,f)
def parse(raw,cube,wanted):
    _,nd,f=CUBES[cube];r=csv.reader(io.StringIO(raw.decode('utf-8-sig')),delimiter=';');meta={};header=False;seen=set();data=defaultdict(dict);flags=defaultdict(dict)
    for row in r:
        if not row or not any(row):continue
        if not header:
            if row[0]=='Date':
                check(meta.get('CubeId')==[cube] and row==['Date']+[f'D{i}' for i in range(nd)]+['Value'],'cube/header mismatch: '+repr(row));header=True
            elif len(row)>1:meta[row[0]]=row[1:]
            continue
        check(len(row)==nd+2,'row width');dims=tuple(row[1:-1])
        if dims not in wanted:continue
        k=date_key(row[0],f);check((dims,k) not in seen,'duplicate observation');seen.add((dims,k))
        if row[-1] in ('','-','..'):
            flags[dims][k]=row[-1];continue
        n=float(row[-1]);check(math.isfinite(n),'nonfinite observation');data[dims][k]=n
    check(header and set(data)==wanted,'missing exact dimensions')
    return data,flags,meta
def reconcile(x,r,data,flags,sha,meta):
    dims=[tuple(v) for v in r['dimensions']];a=history(x)
    keys=set.intersection(*(set(data[v]) for v in dims))
    check(set(a)<=keys,'incomplete component coverage')
    # Stored archive is in CHF millions; never infer conversion from numerical fit.
    # Require exact source archive match, or explicit unit metadata for a changed archive.
    unit_text=' '.join(str(v) for k,v in meta.items() if 'unit' in k.lower()).lower()
    check(sha==r['prior_sha256'] or ('million' in unit_text and ('chf' in unit_text or 'franc' in unit_text)),'changed archive requires unit verification')
    b={k:math.fsum(data[v][k] for v in dims)/1000 for k in keys}
    out=compare(x,b);out['full_local_coverage']=True;out['source_metadata']=meta;out['source_flags']={str(v):flags[v] for v in dims if flags[v]};out['scale']=0.001
    out['archive_hash_matches']=sha==r['prior_sha256'];out['unit_and_release_verification_required']=True;out['commercial_redistribution_verification_required']=True
    if any(k>=min(a) for v in dims for k in flags[v]):
        out['value_comparison_status']=out['status'];out.update(status='FLAG_REVIEW',proposed=[])
    return out
def selftest():
    raw=b'CubeId;bopoverq\nDate;D0;Value\n2020-Q1;S0;1000\n2020-Q2;S0;2000\n'
    b,f,m=parse(raw,'bopoverq',{('S0',)});check(b[('S0',)]=={'2020-01':1000,'2020-04':2000},'quarter parser')
    try:parse(raw+b'2020-Q2;S0;3000\n','bopoverq',{('S0',)})
    except ValueError:pass
    else:raise ValueError('duplicate admitted')
    try:parse(raw,'bopoverq',{('S1',)})
    except ValueError:pass
    else:raise ValueError('wrong identity admitted')
    print('SNB expanded selftests: 3/3 PASS',flush=True)
def main():
    selftest();d,a=load();rs=mapping(d,a);out=[];blocked=False
    for cube in CUBES:
        g=[r for r in rs if r['cube']==cube]
        if blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in g);continue
        try:
            raw,url=fetch(cube);sha=digest(raw);data,flags,meta=parse(raw,cube,{v for r in g for v in r['dimensions']})
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e),'http_status':getattr(e,'code',None)} for r in g)
            if getattr(e,'code',None) in (403,429):blocked=True
            continue
        for r in g:
            row={**r,'source_sha256':sha,'acquisition_url':url}
            try:row.update(reconcile(d['macro']['CHF'][r['index']],r,data,flags,sha,meta))
            except Exception as e:row.update(status='QUARANTINED',error=str(e),source_metadata=meta)
            out.append(row)
        time.sleep(2)
    check(len(out)==14 and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),baseline_sha256=BASELINE,rows=out,deployment=False)
    Path('snb-expanded-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{'id':r['id'],'status':r['status'],'error':r.get('error')} for r in out],ensure_ascii=False))
if __name__=='__main__':main()
