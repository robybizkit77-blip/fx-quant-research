"""Merge only independent, receipt-backed append-only rows from a private assembly.
This is a continuity gate, not source acquisition or production publication.
The caller must supply authenticated artifacts and pin both file digests.
"""
import argparse, copy, hashlib, json, math, re
from pathlib import Path
PAT = re.compile(rb'<script id="snapshot" type="application/json">(.*?)</script>', re.S)
REG = re.compile(rb'const verifiedSharedSeries=(\[.*?\]);', re.S)
MUTABLE = {'dates','values','last_date','last_value','observation_count','staging_update_receipt'}
PASS = {'DIRECT_APPEND_TESTED','UNPUBLISHED_SHADOW'}

def sha(raw): return hashlib.sha256(raw).hexdigest()
def need(ok, msg):
    if not ok: raise ValueError(msg)
def read(raw):
    m=list(PAT.finditer(raw)); need(len(m)==1,'snapshot marker')
    return json.loads(m[0].group(1))
def meta(row): return {k:v for k,v in row.items() if k not in MUTABLE}
def rowcheck(row):
    ds,vs=row['dates'],row['values']
    need(len(ds)==len(vs)==row['observation_count'] and len(ds)>0,'observation count')
    need(len(set(ds))==len(ds) and all(isinstance(t,str) and t for t in ds),'duplicate or invalid periods')
    need(all(type(v) in (float,int) and math.isfinite(v) for v in vs),'nonfinite observation')
    need(row['last_date']==ds[-1] and row['last_value']==vs[-1],'last observation mismatch')
def same(x,identity): return all(x.get(k)==v for k,v in identity.items())
def links(raw,data):
    rr=list(REG.finditer(raw)); need(len(rr)==1,'registry marker'); regs=json.loads(rr[0].group(1)); need(len(regs)==46,'registry count')
    linked=set()
    for r in regs:
        c,k,sec=r['c'],r['k'],r['section']; hits=[i for i,x in enumerate(data['macro'][c]) if x['label']==r['label'] and same(x,r['macro_identity'])]
        v=data[sec][c][k]; need(len(hits)==1 and same(v,r['view_identity']),'registry identity')
        x=data['macro'][c][hits[0]]; linked.add((c,hits[0])); month=x['frequency']=='monthly'
        def keys(z): return [t[:7] if month else t for t in z['dates']]
        a,b=keys(x),keys(v); av,bv=dict(zip(a,x['values'])),dict(zip(b,v['values'])); common=av.keys()&bv.keys()
        need(len(a)==len(av)==len(x['values']) and len(b)==len(bv)==len(v['values']) and common and all(av[t]==bv[t] for t in common) and a[-1]==b[-1],'registry data')
    return linked

def count(d): return sum(len(x['dates']) for rows in d['macro'].values() for x in rows)
def merge(current,incoming,receipt,expected_current,expected_incoming):
    need(sha(current)==expected_current and sha(incoming)==expected_incoming,'artifact digest mismatch')
    need(receipt.get('candidate_sha256')==expected_incoming and receipt.get('publication') is False and receipt.get('shared_registry_passed')==46,'assembly receipt mismatch')
    need(PAT.sub(b'',current)==PAT.sub(b'',incoming),'frontend differs')
    a,b=read(current),read(incoming);need(set(a)==set(b) and set(a['macro'])==set(b['macro']),'inventory identity')
    need(sum(map(len,a['macro'].values()))==sum(map(len,b['macro'].values()))==1240,'series count')
    need(count(b)==receipt.get('observations_after'),'assembly count mismatch')
    la,lb=links(current,a),links(incoming,b);need(la==lb,'dependency registry differs')
    out=copy.deepcopy(a); rows=[]
    # No dependent section or editorial judgment is changed by this gate.
    for c,series in a['macro'].items():
        need(len(series)==len(b['macro'][c]),'country inventory')
        for i,x in enumerate(series):
            y=b['macro'][c][i]; rowcheck(x); rowcheck(y)
            if x==y: continue
            n=len(x['dates']); m=len(y['dates']); state='PRESERVED'; why=''; added=0
            if meta(x)!=meta(y): why='METADATA_CHANGED'
            elif m<n: why='SHORTER_HISTORY'
            elif y['dates'][:n]!=x['dates']: why='PERIODS_CHANGED'
            elif y['values'][:n]!=x['values']: why='HISTORICAL_REVISION'
            elif m==n: why='NO_NEW_PERIOD'
            elif (c,i) in la or x.get('context_only') is not True: why='DEPENDENCY_REVIEW_REQUIRED'
            else:
                r=y.get('staging_update_receipt') or {}
                valid=r.get('status') in PASS and any(re.fullmatch(r'[a-f0-9]{64}',str(v)) for k,v in r.items() if k.startswith('source') and k.endswith('sha256'))
                if not valid: why='SOURCE_RECEIPT_REQUIRED'
                else:
                    out['macro'][c][i]=copy.deepcopy(y); added=m-n; state='APPENDED'
            rows.append({'currency':c,'site_index':i,'label':x['label'],'state':state,'reason':why,'added':added})
    added=sum(r['added'] for r in rows);need(count(out)==count(a)+added,'observation conservation')
    need(links(current,out)==la,'shared registry after merge')
    if added:
        m=PAT.search(current); payload=json.dumps(out,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c').encode()
        result=current[:m.start(1)]+payload+current[m.end(1):]
        need(PAT.sub(b'',result)==PAT.sub(b'',current) and read(result)==out,'roundtrip')
    else: result=current
    return result,{'status':'UNPUBLISHED_CONTINUITY_CANDIDATE','publication':False,'current_sha256':expected_current,'incoming_sha256':expected_incoming,'candidate_sha256':sha(result),'observations_before':count(a),'observations_after':count(out),'added':added,'shared_registry_passed':46,'rows':rows,'nonmacro_changes_preserved':[k for k in a if k!='macro' and a[k]!=b[k]]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('current','incoming','receipt','output','report'): p.add_argument('--'+k,type=Path,required=True)
    for k in ('current-sha','incoming-sha'): p.add_argument('--'+k,required=True)
    a=p.parse_args();need(not a.output.exists() and not a.report.exists() and a.output.resolve()!=a.report.resolve(),'new distinct output paths required')
    need(not any((x/'.git').exists() for f in (a.output,a.report) for x in f.resolve().parents),'output outside Git worktree')
    candidate,report=merge(a.current.read_bytes(),a.incoming.read_bytes(),json.loads(a.receipt.read_text()),a.current_sha,a.incoming_sha)
    with a.output.open('xb') as f:f.write(candidate)
    with a.report.open('x') as f:json.dump(report,f,ensure_ascii=False,indent=2)
if __name__=='__main__':main()
