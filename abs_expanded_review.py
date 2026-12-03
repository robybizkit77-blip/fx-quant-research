"""P0.11m: ABS expanded series and exact derived-history review."""
import json,re,math,time
from pathlib import Path
from collections import Counter,defaultdict
from live_reconcile import load,history,compare,check,digest,BASELINE
from australia_live_reconcile import mapping,fetch,abs_unpack,frequency,key,norm
from seco_esri_value_replay import growth
INDICES=[27,28,39,42,73,74,85,86,87,88,89,*range(105,116)]
QOQ={27,28,88,89};YOY={85,86,87};SUM={112:15,113:15,114:30}
DIRECT_UNITS={42:'$ Millions',73:'000',74:'000',105:'000 Hours',106:'000',107:'Percent',108:'Percent',109:'$ Millions',110:"$'000",111:'000',115:'Index Numbers'}
def candidates(d,aliases):
    old={r['index'] for r in mapping(d,aliases) if r['provider']=='ABS'}
    rs=[]
    for i in INDICES:
        x=d['macro']['AUD'][i];p=x['current_vintage_provenance'];u=x['source_url']
        check(i not in old and ('AUD',x['label']) not in aliases,'already mapped or shared')
        check(p['status']=='CURRENT_ARCHIVE_NOT_POINT_IN_TIME' and x['external_sync_route']['source_url']==u,'provenance mismatch')
        m=re.fullmatch(r'https://www\.abs\.gov\.au(/statistics/[a-z0-9/-]+)/([a-z]{3}(?:-quarter)?-\d{4})/([A-Za-z0-9_]+\.xlsx)',u)
        check(m is not None,'archive path mismatch')
        ids=p.get('source_series_ids') or [p.get('source_series_id')]
        check(isinstance(ids,list) and len(ids)==len(set(ids)) and all(isinstance(s,str) and re.fullmatch(r'A\d+[A-Z]',s) for s in ids),'invalid component identifiers')
        check(len(ids)==(3 if i==39 else SUM.get(i,1)),'component count mismatch')
        sha=p.get('sha256') or p.get('source_files',[{}])[0].get('sha256')
        check(re.fullmatch('[a-f0-9]{64}',sha or ''),'missing archive hash')
        rs.append(dict(currency='AUD',index=i,label=x['label'],ids=ids,archive=u,url='https://www.abs.gov.au'+m[1]+'/latest-release/'+m[3],prior_sha256=sha,frequency=x['frequency'],unit=x['unit'],local_count=len(x['dates']),automatic_publication=False))
    check(len(rs)==22,'population mismatch')
    return rs
def normalize(p,f):
    check(frequency(p['frequency'])==f,'frequency mismatch')
    b={};seen=set();flags={}
    for t,v in p['rows']:
        if v is None or str(v).strip() in ('','..','-','NA','N/A'):continue
        k=key(t,f);check(k not in seen,'duplicate period');seen.add(k)
        try:n=float(v)
        except (ValueError,TypeError):flags[k]=str(v);continue
        check(math.isfinite(n),'nonfinite observation');b[k]=n
    return b,flags
def derive(i,components):
    a=components[0]
    if i in QOQ|YOY:return growth(a,3 if i in QOQ else 12,6)
    if i==39:
        b,c=components[1:];keys=set(a)&set(b)&set(c)
        check(all(b[k]-c[k]!=0 for k in keys),'zero disposable income')
        return {k:round(100*a[k]/(b[k]-c[k]),1) for k in keys}
    if i in SUM:
        return {k:math.fsum(b[k] for b in components) for k in set.intersection(*(set(b) for b in components))}
    return {k:-v for k,v in a.items()} if i==42 else a
def reconcile(x,r,data):
    i=r['index'];p=x['current_vintage_provenance'];a=history(x);components=[];flags={};meta=[]
    for j,sid in enumerate(r['ids']):
        check(sid in data,'exact ID absent: '+sid);s=data[sid]
        typ='Original' if i in (*range(109,116),) else 'Seasonally Adjusted'
        check(norm(s['type'])==typ,'adjustment mismatch')
        unit=norm(s['unit'])
        expected='$ Millions' if i in QOQ|YOY|{39} else 'Number' if i in SUM else DIRECT_UNITS[i]
        # Missing stored native units are never certified on numerical fit alone.
        meta.append(dict(id=sid,title=s['title'],type=s['type'],unit=s['unit'],frequency=s['frequency'],expected_unit=expected,unit_exact=unit==expected))
        expected_title=p.get('definition')
        if isinstance(expected_title,list):expected_title=expected_title[j]
        if i in SUM:
            check('transfer' in norm(s['title']).lower(),'transfer identity mismatch')
        elif isinstance(expected_title,str):
            expected_title=expected_title.split(' | ')[0]
            # In these eight stored definitions the final semicolon belongs to the title.
            if i in (105,106,107,108,109,110,111,115):
                title,sep,adjustment=expected_title.rpartition(';;')
                check(sep and norm(adjustment)==typ,'stored adjustment mismatch')
                expected_title=title+';'
            else:expected_title=expected_title.split(';;')[0]
            check(norm(s['title'])==norm(expected_title),'title mismatch: '+repr(s['title']))
        elif i in (73,74):
            check(norm(s['title'])==norm(p['source_table'].removeprefix('Table 001: ')),'title mismatch: '+repr(s['title']))
        else:raise ValueError('missing stored title')
        b,f=normalize(s,r['frequency']);components.append(b);flags[sid]=f
    b=derive(i,components)
    check(set(a)<=set(b),'incomplete local coverage')
    out=compare(x,b);out['source_metadata']=meta;out['full_local_coverage']=True
    out['source_flags']={sid:{k:v for k,v in f.items() if k>=min(a)} for sid,f in flags.items() if f}
    out['numeric_status']=out['status']
    if not all(m['unit_exact'] for m in meta) or any(out['source_flags'].values()):
        out.update(status='METADATA_REVIEW',proposed=[])
    if out['numeric_status']=='REVISION_REVIEW':
        out['revision_candidate']={'source_history':[[k,b[k]] for k in sorted(b)],'prior_history_sha256':digest(json.dumps(sorted(a.items()),separators=(',',':')).encode()),'approved':False,'automatic_publication':False}
    out['release_and_redistribution_verification_required']=True
    return out
def selftest():
    b={'2020-03':100,'2020-06':110,'2021-03':120}
    check(derive(27,[b])=={'2020-06':10.0},'QoQ')
    check(derive(85,[b])=={'2021-03':20.0},'YoY')
    check(derive(39,[{'2020-03':5},{'2020-03':50},{'2020-03':10}])=={'2020-03':12.5},'saving ratio')
    check(derive(112,[{'a':1,'b':2},{'a':3}])=={'a':4},'complete component intersection')
    check(derive(42,[{'a':-5}])=={'a':5},'debit sign')
    try:derive(39,[{'a':1},{'a':5},{'a':5}])
    except ValueError:pass
    else:raise ValueError('zero denominator admitted')
    print('ABS derived selftests: 6/6 PASS',flush=True)
def main():
    selftest();d,a=load();rs=candidates(d,a);groups=defaultdict(list);out=[];blocked=False
    for r in rs:groups[r['url']].append(r)
    print('ABS expanded candidates:',len(rs),'archives:',len(groups),'local observations:',sum(r['local_count'] for r in rs),flush=True)
    for u,g in groups.items():
        if blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in g);continue
        try:raw,end=fetch(u);sha=digest(raw);data=abs_unpack(raw,{sid for r in g for sid in r['ids']})
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e)} for r in g)
            if getattr(e,'code',None) in (403,429):blocked=True
            continue
        for r in g:
            row={**r,'source_sha256':sha,'acquisition_url':end}
            try:row.update(reconcile(d['macro']['AUD'][r['index']],r,data))
            except Exception as e:
                row.update(status='QUARANTINED',error=str(e),observed_metadata={sid:{k:data[sid][k] for k in ('title','unit','type','frequency')} for sid in r['ids'] if sid in data})
            out.append(row)
        time.sleep(2)
    check(len(out)==22 and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),baseline_sha256=BASELINE,rows=out,deployment=False)
    Path('abs-expanded-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{'index':r['index'],'status':r['status'],'error':r.get('error')} for r in out],ensure_ascii=False))
if __name__=='__main__':main()
