"""P0.11w: 11 distinct engine-derived Swiss/Japanese routes. Read-only."""
import csv,io,json,re,sys,time,zipfile
from pathlib import Path
from collections import Counter
from live_reconcile import load,check,digest,BASELINE
from engine_primary_review import fetch,local,comparison
from snb_live_reconcile import parse
SNB={7:('zikredlauf',('FH','L35J','MP0'),'Percent per annum'),9:('snbmonagg',('B','GM2'),'CHF millions'),12:('snbbipo',('T0',),'CHF millions'),13:('devwkieffid',('N','G','I'),'Index, Dec 2000=100')}
FSO={0:'37030901',1:'36970302',2:'36970583'}
def probe(raw):
    if raw.startswith(b'PK'):
        from openpyxl import load_workbook
        with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(i.file_size for i in z.infolist())<=180_000_000,'archive expansion limit')
        w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
        try:
            return dict(format='xlsx',sheets=[dict(name=s.title,shape=[s.max_row,s.max_column],preview=[[str(v)[:200] if v is not None else None for v in row[:35]] for row in s.iter_rows(min_row=1,max_row=15,values_only=True)]) for s in w])
        finally:w.close()
    if raw.startswith(bytes.fromhex('d0cf11e0a1b11ae1')):
        import xlrd
        w=xlrd.open_workbook(file_contents=raw,on_demand=True)
        try:return dict(format='xls',sheets=[dict(name=s.name,shape=[s.nrows,s.ncols],preview=[s.row_values(j)[:35] for j in range(min(s.nrows,15))]) for s in w.sheets()])
        finally:w.release_resources()
    for enc in ('utf-8-sig','cp932'):
        try:t=raw.decode(enc);break
        except UnicodeDecodeError:pass
    else:raise ValueError('unknown encoding')
    check(not t.lstrip().lower().startswith(('<html','<!doctype')),'HTML instead of data')
    if t.lstrip().startswith(('{','[')):
        p=json.loads(t)
        def shape(v,depth=0):
            if depth>=3:return type(v).__name__
            if isinstance(v,dict):return {k:shape(val,depth+1) for k,val in list(v.items())[:25]}
            if isinstance(v,list):return {'length':len(v),'first':shape(v[0],depth+1) if v else None}
            return str(v)[:200]
        return dict(format='json',schema=shape(p))
    rd=csv.reader(io.StringIO(t));return dict(format='csv',encoding=enc,preview=[r[:40] for _,r in zip(range(20),rd)])
def main():
    name=sys.argv[1];check(name in ('snb','fso','estat'),'unknown group');d,a=load()
    p=json.loads(Path('p011v_engine_residual_routes.json').read_text());check(p['engine_blob_sha']=='48d40ec9fe56c3a9a9b034d8a9d378d942eb967a','engine vintage')
    c='JPY' if name=='estat' else 'CHF';indices={'snb':[6,7,9,12,13],'fso':[0,1,2],'estat':[0,1,5]}[name]
    out=[];blocked=False
    for i in indices:
        x=d['macro'][c][i];match=[r for r in p['rows'] if r['currency']==c and r['engine_id']==x['engine_series_id']]
        check(len(match)==1 and (c,x['label']) not in a,'identity mismatch');m=match[0]
        check(m['primary_id'] and m['source_url'],'missing source')
        row=dict(currency=c,index=i,label=x['label'],id=m['primary_id'],local_count=len(x['dates']),automatic_publication=False,release_and_redistribution_verification_required=True)
        if blocked:out.append({**row,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'});continue
        try:
            if name=='snb' and i in SNB:
                cube,dims,unit=SNB[i];check(x['unit']==unit and m['primary_id']=='EPB@SNB.'+cube+'{'+','.join(dims)+'}','SNB identity/unit mismatch')
                u='https://data.snb.ch/api/cube/'+cube+'/data/csv/en'
                raw,end=fetch(u,'data.snb.ch');b,meta=parse(raw,cube,dims,x['frequency']);old,_=local(x)
                row.update(source_sha256=digest(raw),acquisition_url=end,source_metadata=meta)
                row.update(comparison(old,b,{},False))
                row['numeric_status']=row['status']
                # Missing official unit metadata is retained as review, even on exact numeric match.
            else:
                if name=='fso':
                    asset=FSO[i];check(m['source_url'] in ('https://statistik.admin.ch/en/asset/'+asset,'https://dam-api.bfs.admin.ch/hub/api/dam/assets/'+asset+'/master'),'FSO asset mismatch')
                    u='https://dam-api.bfs.admin.ch/hub/api/dam/assets/'+asset+'/master';host='dam-api.bfs.admin.ch'
                elif name=='estat':
                    u=m['source_url'];host='www.e-stat.go.jp'
                else:
                    u=m['source_url'];host='data.snb.ch'
                raw,end=fetch(u,host);sha=digest(raw)
                row.update(source_sha256=sha,acquisition_url=end,archive_hash_matches=sha==m.get('source_sha256'),status='ARCHIVE_SCHEMA_REVIEW',schema=probe(raw),value_reconciliation_required=True)
        except Exception as e:
            row.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
            if getattr(e,'code',None) in (403,429):blocked=True
        out.append(row)
        if not blocked:time.sleep(2)
    check(len(out)==len(indices) and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),full_numeric_concordance=sum(r.get('numeric_concordance',False) for r in out),rows=out,baseline_sha256=BASELINE,deployment=False)
    Path(name+'-p011w-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{k:r.get(k) for k in ('index','id','status','error','overlap','numeric_concordance','source_metadata')} for r in out],ensure_ascii=False))
if __name__=='__main__':main()
