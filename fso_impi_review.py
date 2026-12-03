"""P0.11r: Swiss FSO IMPI archive identity and schema probe."""
import json,re,io,zipfile,math
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlparse
from collections import Counter
from live_reconcile import load,history,check,digest,BASELINE,compare,period
from seco_esri_value_replay import shift
URL='https://dam-api.bfs.admin.ch/hub/api/dam/assets/36929507/master'
SPECS={}
for level,yoy,col in ((20,84,2),(85,86,8),(87,88,14)):
    SPECS[level]=(f'IMPI/T2/column{col}','Indice Q4 2019=100','none')
    SPECS[yoy]=(f'IMPI/T2/column{col}:YoY','% YoY','YoY calcolato dai livelli')
PRIOR='4e6624cfdd8f63a2a92f97abff865195a3da40419274b2ce1f83c445a4e205a1'
def main():
    from openpyxl import load_workbook
    d,a=load();rs=[]
    for i,(sid,unit,transform) in SPECS.items():
        x=d['macro']['CHF'][i];p=x['current_vintage_provenance'];r=x['external_sync_route']
        check(('CHF',x['label']) not in a and p['source_series_id']==r['source_series_id']==sid,'identity mismatch')
        check(p['source_file']==r['source_file']=='su-q-05.06.03.01.02.xlsx' and p['sha256']==r['sha256']==PRIOR,'archive provenance mismatch')
        check(x['unit']==unit and x['frequency']=='quarterly' and p['transformation']==transform,'metadata mismatch')
        rs.append(dict(currency='CHF',index=i,id=sid,label=x['label'],local_count=len(history(x)),automatic_publication=False))
    archive={}
    try:
        with urlopen(URL,timeout=40) as f:
            p=urlparse(f.geturl());check(p.scheme=='https' and p.hostname=='dam-api.bfs.admin.ch','unexpected redirect')
            raw=f.read(8_000_001)
        check(0<len(raw)<=8_000_000 and raw.startswith(b'PK'),'not XLSX')
        with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(i.file_size for i in z.infolist())<=50_000_000,'archive expansion limit')
        sha=digest(raw);w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
        try:
            sheets=[dict(name=s.title,shape=[s.max_row,s.max_column],preview=[[str(v)[:250] if v is not None else None for v in row[:20]] for row in s.iter_rows(min_row=1,max_row=18,values_only=True)]) for s in w]
            archive=dict(url=URL,sha256=sha,prior_hash_matches=sha==PRIOR,sheets=sheets)
            check(sha==PRIOR,'changed archive requires fresh metadata certification')
            rows=list(w['T2'].values)
            check(rows[7][0]=='Schweizerischer Wohnimmobilienpreisindex, IMPI' and rows[10][0].strip()=='Totalindex und Subindizes (Basis: Q4 2019 = 100)','index definition mismatch')
            check(tuple(rows[9][j] for j in (1,7,13))==('Wohneigentum','Einfamilienhäuser','Eigentumswohnungen'),'group identity')
            check(tuple(rows[10][j].strip() for j in (1,7,13))==('Total','EFH','EGW'),'column identity')
            b={j:{} for j in (1,7,13)}
            for v in rows[11:]:
                m=re.fullmatch(r'Q([1-4]) (\d{4})',str(v[0]).strip())
                if not m:continue
                k=period(f'{m[2]}-{3*(int(m[1])-1)+1:02}','quarterly')
                for j in b:
                    check(k not in b[j],'duplicate period');n=float(v[j]);check(math.isfinite(n) and n>0,'invalid index');b[j][k]=n
            check(all(v.get('2019-10')==100 for v in b.values()),'base mismatch')
            for r in rs:
                try:
                    x=d['macro']['CHF'][r['index']]
                    j=int(re.search(r'column(\d+)',r['id'])[1])-1
                    v=b[j]
                    if r['id'].endswith(':YoY'):
                        v={k:100*(n/v[shift(k,-12)]-1) for k,n in v.items() if shift(k,-12) in v}
                    a=history(x);check(set(a)<=set(v),'incomplete source history')
                    r.update(compare(x,v));r.update(source_sha256=sha,full_local_coverage=True,release_verification_required=True)
                except Exception as exc:r.update(status='QUARANTINED',error=str(exc))
        finally:w.close()
    except Exception as e:
        for r in rs:r.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
    check(digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in rs)),observations_compared=sum(r.get('overlap',0) for r in rs),local_observations_in_scope=sum(r['local_count'] for r in rs),baseline_sha256=BASELINE,archive=archive,rows=rs,deployment=False)
    Path('fso-impi-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k not in ('archive','rows')},indent=2))
    print(json.dumps([{k:r.get(k) for k in ('id','status','error')} for r in rs]))
if __name__=='__main__':main()
