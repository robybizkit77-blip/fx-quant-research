"""P0.11q: seven ONS derived PPI histories; exact source and transformation."""
import json,re,time,math
from collections import defaultdict,Counter
from pathlib import Path
from live_reconcile import load,history,period,compare,check,digest,BASELINE
from ons_v1_pilot import get,resolve,normalize
from seco_esri_value_replay import growth
SPECS={50:('GHIP',1),51:('GHIP',12),53:('GB7S',1),54:('GB7S',12),56:('GD74',1),57:('GD74',12),140:('GHIO',12)}
def main():
    d,a=load();groups=defaultdict(list);out=[]
    for i,(cdid,lag) in SPECS.items():
        x=d['macro']['GBP'][i];p=x['current_vintage_provenance']
        check(('GBP',x['label']) not in a and p['cdid']==cdid and p['archive']=='ppi.csv' and p['source_title'] and x['frequency']=='monthly','identity mismatch')
        check(x['unit']==('% MoM' if lag==1 else '% YoY') and re.fullmatch('[a-f0-9]{64}',p['sha256']),'unit/provenance mismatch')
        groups[cdid].append(dict(currency='GBP',index=i,label=x['label'],cdid=cdid,archive='ppi.csv',frequency='monthly',source_title=p['source_title'],lag=lag,local_count=len(x['dates']),automatic_publication=False))
    blocked=False
    for cdid,g in groups.items():
        if blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in g);continue
        try:
            q,sha1=get('search',{'content_type':'timeseries','cdids':cdid});uri=resolve(q,g[0]);time.sleep(2)
            q,sha2=get('data',{'uri':uri});remote=normalize(q,g[0]);b={}
            for k,v in remote['monthly'].items():
                if v.strip() in ('','..','-','NA','N/A'):continue
                k=period(k,'monthly');n=float(v);check(math.isfinite(n) and n>0,'nonpositive level');b[k]=n
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e),'http_status':getattr(e,'code',None)} for r in g)
            if getattr(e,'code',None) in (403,429):blocked=True
            continue
        for r in g:
            row={**r,'source_uri':uri,'source_sha256':sha2,'search_sha256':sha1,'source_metadata':remote['metadata']}
            try:
                x=d['macro']['GBP'][r['index']];a=history(x);v=growth(b,r['lag'],4)
                check(set(a)<=set(v),'incomplete source history')
                row.update(compare(x,v));row['full_local_coverage']=True;row['derived_from_index']=True;row['rounding_decimals']=4
                row['release_and_unit_verification_required']=True
            except Exception as e:row.update(status='QUARANTINED',error=str(e))
            out.append(row)
        time.sleep(2)
    check(len(out)==7 and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),rows=out,baseline_sha256=BASELINE,deployment=False)
    Path('ons-derived-ppi-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{'index':r['index'],'status':r['status'],'error':r.get('error')} for r in out]))
if __name__=='__main__':
    check(growth({'2020-01':100,'2020-02':101},1,4)=={'2020-02':1.0},'MoM selftest')
    check(growth({'2020-01':100,'2021-01':110},12,4)=={'2021-01':10.0},'YoY selftest')
    print('PPI transformation tests 2/2 PASS')
    main()
