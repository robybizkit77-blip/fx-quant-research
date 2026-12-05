"""Local, read-only snapshot consistency gate. No claim of source freshness.
Usage: python FX_Quant_shared_gate.py snapshot.html --baseline before.html
Exit 1 on mismatches; no publication side effects.
"""
import argparse, json, re, sys, hashlib
from pathlib import Path

def load(path):
    s=Path(path).read_text(encoding='utf-8'); m=re.search(r'<script[^>]*id=["\']snapshot["\'][^>]*>(.*?)</script>',s,re.S)
    if not m: raise ValueError('Missing snapshot')
    r=re.search(r'const verifiedSharedSeries=(\[.*?\]);',s)
    if not r: raise ValueError('Missing shared registry')
    return s,m,json.loads(m[1]),json.loads(r[1])

def identity(x):
    return {k:x.get(k) for k in ('label','unit','source_url','source_series_id','engine_series_id','frequency')}

def keyed(x,monthly=False):
    dates=x['dates']; vals=x['values']; assert len(dates)==len(vals),'length mismatch'
    keys=[d[:7] if monthly else d for d in dates]
    assert len(set(keys))==len(keys) and keys==sorted(keys),'duplicates or unordered dates'
    return dict(zip(keys,vals))

def compare(d,r):
    a=[s for s in d['macro'][r['c']] if s.get('label')==r['label']]; b=d[r['section']][r['c']].get(r['k'])
    if len(a)!=1 or not b: raise ValueError('missing or ambiguous shared series')
    a=a[0]
    if r.get('macro_identity') and identity(a)!=r['macro_identity']: raise ValueError('macro identity changed')
    if r.get('view_identity') and identity(b)!=r['view_identity']: raise ValueError('view identity changed')
    if a.get('unit')!=b.get('unit'): raise ValueError('unit mismatch')
    if a.get('source_url')!=b.get('source_url') and not (r.get('source_alias_evidence') and r.get('macro_identity') and r.get('view_identity')): raise ValueError('source mismatch')
    for key in ('source_series_id','engine_series_id','frequency'):
        if key=='frequency':
            aliases={'M':'monthly','D':'daily','Q':'quarterly','W':'weekly'}
            va,vb=aliases.get(a.get(key),a.get(key)),aliases.get(b.get(key),b.get(key))
        else:va,vb=a.get(key),b.get(key)
        if va and vb and va!=vb: raise ValueError('identity mismatch '+key)
    monthly=a.get('frequency')=='monthly'
    A,B=keyed(a,monthly),keyed(b,monthly); common=A.keys()&B.keys()
    if not common:raise ValueError('no overlap')
    conflicts=[k for k in sorted(common) if A[k]!=B[k]]
    return a,b,A,B,common,conflicts

def audit(d,registry):
    rows=[]
    for r in registry:
        row={k:r[k] for k in ('section','c','k','label')}
        try:
            a,b,A,B,C,F=compare(d,r)
            row.update(macro_latest=max(A),view_latest=max(B),common=len(C),conflicts=len(F),state='MATCHED' if not F and max(A)==max(B) and A[max(A)]==B[max(B)] else 'BLOCKED')
        except Exception as e:row.update(state='BLOCKED',reason=str(e))
        rows.append(row)
    return rows

REGISTRY_SHA256='424cc0ea67e42060901f8fce89f4665f5b72684dfb219bff5ec872cfe844a4ee'

def registry_valid(r):
    return len(r)==46 and hashlib.sha256(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()==REGISTRY_SHA256

def main():
    p=argparse.ArgumentParser();p.add_argument('html');p.add_argument('--baseline',required=True);a=p.parse_args();s,m,d,r=load(a.html);rows=audit(d,r)
    if not registry_valid(r):raise ValueError('Unapproved shared registry; publication blocked')
    result={'sha256':hashlib.sha256(Path(a.html).read_bytes()).hexdigest(),'scope':'shared-series consistency only; not external freshness, narrative, or end-to-end certification','series':len(r),'matched':sum(x['state']=='MATCHED' for x in rows),'blocked':[x for x in rows if x['state']!='MATCHED'],'rows':rows}
    if a.baseline:
        _,_,old,oldr=load(a.baseline);issues=[]; count=0
        if not registry_valid(oldr):raise ValueError('Baseline is not the approved integrated version; publication blocked')
        for c,series in old['macro'].items():
            new=d['macro'].get(c,[])
            if len(new)!=len(series):issues.append(c+': count');continue
            for i,(before,after) in enumerate(zip(series,new)):
                n=len(before['dates']);count+=n
                if identity(before)!=identity(after) or before['dates']!=after['dates'][:n] or before['values']!=after['values'][:n]:issues.append(f'{c}:{i}: history/identity')
        for row in r:
            sec,c,k=row['section'],row['c'],row['k'];before=old[sec][c][k];after=d[sec][c][k];n=len(before['dates'])
            if before['dates']!=after['dates'][:n] or before['values']!=after['values'][:n]:issues.append(f'{sec}:{c}:{k}: history')
        result.update(prior_macro_observations_checked=count,prior_macro_history_issues=issues)
    print(json.dumps(result,ensure_ascii=False,indent=2));sys.exit(1 if result['blocked'] or result.get('prior_macro_history_issues') else 0)
if __name__=='__main__':main()
