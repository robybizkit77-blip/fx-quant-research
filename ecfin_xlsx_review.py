"""ECFIN exact-key workbook inspection and conservative overlap validation."""
import datetime as dt, io, json, math, re, zipfile
from collections import Counter
from pathlib import Path
from openpyxl import load_workbook
from live_reconcile import load,history,check,digest,BASELINE,TODAY,compare
from remaining_sources_live import fetch,ECFIN_URL,ECFIN_PAGE
SECTORS={'CONS':'consumer','INDU':'industry','BUIL':'building','RETA':'retail','SERV':'services'}
def stamp(v,f):
    if isinstance(v,dt.datetime):v=v.date()
    if isinstance(v,dt.date):
        y,m=v.year,v.month
    elif isinstance(v,str):
        s=v.strip()
        q=re.fullmatch(r'(\d{4})[- ]?Q([1-4])',s)
        m1=re.fullmatch(r'(\d{4})[-M ](\d{1,2})',s)
        if q and f=='quarterly':y,m=int(q[1]),int(q[2])*3
        elif m1:y,m=int(m1[1]),int(m1[2])
        else:
            try:d=dt.date.fromisoformat(s);y,m=d.year,d.month
            except ValueError:return None
    else:return None
    try:d=dt.date(y,m,1)
    except ValueError:return None
    if not (dt.date(1900,1,1)<=d<=TODAY):return None
    if f=='quarterly' and m not in (3,6,9,12):return None
    return d.strftime('%Y-%m')
def values(pairs,x):
    f=x['frequency'];b={};seen=set();flags={}
    for t,v in pairs:
        k=stamp(t,f)
        if k is None:continue
        check(k not in seen,'duplicate period');seen.add(k)
        if v is None or v in ('',':','-','..'):continue
        try:n=float(v)
        except (ValueError,TypeError):flags[k]=str(v);continue
        check(math.isfinite(n) and (-100<=n<=100 if x['unit']=='Saldo %' else 0<=n<=100),'out of range')
        b[k]=n
    return b,flags
def read_key(grid,loc,x):
    i,j=loc;f=x['frequency'];a=history(x);options=[]
    # Only infer orientation from a unique date axis with >=5 exact local overlaps.
    # No positional identity or unit inference from adjacent series.
    for c in range(min(j,12)):
        pairs=[(row[c] if c<len(row) else None,row[j] if j<len(row) else None) for row in grid[i+1:]]
        b,flags=values(pairs,x)
        if len(a.keys()&b.keys())>=5:options.append((b,flags,'column',c))
    for r in range(min(i,12)):
        pairs=zip(grid[r][j+1:],grid[i][j+1:])
        b,flags=values(pairs,x)
        if len(a.keys()&b.keys())>=5:options.append((b,flags,'row',r))
    check(len(options)==1,'missing or ambiguous date axis')
    b,flags,axis,index=options[0]
    check(min(b)<=min(a) and max(b)>=max(a),'incomplete source coverage')
    out=compare(x,b,flags)
    # Preserve the complete source vintage separately; never splice revised histories.
    out['vintage_review']={
        'local_count':len(a),'source_count':len(b),
        'full_local_coverage':not bool(a.keys()-b.keys()),
        'source_history':[[k,b[k]] for k in sorted(b)],
        'new_observations':[{'date':k,'value':b[k]} for k in sorted(b) if k>max(a)],
        'prior_history_sha256':digest(json.dumps(sorted(a.items()),separators=(',',':')).encode()),
        'source_flags':flags,
        'archive_release_verification_required':True,
        'quarter_labels_are_periods_not_release_dates':True,
        'approved':False,'automatic_publication':False}
    out.update(axis=axis,date_axis_index=index,metadata_revalidation_required=True,automatic_publication=False)
    return out
def main():
    d,a=load();cs=[]
    for i,x in enumerate(d['macro']['EUR']):
        p=x.get('current_vintage_provenance');r=x.get('external_sync_route')
        if not isinstance(p,dict) or not isinstance(r,dict):continue
        k=p.get('dimension_key')
        if not isinstance(k,str) or not re.fullmatch(r'(CONS|INDU|BUIL|RETA|SERV)\.EA\.TOT\.\d+\.(BS|QPS)\.(M|Q)',k):continue
        if x.get('source_url')!=ECFIN_PAGE or ('EUR',x['label']) in a:continue
        check(k==r.get('dimension_key')==x['source_series_id'] and p.get('status')=='OFFICIAL_ARCHIVE_IMPORTED','identity mismatch')
        check((k.split('.')[-2],x['unit']) in [('BS','Saldo %'),('QPS','% capacità utilizzata')],'unit mismatch')
        check((k[-1],x['frequency']) in [('M','monthly'),('Q','quarterly')],'frequency mismatch')
        cs.append((i,k,x))
    check(len(cs)==35 and len({k for i,k,x in cs})==35,'candidate population mismatch')
    rows=[];diagnostics=[]
    raw,url=fetch(ECFIN_URL,{'ec.europa.eu'})
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        check(sum(i.file_size for i in z.infolist())<=150_000_000 and len(set(z.namelist()))==len(z.namelist()),'archive limit')
        for sector,name in SECTORS.items():
            members=[i for i in z.namelist() if i==name+'_total_sa_nace2.xlsx']
            check(len(members)==1,'sector archive mismatch')
            workbook=z.read(members[0]);wanted={k:(i,x) for i,k,x in cs if k.startswith(sector+'.')};hits={k:[] for k in wanted}
            with zipfile.ZipFile(io.BytesIO(workbook)) as wzip:check(sum(i.file_size for i in wzip.infolist())<=150_000_000,'workbook limit')
            wb=load_workbook(io.BytesIO(workbook),read_only=True,data_only=True)
            try:
                for s in wb:
                    check(s.max_row*s.max_column<=5_000_000,'sheet dimension limit')
                    grid=list(s.iter_rows(values_only=True))
                    diag=dict(file=members[0],sheet=s.title,shape=[s.max_row,s.max_column],
                              preview=[[str(v)[:150] if v is not None else None for v in r[:12]] for r in grid[:12]],hits=[])
                    for ri,r in enumerate(grid):
                        for ci,v in enumerate(r):
                            if isinstance(v,str) and v in wanted:
                                hits[v].append((s.title,grid,(ri,ci)));diag['hits'].append([v,ri,ci])
                    diagnostics.append(diag)
                for k,(i,x) in wanted.items():
                    row=dict(index=i,key=k,label=x['label'],source_sha256=digest(raw),workbook_sha256=digest(workbook),file=members[0])
                    try:
                        check(len(hits[k])==1,'key missing or ambiguous')
                        sh,g,loc=hits[k][0];row.update(sheet=sh,key_location=loc);row.update(read_key(g,loc,x))
                    except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
                    rows.append(row)
            finally:wb.close()
    check(len(rows)==35 and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline mismatch')
    report=dict(summary=dict(Counter(r['status'] for r in rows)),observations_compared=sum(r.get('overlap',0) for r in rows),baseline_sha256=BASELINE,source_url=url,rows=rows,diagnostics=diagnostics,deployment=False)
    Path('ecfin-xlsx-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k not in ('rows','diagnostics')},indent=2))
if __name__=='__main__':main()
