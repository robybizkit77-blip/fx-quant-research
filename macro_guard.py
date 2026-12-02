"""Read-only macro reconciliation; output append proposals, never overwrite HTML."""
import argparse, datetime as dt, json, math, os, re
from collections import Counter
from pathlib import Path
from sync_guard import REPO, get, sha, require, atomic, load_snapshot
from audit_upstream import audit

FREQ={'D':'daily','W':'weekly','M':'monthly','Q':'quarterly','A':'annual','Y':'annual','S':'semiannual'}
REFERENCE='13c51d6e761f42c92887f968ef404fe5df273138'
REFERENCE_HASH='516c8617fa94a01445c18c256649e0d7538dbfad4432bcf06769b99bd0aab68f'
IDENTITY=('source_series_id','source_vector','dataset','filters','definition','source_metadata','issuer','source_table','source_title','source_unit','geography')

def signature(x):
    p=x.get('current_vintage_provenance') or {}
    fields={k:p[k] for k in IDENTITY if k in p and p[k] is not None}
    return {'source_file':x.get('source_file'),'identity':fields}

def series(x,f,today):
    ds,vs=x['dates'],x['values']; require(len(ds)==len(vs)>0,'length mismatch')
    def period(t):
        if f in ('monthly','quarterly'):
            require(re.fullmatch(r'\d{4}-\d{2}(-01)?',t),'unsupported period format')
            v=t[:7]; parsed=dt.date.fromisoformat(v+'-01')
        else:
            require(re.fullmatch(r'\d{4}-\d{2}-\d{2}',t),'unsupported daily format')
            v=t;parsed=dt.date.fromisoformat(v)
        require(parsed<=today,'future period');return v
    ks=[period(t) for t in ds];require(ks==sorted(set(ks)),'unsorted or duplicate periods')
    require(all(type(v) in (float,int) and math.isfinite(v) for v in vs),'non-finite or missing value')
    require(period(x['last_date'])==ks[-1] and abs(x['last_value']-vs[-1])<=1e-8,'last metadata mismatch')
    return dict(zip(ks,vs))

def reconcile(local,up,reference,links,today):
    rows=[];proposals=[]
    for c,arr in local.items():
        for x in arr:
            key=x.get('engine_series_id'); matches=[y for y in up.get(c,[]) if key and y.get('id')==key]
            row={'currency':c,'id':key,'label':x['label'],'local_last':x.get('last_date'),'status':'NO_ENGINE_MATCH','overlap':0,'new':0}
            rows.append(row)
            if not matches:continue
            if len(matches)!=1 or sum(z.get('engine_series_id')==key for z in arr)!=1:row['status']='AMBIGUOUS';continue
            y=matches[0];row['upstream_last']=y.get('last_date')
            if any(l['c']==c and l['label']==x['label'] for l in links):row['status']='SHARED_ALIAS';continue
            if any(x.get(k)!=y.get(k) for k in ('label','unit','category')) or x.get('frequency')!=FREQ.get(y.get('frequency')):row['status']='METADATA_MISMATCH';continue
            f=x['frequency']
            if f not in ('daily','weekly','monthly','quarterly'):row['status']='FREQUENCY_REVIEW';continue
            try:a,b=series(x,f,today),series(y,f,today)
            except (ValueError,TypeError,KeyError,IndexError) as e:row.update(status='DATE_VALUE_REVIEW',reason=str(e));continue
            common=a.keys()&b.keys();row['overlap']=len(common)
            extra=[k for k in b if k not in a and k>max(a)];row['new']=len(extra)
            conflicts=[k for k in sorted(common) if abs(a[k]-b[k])>1e-8]
            if conflicts:row.update(status='HISTORICAL_CONFLICT',conflicts=len(conflicts));continue
            if len(common)<5:row['status']='INSUFFICIENT_OVERLAP';continue
            if not extra:row['status']='PRESERVED';continue
            old=[z for z in reference.get(c,[]) if z.get('id')==key]
            if len(old)!=1 or not signature(y)['identity'] or signature(y)!=signature(old[0]):row['status']='SOURCE_IDENTITY_REVIEW';continue
            if f in ('monthly','quarterly') and len({len(t) for t in x['dates']})!=1:row['status']='DATE_FORMAT_REVIEW';continue
            suffix='-01' if f in ('monthly','quarterly') and len(x['dates'][-1])==10 else ''
            row['status']='APPEND_PROPOSAL';proposals.append({'currency':c,'engine_series_id':key,'label':x['label'],'unit':x['unit'],'frequency':f,'observations':[{'date':k+suffix,'value':b[k]} for k in extra],'source_identity':signature(y),'review_required':True})
    return {'counts':dict(Counter(r['status'] for r in rows)),'rows':rows,'proposals':proposals,'deployment':False}

def main():
    p=argparse.ArgumentParser();p.add_argument('baseline',type=Path);p.add_argument('report',type=Path);args=p.parse_args();report={'status':'FAIL','deployment':False}
    try:
        commit=os.environ.get('FXQUANT_UPSTREAM_COMMIT');require(bool(commit),'missing audited upstream commit')
        _,payload=audit(get,commit); raw=get(f'https://raw.githubusercontent.com/{REPO}/{REFERENCE}/live_data/sections/MACRO_SERIES.json');require(sha(raw)==REFERENCE_HASH,'reference checksum mismatch')
        _,_,post,d=load_snapshot(args.baseline.read_text());links=json.loads(re.search(r'const verifiedSharedSeries=(\[.*?\]);',post).group(1))
        report.update(reconcile(d['macro'],payload['MACRO_SERIES'],json.loads(raw),links,dt.datetime.now(dt.timezone.utc).date()),status='PASS',commit=commit,reference=REFERENCE)
    except Exception as e:report.update(error=str(e));raise
    finally:atomic(args.report,json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False).encode())
if __name__=='__main__':main()
