"""P0.11z: native metadata and complete historical replay for SNB balance sheet and NEER."""
import json,re,math,time
from pathlib import Path
from collections import Counter
from live_reconcile import load,check,digest,BASELINE
from engine_primary_review import fetch,local,comparison
from snb_live_reconcile import parse
SPECS={12:('snbbipo',('T0',),'CHF millions','P1M'),13:('devwkieffid',('N','G','I'),'Index, Dec 2000=100','P1D_L')}
def main():
    d,a=load();p=json.loads(Path('p011v_engine_residual_routes.json').read_text());check(p['engine_blob_sha']=='48d40ec9fe56c3a9a9b034d8a9d378d942eb967a','engine vintage')
    out=[];blocked=False
    for i,(cube,dims,unit,freq) in SPECS.items():
        x=d['macro']['CHF'][i];sid='EPB@SNB.'+cube+'{'+','.join(dims)+'}'
        m=[r for r in p['rows'] if r['currency']=='CHF' and r['engine_id']==x['engine_series_id'] and r['primary_id']==sid]
        check(len(m)==1 and ('CHF',x['label']) not in a and x['unit']==unit,'identity mismatch');m=m[0]
        row=dict(currency='CHF',index=i,id=sid,label=x['label'],automatic_publication=False,release_and_redistribution_verification_required=True)
        if blocked:out.append({**row,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'});continue
        try:
            raw,end=fetch(m['source_url'],'data.snb.ch');p0=json.loads(raw)
            hits=[t for t in p0['timeseries'] if t['metadata']['key']==sid]
            check(len(hits)==1,'native key missing or ambiguous')
            meta=hits[0]['metadata'];headers=hits[0].get('header',[])
            row.update(native_metadata=meta,native_header=headers,metadata_sha256=digest(raw),native_metadata_url=end)
            check(meta['frequency']==freq,'native frequency mismatch')
            # Keep source units as returned; no inferred index bases or scaling.
            raw,end=fetch('https://data.snb.ch/api/cube/'+cube+'/data/csv/en','data.snb.ch')
            b,cm=parse(raw,cube,dims,x['frequency']);old,_=local(x)
            row.update(comparison(old,b,{},False));row.update(source_sha256=digest(raw),acquisition_url=end,source_metadata=cm)
            if i==12 and meta.get('unit')=='In CHF millions' and meta.get('scale')=='' and row.get('numeric_concordance'):
                row['metadata_review_proposal']={'unit':unit,'frequency':x['frequency'],'approved':False,'exact_native_metadata_match':True}
            if i==13:
                check(meta.get('unit')=='December 2000 = 100' and meta.get('scale')=='' and headers==[{'dim':'Real/Nominal','dimItem':'Nominal'},{'dim':'Index country group','dimItem':'Overall index'},{'dim':'Index/Change','dimItem':'Index'}],'NEER native metadata')
                if row.get('numeric_concordance'):
                    row['metadata_review_proposal']={'unit':unit,'frequency':x['frequency'],'native_frequency_code':freq,'approved':False,'exact_native_metadata_match':True}
        except Exception as e:
            row.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
            if getattr(e,'code',None) in (403,429):blocked=True
        out.append(row)
        if not blocked:time.sleep(2)
    check(len(out)==2 and digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),rows=out,baseline_sha256=BASELINE,deployment=False)
    Path('snb-p011z-native-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{k:r.get(k) for k in ('index','status','error','overlap','numeric_concordance','native_metadata','native_header','metadata_review_proposal')} for r in out],ensure_ascii=False))
if __name__=='__main__':main()
